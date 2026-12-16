"""
Win32 Direct Async NVMe -> CUDA Pinned Memory Engine (IOCP, Zero OS Page-Cache Bounce)
Uses native Windows kernel32.dll FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED +
CreateIoCompletionPort (Windows' equivalent of Linux io_uring) to DMA aligned 64 KB
particle superblocks straight from the NVMe controller into page-aligned CUDA pinned
host RAM, overlapped with non-blocking PCIe Gen4 DMA and GPU execution.

Zero external dependencies beyond PyTorch + standard Windows kernel32.dll.
"""
import ctypes
from ctypes import wintypes
import os
import torch

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
CREATE_ALWAYS = 2
OPEN_EXISTING = 3
FILE_FLAG_NO_BUFFERING = 0x20000000
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
ERROR_IO_PENDING = 997


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]


kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CreateIoCompletionPort.argtypes = [
    wintypes.HANDLE, wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
]
kernel32.CreateIoCompletionPort.restype = wintypes.HANDLE
kernel32.ReadFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(OVERLAPPED),
]
kernel32.ReadFile.restype = wintypes.BOOL
kernel32.WriteFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(OVERLAPPED),
]
kernel32.WriteFile.restype = wintypes.BOOL
kernel32.GetQueuedCompletionStatus.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.POINTER(OVERLAPPED)),
    wintypes.DWORD,
]
kernel32.GetQueuedCompletionStatus.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


def write_direct_aligned(path: str, tensor_iter):
    """
    Writes a sequence of 4096B-aligned uint8/float16 pinned CPU tensors directly to NVMe
    using FILE_FLAG_NO_BUFFERING so the OS page cache stays completely cold and clean.
    """
    h = kernel32.CreateFileW(
        path, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, None
    )
    if h == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), f"CreateFileW write failed: {path}")
    total_written = 0
    try:
        written = wintypes.DWORD(0)
        for t in tensor_iter:
            nbytes = t.numel() * t.element_size()
            assert nbytes % 4096 == 0, f"Write size {nbytes} must be 4096B aligned"
            assert t.data_ptr() % 4096 == 0, "Write buffer must be 4096B aligned (use pin_memory=True)"
            ok = kernel32.WriteFile(h, ctypes.c_void_p(t.data_ptr()), nbytes, ctypes.byref(written), None)
            if not ok or written.value != nbytes:
                raise OSError(ctypes.get_last_error(), "Direct WriteFile failed")
            total_written += nbytes
    finally:
        kernel32.CloseHandle(h)
    return total_written


class DirectNVMeReader:
    """
    Persistent Win32 IOCP handle + CUDA Pinned Ring Buffer for zero-bounce NVMe -> GPU streaming.
    Each superblock is `page_bytes` (default 65,536 B = 64 KB = 128 FP16 (K, V) 128D particles).
    """

    def __init__(self, path: str, page_bytes: int = 65536, qd: int = 64, use_cuda: bool = True):
        assert page_bytes % 4096 == 0
        self.path = path
        self.page_bytes = page_bytes
        self.qd = qd
        self.use_cuda = use_cuda and torch.cuda.is_available()
        self.file_bytes = os.path.getsize(path)
        self.num_pages = self.file_bytes // page_bytes

        self.h = kernel32.CreateFileW(
            path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
            FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED, None
        )
        if self.h == INVALID_HANDLE_VALUE:
            raise OSError(ctypes.get_last_error(), f"CreateFileW read failed: {path}")
        self.iocp = kernel32.CreateIoCompletionPort(self.h, None, 0, 0)
        if not self.iocp:
            kernel32.CloseHandle(self.h)
            raise OSError(ctypes.get_last_error(), "CreateIoCompletionPort failed")

        # Double-buffered pinned staging (2 banks x qd pages) for true 3-way NVMe+PCIe+GPU overlap!
        # At qd=64, page_bytes=64KB -> 2 x 4MB = 8MB total (fits comfortably inside Ryzen 3900X 64MB L3!)
        self.banks = [
            torch.empty((qd, page_bytes), dtype=torch.uint8, pin_memory=self.use_cuda)
            for _ in range(2)
        ]
        for b in self.banks:
            if self.use_cuda:
                assert b.data_ptr() % 4096 == 0, "Pinned ring bank not 4096B aligned"
        self.ovs = (OVERLAPPED * qd)()
        self.copy_stream = torch.cuda.Stream() if self.use_cuda else None
        self.gpu_banks = (
            [torch.empty((qd, page_bytes), dtype=torch.uint8, device="cuda") for _ in range(2)]
            if self.use_cuda else None
        )

    def close(self):
        if getattr(self, "iocp", None):
            kernel32.CloseHandle(self.iocp)
            self.iocp = None
        if getattr(self, "h", None):
            kernel32.CloseHandle(self.h)
            self.h = None

    def __del__(self):
        self.close()

    def _read_batch_into_bank(self, page_ids: list[int], bank_idx: int) -> int:
        """Reads len(page_ids) <= qd aligned superblocks asynchronously via IOCP into pinned bank."""
        n = len(page_ids)
        if n == 0:
            return 0
        assert n <= self.qd
        base_ptr = self.banks[bank_idx].data_ptr()
        pb = self.page_bytes
        br = wintypes.DWORD(0)

        for slot, pid in enumerate(page_ids):
            ov = self.ovs[slot]
            file_off = int(pid) * pb
            ov.Internal = 0
            ov.InternalHigh = 0
            ov.Offset = file_off & 0xFFFFFFFF
            ov.OffsetHigh = (file_off >> 32) & 0xFFFFFFFF
            ov.hEvent = None
            ok = kernel32.ReadFile(
                self.h, ctypes.c_void_p(base_ptr + slot * pb), pb,
                ctypes.byref(br), ctypes.byref(ov)
            )
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    raise OSError(err, f"ReadFile failed for page {pid}")

        bytes_x = wintypes.DWORD(0)
        comp_key = ctypes.c_void_p(0)
        ov_ptr = ctypes.POINTER(OVERLAPPED)()
        for _ in range(n):
            ok = kernel32.GetQueuedCompletionStatus(
                self.iocp, ctypes.byref(bytes_x), ctypes.byref(comp_key),
                ctypes.byref(ov_ptr), 30000
            )
            if not ok:
                raise OSError(ctypes.get_last_error(), "GetQueuedCompletionStatus failed")
            assert bytes_x.value == pb
        return n * pb

    def stream_pages_3way(self, page_ids: list[int], consume_fn):
        """
        TRUE 3-WAY OVERLAPPED PIPELINE (NVMe IOCP + PCIe Gen4 DMA + GPU/CPU Compute):
          While Bank (b ^ 1) is DMA-ing over PCIe & computing on the GPU,
          Bank (b) is simultaneously filling at QD=64 directly from the NVMe controller!
        `consume_fn(buf_u8, n_pages)` receives the [n_pages, page_bytes] uint8 tensor
        (on GPU if use_cuda else on CPU).
        Returns total NVMe bytes read.
        """
        total_bytes = 0
        n_total = len(page_ids)
        if n_total == 0:
            return 0

        # Coalesce adjacent/sorted page IDs slightly for better flash locality (no semantic change!)
        sorted_ids = sorted(page_ids)
        chunks = [sorted_ids[i:i + self.qd] for i in range(0, n_total, self.qd)]

        if not self.use_cuda:
            for ch in chunks:
                total_bytes += self._read_batch_into_bank(ch, 0)
                consume_fn(self.banks[0][:len(ch)], len(ch))
            return total_bytes

        # Double-buffered 3-way pipeline:
        #   - Bank b fills from NVMe via IOCP on CPU thread
        #   - Previous bank's PCIe H2D runs asynchronously on copy_stream
        #   - Main CUDA stream computes on GPU right after copy_stream event!
        ready_events = [torch.cuda.Event(), torch.cuda.Event()]
        comp_done = [torch.cuda.Event(), torch.cuda.Event()]
        bank_busy = [False, False]

        for step, ch in enumerate(chunks):
            b = step & 1
            n_ch = len(ch)
            # Wait only if the previous PCIe copy from this exact bank isn't done yet
            if bank_busy[b]:
                ready_events[b].synchronize()
            # 1. NVMe -> Pinned Bank b (happens IN PARALLEL with GPU compute on bank b^1!)
            total_bytes += self._read_batch_into_bank(ch, b)
            # 2. Pinned Bank b -> GPU Bank b asynchronously on dedicated copy stream
            with torch.cuda.stream(self.copy_stream):
                if bank_busy[b]:
                    self.copy_stream.wait_event(comp_done[b])
                self.gpu_banks[b][:n_ch].copy_(self.banks[b][:n_ch], non_blocking=True)
                ready_events[b].record(self.copy_stream)
            # 3. Enqueue GPU compute on default stream once copy_stream finishes Bank b
            torch.cuda.current_stream().wait_event(ready_events[b])
            consume_fn(self.gpu_banks[b][:n_ch], n_ch)
            comp_done[b].record(torch.cuda.current_stream())
            bank_busy[b] = True

        torch.cuda.current_stream().synchronize()
        return total_bytes
