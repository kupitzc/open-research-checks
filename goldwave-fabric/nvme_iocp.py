"""
Win32 Direct Async NVMe -> CUDA Pinned Memory Engine v2 (Continuous Sliding-Window IOCP)
Uses native Windows kernel32.dll FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED +
CreateIoCompletionPort to keep NVMe Queue Depth QD=64 continuously saturated (ZERO tail
drain between batches!), streaming aligned 64 KB superblocks straight into page-aligned
CUDA pinned ring buffers overlapped 3-way with PCIe Gen4 DMA and GPU/CPU compute.

Also provides `GoldwaveBucketIngestor`: an O(1) online write-time superblock bucketer
that turns completely unsorted / chronological incoming 128D particles into semantically
coherent aligned 64 KB NVMe superblocks using L3-resident staging buffers (sequential
64 KB direct writes, zero offline sorting, zero 4K write amplification).
"""
import collections
import ctypes
from ctypes import wintypes
import math
import os
import queue
import threading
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
    """Writes 4096B-aligned pinned CPU tensors directly to NVMe (FILE_FLAG_NO_BUFFERING)."""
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
    Continuous Sliding-Window Win32 IOCP NVMe Reader directly into Contiguous CUDA Pinned Banks.
    Uses a persistent background IOCP producer thread across contiguous 4 MiB pinned banks
    (L3-resident!) to keep NVMe Queue Depth QD=64 continuously saturated with ZERO per-call
    thread creation and ONE single contiguous PCIe Gen4 H2D DMA per bank (exact page-ID order
    preserved for every bank even when NVMe completes out of order!).
    """

    def __init__(self, path: str, page_bytes: int = 65536, qd: int = 64,
                 batch_dispatch: int = 64, use_cuda: bool = True, num_banks: int = 4):
        assert page_bytes % 4096 == 0
        self.path = path
        self.page_bytes = page_bytes
        self.qd = qd
        self.batch_dispatch = batch_dispatch
        self.num_banks = max(num_banks, (qd + batch_dispatch - 1) // batch_dispatch + 3)
        self.use_cuda = use_cuda and torch.cuda.is_available()
        self.file_bytes = os.path.getsize(path)
        self.num_pages = self.file_bytes // page_bytes
        self._io_mu = threading.Lock()
        kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        kernel32.CancelIoEx.restype = wintypes.BOOL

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

        # Contiguous pinned banks (4 x 4 MiB = 16 MiB -> fits inside Ryzen 3900X 64 MB L3!)
        self.banks = [
            torch.empty((batch_dispatch, page_bytes), dtype=torch.uint8, pin_memory=self.use_cuda)
            for _ in range(self.num_banks)
        ]
        self._bank_ptrs = [b.data_ptr() for b in self.banks]
        if self.use_cuda:
            for ptr in self._bank_ptrs:
                assert ptr % 4096 == 0

        total_slots = self.num_banks * batch_dispatch
        self.ovs = (OVERLAPPED * total_slots)()
        self._ov_to_bs = {}
        for b in range(self.num_banks):
            for s in range(batch_dispatch):
                self._ov_to_bs[ctypes.addressof(self.ovs[b * batch_dispatch + s])] = (b, s)

        # Pre-allocated double-buffered GPU staging & CUDA events (zero per-call allocation!)
        if self.use_cuda:
            self.copy_stream = torch.cuda.Stream()
            self.gpu_banks = [
                torch.empty((batch_dispatch, page_bytes), dtype=torch.uint8, device="cuda")
                for _ in range(2)
            ]
            self._h2d_done = [torch.cuda.Event(), torch.cuda.Event()]
            self._comp_done = [torch.cuda.Event(), torch.cuda.Event()]
        else:
            self.copy_stream = None
            self.gpu_banks = None
            self._h2d_done = None
            self._comp_done = None

        # Persistent background IOCP worker thread (zero per-call thread spawn overhead!)
        self._job_q: queue.Queue = queue.Queue()
        self._worker = threading.Thread(target=self._producer_loop, daemon=True)
        self._worker.start()

    def _producer_loop(self):
        pb = self.page_bytes
        bp = self.batch_dispatch
        br = wintypes.DWORD(0)
        bytes_x = wintypes.DWORD(0)
        comp_key = ctypes.c_void_p(0)
        ov_ptr = ctypes.POINTER(OVERLAPPED)()

        while True:
            job = self._job_q.get()
            if job is None:
                break
            chunks, free_q, ready_q = job
            num_chunks = len(chunks)
            try:
                active: dict[int, list] = {}
                submit_dq = collections.deque()
                next_c = 0
                inflight = 0
                done_c = 0

                def fill_submits():
                    nonlocal next_c
                    while next_c < num_chunks and len(submit_dq) < self.qd:
                        try:
                            b_id = free_q.get_nowait()
                        except queue.Empty:
                            if inflight == 0 and not submit_dq:
                                b_id = free_q.get()
                            else:
                                break
                        ch = chunks[next_c]
                        next_c += 1
                        active[b_id] = [len(ch), len(ch), ch]
                        for s_i, p_id in enumerate(ch):
                            submit_dq.append((b_id, s_i, p_id))

                first_err = 0
                cancelled = False

                def drain_inflight():
                    nonlocal inflight, cancelled
                    if not cancelled and inflight > 0 and self.h:
                        kernel32.CancelIoEx(self.h, None)
                        cancelled = True
                    while inflight > 0:
                        d_bx = wintypes.DWORD(0)
                        d_ck = ctypes.c_void_p(0)
                        d_ov = ctypes.POINTER(OVERLAPPED)()
                        d_ok = kernel32.GetQueuedCompletionStatus(
                            self.iocp, ctypes.byref(d_bx), ctypes.byref(d_ck),
                            ctypes.byref(d_ov), 0xFFFFFFFF
                        )
                        if d_ov:
                            inflight -= 1
                        elif not d_ok:
                            break

                def pump_nvme():
                    nonlocal inflight, first_err
                    while inflight < self.qd and first_err == 0:
                        if not submit_dq:
                            fill_submits()
                            if not submit_dq:
                                break
                        b_id, s_i, p_id = submit_dq.popleft()
                        ov = self.ovs[b_id * bp + s_i]
                        file_off = int(p_id) * pb
                        ov.Internal = 0
                        ov.InternalHigh = 0
                        ov.Offset = file_off & 0xFFFFFFFF
                        ov.OffsetHigh = (file_off >> 32) & 0xFFFFFFFF
                        ov.hEvent = None
                        ok = kernel32.ReadFile(
                            self.h, ctypes.c_void_p(self._bank_ptrs[b_id] + s_i * pb), pb,
                            ctypes.byref(br), ctypes.byref(ov)
                        )
                        if not ok:
                            err = ctypes.get_last_error()
                            if err != ERROR_IO_PENDING:
                                first_err = err
                                drain_inflight()
                                raise OSError(err, f"ReadFile failed for page {p_id}")
                        inflight += 1

                while done_c < num_chunks:
                    pump_nvme()
                    ok = kernel32.GetQueuedCompletionStatus(
                        self.iocp, ctypes.byref(bytes_x), ctypes.byref(comp_key),
                        ctypes.byref(ov_ptr), 30000
                    )
                    if not ok:
                        err = ctypes.get_last_error()
                        if ov_ptr:
                            inflight -= 1
                        drain_inflight()
                        raise OSError(err, "GetQueuedCompletionStatus failed")
                    if ov_ptr:
                        b_id, _ = self._ov_to_bs[ctypes.addressof(ov_ptr.contents)]
                        inflight -= 1
                    else:
                        drain_inflight()
                        raise OSError("GetQueuedCompletionStatus returned null OVERLAPPED")
                    if bytes_x.value != pb:
                        drain_inflight()
                        raise OSError(38, f"Short NVMe read: got {bytes_x.value}/{pb}")
                    st = active[b_id]
                    st[0] -= 1
                    if st[0] == 0:
                        del active[b_id]
                        done_c += 1
                        ready_q.put((b_id, st[1], st[2]))
                ready_q.put(None)
            except BaseException as exc:
                ready_q.put(("ERR", exc))

    def close(self):
        with self._io_mu:
            if getattr(self, "_worker", None) is not None:
                try:
                    self._job_q.put(None)
                    self._worker.join()
                except Exception:
                    pass
                self._worker = None
            if getattr(self, "iocp", None):
                kernel32.CloseHandle(self.iocp)
                self.iocp = None
            if getattr(self, "h", None):
                kernel32.CloseHandle(self.h)
                self.h = None

    def __del__(self):
        self.close()

    def stream_pages_sliding(self, page_ids: list[int], consume_fn, force_cpu: bool = False) -> int:
        """
        TRUE CONTINUOUS SLIDING-WINDOW 3-WAY PIPELINE (ZERO QUEUE DRAIN, EXACT PAGE ORDER!):
          - Serialized via _io_mu against concurrent calls and close() (K02).
          - Cancels & drains all in-flight I/O before returning on any error/timeout/short-read.
        """
        with self._io_mu:
            if not self.h or not self.iocp:
                raise RuntimeError("DirectNVMeReader is closed")
            return self._stream_pages_locked(page_ids, consume_fn, force_cpu)

    def _stream_pages_locked(self, page_ids: list[int], consume_fn, force_cpu: bool = False) -> int:
        n_total = len(page_ids)
        if n_total == 0:
            return 0

        sorted_ids = sorted(page_ids)
        pb = self.page_bytes
        bp = self.batch_dispatch
        use_gpu = self.use_cuda and (not force_cpu)

        # Fast inline path for sparse reads (<= 64 pages = 4 MiB -> zero thread/queue overhead!)
        if n_total <= bp:
            base = self._bank_ptrs[0]
            br = wintypes.DWORD(0)
            inflight = 0
            first_err = 0
            cancelled = False

            def _drain_inline():
                nonlocal inflight, cancelled
                if not cancelled and inflight > 0:
                    kernel32.CancelIoEx(self.h, None)
                    cancelled = True
                while inflight > 0:
                    d_bx = wintypes.DWORD(0)
                    d_ck = ctypes.c_void_p(0)
                    d_ov = ctypes.POINTER(OVERLAPPED)()
                    d_ok = kernel32.GetQueuedCompletionStatus(
                        self.iocp, ctypes.byref(d_bx), ctypes.byref(d_ck),
                        ctypes.byref(d_ov), 0xFFFFFFFF
                    )
                    if d_ov:
                        inflight -= 1
                    elif not d_ok:
                        break

            for s, pid in enumerate(sorted_ids):
                ov = self.ovs[s]
                file_off = int(pid) * pb
                ov.Internal = 0
                ov.InternalHigh = 0
                ov.Offset = file_off & 0xFFFFFFFF
                ov.OffsetHigh = (file_off >> 32) & 0xFFFFFFFF
                ov.hEvent = None
                ok = kernel32.ReadFile(
                    self.h, ctypes.c_void_p(base + s * pb), pb,
                    ctypes.byref(br), ctypes.byref(ov)
                )
                if not ok:
                    err = ctypes.get_last_error()
                    if err != ERROR_IO_PENDING:
                        first_err = err
                        _drain_inline()
                        raise OSError(first_err, f"ReadFile failed for page {pid}")
                inflight += 1
            bytes_x = wintypes.DWORD(0)
            comp_key = ctypes.c_void_p(0)
            ov_ptr = ctypes.POINTER(OVERLAPPED)()
            while inflight > 0:
                ok = kernel32.GetQueuedCompletionStatus(
                    self.iocp, ctypes.byref(bytes_x), ctypes.byref(comp_key),
                    ctypes.byref(ov_ptr), 30000
                )
                if not ok:
                    err = ctypes.get_last_error()
                    if ov_ptr:
                        inflight -= 1
                    _drain_inline()
                    raise OSError(err, "GetQueuedCompletionStatus failed")
                if ov_ptr:
                    inflight -= 1
                else:
                    _drain_inline()
                    raise OSError("GetQueuedCompletionStatus returned null OVERLAPPED")
                if bytes_x.value != pb:
                    _drain_inline()
                    raise OSError(38, f"Short NVMe read: got {bytes_x.value}/{pb}")
            if use_gpu:
                self.gpu_banks[0][:n_total].copy_(self.banks[0][:n_total], non_blocking=True)
                consume_fn(self.gpu_banks[0][:n_total], n_total, sorted_ids)
                torch.cuda.current_stream().synchronize()
            else:
                consume_fn(self.banks[0][:n_total], n_total, sorted_ids)
            return n_total * pb

        # Multi-bank continuous sliding-window producer-consumer path (persistent worker!)
        chunks = [sorted_ids[i:i + bp] for i in range(0, n_total, bp)]
        free_q: queue.Queue = queue.Queue()
        for b in range(self.num_banks):
            free_q.put(b)
        ready_q: queue.Queue = queue.Queue()
        self._job_q.put((chunks, free_q, ready_q))

        if not use_gpu:
            while True:
                item = ready_q.get()
                if item is None:
                    break
                if item[0] == "ERR":
                    raise item[1]
                b_id, n_b, ch = item
                consume_fn(self.banks[b_id][:n_b], n_b, ch)
                free_q.put(b_id)
        else:
            h2d_done = self._h2d_done
            comp_done = self._comp_done
            pending_free: list[int | None] = [None, None]
            g_idx = 0

            while True:
                item = ready_q.get()
                if item is None:
                    break
                if item[0] == "ERR":
                    raise item[1]
                b_id, n_b, ch = item
                g = g_idx & 1
                g_idx += 1

                if pending_free[g] is not None:
                    h2d_done[g].synchronize()
                    free_q.put(pending_free[g])
                    pending_free[g] = None

                # ONE single contiguous 4 MiB non-blocking PCIe Gen4 DMA!
                with torch.cuda.stream(self.copy_stream):
                    if g_idx > 2:
                        self.copy_stream.wait_event(comp_done[g])
                    self.gpu_banks[g][:n_b].copy_(self.banks[b_id][:n_b], non_blocking=True)
                    h2d_done[g].record(self.copy_stream)

                torch.cuda.current_stream().wait_event(h2d_done[g])
                consume_fn(self.gpu_banks[g][:n_b], n_b, ch)
                comp_done[g].record(torch.cuda.current_stream())
                pending_free[g] = b_id

            for g in range(2):
                if pending_free[g] is not None:
                    h2d_done[g].synchronize()
                    free_q.put(pending_free[g])
            torch.cuda.current_stream().synchronize()

        return n_total * pb


def seed_spherical_centroids(sample_k: torch.Tensor, num_buckets: int,
                             iters: int = 6, seed: int = 2026) -> torch.Tensor:
    """
    Farthest-first (k-means++ greedy spread) spherical centroid seeder + fast cosine k-means.
    Eliminates the ~37% birthday-paradox cluster collisions of uniform random initialization so
    online streaming buckets stay tight and semantically pure!
    """
    kn = torch.nn.functional.normalize(sample_k.float(), dim=-1)
    n, d = kn.shape
    num_buckets = min(num_buckets, n)
    cents = torch.empty((num_buckets, d), dtype=torch.float32, device=kn.device)
    g = torch.Generator(device=kn.device).manual_seed(seed)
    idx0 = int(torch.randint(0, n, (1,), device=kn.device, generator=g).item())
    cents[0] = kn[idx0]
    max_sim = kn @ cents[0]  # [n]
    for b in range(1, num_buckets):
        next_idx = int(max_sim.argmin().item())
        cents[b] = kn[next_idx]
        sim_b = kn @ cents[b]
        max_sim = torch.maximum(max_sim, sim_b)
    for _ in range(iters):
        asg = (kn @ cents.T).argmax(dim=-1)
        nc = torch.zeros_like(cents)
        nc.index_add_(0, asg, kn)
        # Keep existing centroid if any bucket became empty
        counts = torch.bincount(asg, minlength=num_buckets).unsqueeze(-1)
        cents = torch.where(counts > 0, torch.nn.functional.normalize(nc + 1e-6, dim=-1), cents)
    return cents


class GoldwaveBucketIngestor:
    """
    Online Streaming Write-Time Superblock Bucketer (Unsorted Data -> Coherent 64 KB NVMe).
    Routes incoming unsorted FP16 (K, V) 128D particles via a fast spherical-centroid / WHT
    router into `num_buckets` RAM staging buffers (each 64 KB = 128 particles; e.g., 256 buckets
    = 16 MB total -> fits inside Ryzen 9 3900X 64 MB L3!).

    Every time a bucket reaches 128 particles, it flushes ONE aligned 64 KB sequential superblock
    directly to NVMe (FILE_FLAG_NO_BUFFERING) and records its Tier-1 Wave Directory entry
    (mu_b, w_b, r_b, valid_count). Zero offline sorting, zero 4K write amplification!
    """

    def __init__(self, nvme_path: str, centroids: torch.Tensor, head_dim: int = 128,
                 toks_per_page: int = 128, flush_batch_pages: int = 16):
        """
        centroids: [num_buckets, head_dim] float32 unit-normalized routing anchors
                   (e.g., seeded from the first ~1-2k tokens via fast 4-iter spherical k-means!).
        """
        self.nvme_path = nvme_path
        self.head_dim = head_dim
        self.toks_per_page = toks_per_page
        self.page_bytes = 2 * toks_per_page * head_dim * 2  # 65,536 B
        assert self.page_bytes == 65536
        self.device = centroids.device
        self.centroids = torch.nn.functional.normalize(centroids.float(), dim=-1)  # [B, D]
        self.num_buckets = self.centroids.shape[0]
        self.flush_batch_pages = flush_batch_pages

        # L3-resident RAM staging buffers per bucket
        self.k_stage = torch.zeros((self.num_buckets, toks_per_page, head_dim), dtype=torch.float16)
        self.v_stage = torch.zeros((self.num_buckets, toks_per_page, head_dim), dtype=torch.float16)
        self.counts = [0] * self.num_buckets

        # Aligned pinned flush buffer for sequential direct NVMe writes
        self._flush_buf = torch.empty(
            (flush_batch_pages, 2, toks_per_page, head_dim), dtype=torch.float16, pin_memory=True
        )
        self._flush_n = 0

        self.h = kernel32.CreateFileW(
            nvme_path, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, None
        )
        if self.h == INVALID_HANDLE_VALUE:
            raise OSError(ctypes.get_last_error(), f"CreateFileW failed: {nvme_path}")

        self.mu_list = []
        self.w_list = []
        self.r_list = []
        self.valid_counts = []
        self.pages_written = 0
        self.bytes_written = 0

    def _flush_nvme_buf(self):
        if self._flush_n == 0:
            return
        nbytes = self._flush_n * self.page_bytes
        written = wintypes.DWORD(0)
        ok = kernel32.WriteFile(
            self.h, ctypes.c_void_p(self._flush_buf.data_ptr()), nbytes, ctypes.byref(written), None
        )
        if not ok or written.value != nbytes:
            raise OSError(ctypes.get_last_error(), "Direct superblock flush failed")
        self.bytes_written += nbytes
        self.pages_written += self._flush_n
        self._flush_n = 0

    def _emit_page(self, k_page: torch.Tensor, v_page: torch.Tensor, valid_cnt: int):
        # Compute exact FP16-safe superblock wave summary over valid tokens
        kv = k_page[:valid_cnt].float()
        mu = kv.mean(dim=0).half()
        diff = kv - mu.float().unsqueeze(0)
        w = (diff.abs().max(dim=0).values * 1.004 + 1e-4).half()
        r = float(diff.norm(dim=-1).max().item()) * 1.002 + 1e-4

        # Zero-pad unused tail slots in partial final pages (V=0, K=large negative? Better: store valid_counts!)
        slot = self._flush_n
        self._flush_buf[slot, 0].zero_()
        self._flush_buf[slot, 1].zero_()
        self._flush_buf[slot, 0, :valid_cnt].copy_(k_page[:valid_cnt])
        self._flush_buf[slot, 1, :valid_cnt].copy_(v_page[:valid_cnt])
        self._flush_n += 1

        self.mu_list.append(mu)
        self.w_list.append(w)
        self.r_list.append(r)
        self.valid_counts.append(valid_cnt)

        if self._flush_n == self.flush_batch_pages:
            self._flush_nvme_buf()

    def ingest_batch(self, k_in: torch.Tensor, v_in: torch.Tensor, mu_center: torch.Tensor | None = None):
        """
        Routes an unsorted chronological batch k_in, v_in [T, 128] FP16 into coherent buckets
        and flushes any full 64 KB superblocks straight to NVMe.
        """
        kf = k_in.to(self.device, dtype=torch.float32)
        if mu_center is not None:
            kf = kf - mu_center.to(self.device, dtype=torch.float32)
        kn = torch.nn.functional.normalize(kf, dim=-1)
        bucket_ids = (kn @ self.centroids.T).argmax(dim=-1).cpu()

        k_cpu = k_in.cpu().half()
        v_cpu = v_in.cpu().half()

        # Group incoming tokens by bucket_id for fast vectorized staging (zero Python per-token tensor copy!)
        order = torch.argsort(bucket_ids)
        b_sorted = bucket_ids[order]
        k_sorted = k_cpu[order]
        v_sorted = v_cpu[order]
        uniq_b, seg_counts = torch.unique_consecutive(b_sorted, return_counts=True)

        pos = 0
        tp = self.toks_per_page
        for b_t, sc_t in zip(uniq_b.tolist(), seg_counts.tolist()):
            end = pos + sc_t
            cur_pos = pos
            while cur_pos < end:
                c = self.counts[b_t]
                take = min(tp - c, end - cur_pos)
                self.k_stage[b_t, c:c + take].copy_(k_sorted[cur_pos:cur_pos + take])
                self.v_stage[b_t, c:c + take].copy_(v_sorted[cur_pos:cur_pos + take])
                c += take
                cur_pos += take
                if c == tp:
                    self._emit_page(self.k_stage[b_t], self.v_stage[b_t], tp)
                    self.counts[b_t] = 0
                else:
                    self.counts[b_t] = c
            pos = end

    def finalize(self):
        """Flushes any partially-filled tail buckets to NVMe and closes the direct handle."""
        try:
            for b in range(self.num_buckets):
                c = self.counts[b]
                if c > 0:
                    self._emit_page(self.k_stage[b], self.v_stage[b], c)
                    self.counts[b] = 0
            self._flush_nvme_buf()
        finally:
            if self.h:
                kernel32.CloseHandle(self.h)
                self.h = None

        mu_t = torch.stack(self.mu_list, dim=0)
        w_t = torch.stack(self.w_list, dim=0)
        r_t = torch.tensor(self.r_list, dtype=torch.float32)
        vc_t = torch.tensor(self.valid_counts, dtype=torch.int32)
        return mu_t, w_t, r_t, vc_t
