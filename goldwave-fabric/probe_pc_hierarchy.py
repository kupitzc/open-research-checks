"""
Goldwave-Fabric Hardware Roofline Probe (Windows Native Win32 IOCP + CUDA)
Measures the ACTUAL physical memory/storage/interconnect ladder on this PC:
  1. CPU L3 cache vs System DDR4 RAM read/write bandwidth
  2. PCIe Host <-> GPU DMA bandwidth (pageable vs pinned RAM)
  3. Real NVMe SSD bandwidth & latency via Win32 FILE_FLAG_NO_BUFFERING (bypasses OS
     page cache completely so results reflect real flash/PCIe physics, not RAM caching!):
       - Random 4 KB QD=1 (worst-case particle tax)
       - Random 4 KB QD=64 via Win32 I/O Completion Ports (IOCP)
       - Random 64 KB aligned superblocks QD=64 directly into CUDA Pinned Memory!
       - Sequential 256 KB QD=32 directly into CUDA Pinned Memory!
  4. Loopback TCP RTT & streaming throughput (network fabric baseline)

Creates a temporary 1.0 GiB aligned file on the NVMe drive and deletes it in finally:.
"""
import ctypes
from ctypes import wintypes
import os
import socket
import threading
import time
import torch

# Win32 kernel32 constants & signatures for Direct Async Overlapped IOCP I/O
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


def create_direct_test_file(path: str, total_bytes: int):
    """Writes a 1 GiB aligned test file using FILE_FLAG_NO_BUFFERING (no OS RAM cache pollution)."""
    chunk = 4 * 1024 * 1024  # 4 MiB aligned chunk
    assert total_bytes % chunk == 0
    buf = torch.randint(0, 255, (chunk,), dtype=torch.uint8, pin_memory=True)
    assert buf.data_ptr() % 4096 == 0, "Pinned CUDA buffer must be 4096-byte aligned"

    h = kernel32.CreateFileW(
        path, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, None
    )
    if h == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), f"CreateFileW write failed for {path}")
    t0 = time.perf_counter()
    try:
        written = wintypes.DWORD(0)
        n_chunks = total_bytes // chunk
        for _ in range(n_chunks):
            ok = kernel32.WriteFile(h, ctypes.c_void_p(buf.data_ptr()), chunk, ctypes.byref(written), None)
            if not ok or written.value != chunk:
                raise OSError(ctypes.get_last_error(), "WriteFile failed")
    finally:
        kernel32.CloseHandle(h)
    dt = time.perf_counter() - t0
    return (total_bytes / 1e9) / dt


def bench_nvme_iocp(path: str, offsets: list[int], block_bytes: int, qd: int):
    """
    Issues true unbuffered async overlapped NVMe reads directly into CUDA pinned memory
    via Win32 I/O Completion Ports (IOCP) at Queue Depth = qd.
    """
    h = kernel32.CreateFileW(
        path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
        FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED, None
    )
    if h == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), f"CreateFileW read failed for {path}")

    iocp = kernel32.CreateIoCompletionPort(h, None, 0, 0)
    if not iocp:
        kernel32.CloseHandle(h)
        raise OSError(ctypes.get_last_error(), "CreateIoCompletionPort failed")

    # Preallocate QD slots directly in CUDA Pinned Host Memory (page-aligned -> direct NVMe DMA target!)
    ring = torch.empty((qd, block_bytes), dtype=torch.uint8, pin_memory=True)
    base_ptr = ring.data_ptr()
    assert base_ptr % 4096 == 0, "CUDA pinned ring not 4096B aligned!"

    ovs = (OVERLAPPED * qd)()
    ov_to_slot = {ctypes.addressof(ovs[i]): i for i in range(qd)}
    n_ops = len(offsets)

    def submit(slot: int, file_off: int):
        ov = ovs[slot]
        ov.Internal = 0
        ov.InternalHigh = 0
        ov.Offset = file_off & 0xFFFFFFFF
        ov.OffsetHigh = (file_off >> 32) & 0xFFFFFFFF
        ov.hEvent = None
        br = wintypes.DWORD(0)
        ok = kernel32.ReadFile(
            h, ctypes.c_void_p(base_ptr + slot * block_bytes), block_bytes,
            ctypes.byref(br), ctypes.byref(ov)
        )
        if not ok:
            err = ctypes.get_last_error()
            if err != ERROR_IO_PENDING:
                raise OSError(err, f"ReadFile failed at offset {file_off}")

    t0 = time.perf_counter()
    try:
        inflight = 0
        next_idx = 0
        while inflight < qd and next_idx < n_ops:
            submit(inflight, offsets[next_idx])
            inflight += 1
            next_idx += 1

        completed = 0
        bytes_x = wintypes.DWORD(0)
        comp_key = ctypes.c_void_p(0)
        ov_ptr = ctypes.POINTER(OVERLAPPED)()

        while completed < n_ops:
            ok = kernel32.GetQueuedCompletionStatus(
                iocp, ctypes.byref(bytes_x), ctypes.byref(comp_key),
                ctypes.byref(ov_ptr), 30000
            )
            if not ok:
                raise OSError(ctypes.get_last_error(), "GetQueuedCompletionStatus failed")
            assert bytes_x.value == block_bytes
            completed += 1
            slot = ov_to_slot[ctypes.addressof(ov_ptr.contents)]
            if next_idx < n_ops:
                submit(slot, offsets[next_idx])
                next_idx += 1
    finally:
        kernel32.CloseHandle(iocp)
        kernel32.CloseHandle(h)

    dt = time.perf_counter() - t0
    total_gb = (n_ops * block_bytes) / 1e9
    gbs = total_gb / dt
    iops = n_ops / dt
    avg_us = (dt / n_ops) * 1e6 * qd  # Little's Law average per-IO service latency
    return gbs, iops, avg_us, dt * 1000.0


def bench_tcp_loopback():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    port = srv.getsockname()[1]
    srv.listen(1)

    def echo_server():
        conn, _ = srv.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # 1) 200 small 512B RPC round trips
        for _ in range(200):
            buf = b""
            while len(buf) < 512:
                buf += conn.recv(512 - len(buf))
            conn.sendall(b"x" * 64)
        # 2) 128 MB bulk receive
        rem = 128 * 1024 * 1024
        while rem > 0:
            chunk = conn.recv(min(rem, 1024 * 1024))
            if not chunk:
                break
            rem -= len(chunk)
        conn.sendall(b"OK")
        conn.close()
        srv.close()

    th = threading.Thread(target=echo_server, daemon=True)
    th.start()

    cli = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    cli.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    cli.connect(("127.0.0.1", port))

    payload = b"q" * 512
    t0 = time.perf_counter()
    for _ in range(200):
        cli.sendall(payload)
        r = b""
        while len(r) < 64:
            r += cli.recv(64 - len(r))
    rtt_us = (time.perf_counter() - t0) / 200 * 1e6

    bulk = bytes(4 * 1024 * 1024)
    t1 = time.perf_counter()
    for _ in range(32):
        cli.sendall(bulk)
    _ = cli.recv(2)
    bulk_gbs = (128 * 1024 * 1024 / 1e9) / (time.perf_counter() - t1)
    cli.close()
    th.join()
    return rtt_us, bulk_gbs


def main():
    print("=" * 88)
    print("GOLDWAVE-FABRIC HARDWARE ROOFLINE PROBE (REAL SILICON MEASUREMENTS)")
    print("=" * 88)
    print(f"GPU: {torch.cuda.get_device_name(0)} | PyTorch {torch.__version__} | CPU threads: {torch.get_num_threads()}")

    # 1. GPU HBM2e memcpy ceiling
    s_ev, e_ev = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    g_a = torch.empty(128 * 1024 * 1024, dtype=torch.float32, device="cuda")  # 512 MB
    g_b = torch.empty_like(g_a)
    for _ in range(5):
        g_b.copy_(g_a)
    torch.cuda.synchronize()
    s_ev.record()
    for _ in range(20):
        g_b.copy_(g_a)
    e_ev.record()
    torch.cuda.synchronize()
    hbm_gbs = (2 * 512 * 1024 * 1024 / 1e9) / (s_ev.elapsed_time(e_ev) / 20 / 1000.0)
    print(f"\n[1. GPU VRAM (HBM2e)]   512MB D2D memcpy          : {hbm_gbs:7.1f} GB/s")
    del g_a, g_b

    # 2. CPU L3 Cache vs System DDR4 RAM (PyTorch multi-threaded)
    c_l3_a = torch.randn(4 * 1024 * 1024, dtype=torch.float32)   # 16 MB (fits in 64 MB L3!)
    c_l3_b = torch.empty_like(c_l3_a)
    for _ in range(5):
        c_l3_b.copy_(c_l3_a)
    t0 = time.perf_counter()
    for _ in range(100):
        c_l3_b.copy_(c_l3_a)
    l3_gbs = (100 * 2 * 16 * 1024 * 1024 / 1e9) / (time.perf_counter() - t0)

    c_ram_a = torch.randn(64 * 1024 * 1024, dtype=torch.float32)  # 256 MB (exceeds 64 MB L3 -> pure DDR4!)
    c_ram_b = torch.empty_like(c_ram_a)
    c_ram_b.copy_(c_ram_a)
    t0 = time.perf_counter()
    for _ in range(15):
        c_ram_b.copy_(c_ram_a)
    ram_copy_gbs = (15 * 2 * 256 * 1024 * 1024 / 1e9) / (time.perf_counter() - t0)
    t0 = time.perf_counter()
    for _ in range(15):
        _ = c_ram_a.sum()
    ram_read_gbs = (15 * 256 * 1024 * 1024 / 1e9) / (time.perf_counter() - t0)
    print(f"[2. CPU Cache / DDR4]   16MB L3 copy              : {l3_gbs:7.1f} GB/s")
    print(f"                        256MB DDR4 read-only sum  : {ram_read_gbs:7.1f} GB/s")
    print(f"                        256MB DDR4 R+W copy       : {ram_copy_gbs:7.1f} GB/s")
    del c_l3_a, c_l3_b, c_ram_a, c_ram_b

    # 3. PCIe Gen4 x16 Host <-> RTX 3090 (Pageable vs Pinned)
    sz_mb = 256
    h_page = torch.empty(sz_mb * 1024 * 1024, dtype=torch.uint8)
    h_pin  = torch.empty(sz_mb * 1024 * 1024, dtype=torch.uint8, pin_memory=True)
    d_buf  = torch.empty(sz_mb * 1024 * 1024, dtype=torch.uint8, device="cuda")

    for _ in range(3):
        d_buf.copy_(h_page)
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(10):
        d_buf.copy_(h_page)
    torch.cuda.synchronize()
    pcie_page_gbs = (10 * sz_mb * 1024 * 1024 / 1e9) / (time.perf_counter() - t0)

    for _ in range(3):
        d_buf.copy_(h_pin, non_blocking=True)
    torch.cuda.synchronize()
    s_ev.record()
    for _ in range(20):
        d_buf.copy_(h_pin, non_blocking=True)
    e_ev.record()
    torch.cuda.synchronize()
    pcie_pin_h2d = (20 * sz_mb * 1024 * 1024 / 1e9) / (s_ev.elapsed_time(e_ev) / 1000.0)

    s_ev.record()
    for _ in range(20):
        h_pin.copy_(d_buf, non_blocking=True)
    e_ev.record()
    torch.cuda.synchronize()
    pcie_pin_d2h = (20 * sz_mb * 1024 * 1024 / 1e9) / (s_ev.elapsed_time(e_ev) / 1000.0)

    print(f"[3. PCIe Gen4 x16]      H2D Pageable (naive)      : {pcie_page_gbs:7.2f} GB/s")
    print(f"                        H2D Pinned DMA            : {pcie_pin_h2d:7.2f} GB/s ({pcie_pin_h2d/pcie_page_gbs:.2f}x over pageable)")
    print(f"                        D2H Pinned DMA            : {pcie_pin_d2h:7.2f} GB/s")
    del h_page, h_pin, d_buf

    # 4. Real NVMe SSD via Win32 FILE_FLAG_NO_BUFFERING + IOCP directly into CUDA Pinned Memory!
    tmp_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp_nvme_1gb.bin")
    total_bytes = 1024 * 1024 * 1024  # 1.0 GiB
    try:
        w_gbs = create_direct_test_file(tmp_file, total_bytes)
        print(f"\n[4. NVMe WD SN550]      Direct 4MB Seq Write (1GB): {w_gbs:7.2f} GB/s  (OS cache BYPASSED!)")

        rng = torch.Generator().manual_seed(2026)

        # 4a. Random 4 KB QD=1 (worst-case particle tax!)
        n_4k_qd1 = 2000
        offs_4k_1 = (torch.randint(0, total_bytes // 4096, (n_4k_qd1,), generator=rng) * 4096).tolist()
        gbs, iops, lat, _ = bench_nvme_iocp(tmp_file, offs_4k_1, 4096, qd=1)
        print(f"   Random   4 KB QD= 1 (naive particle tax)       : {gbs*1000:7.1f} MB/s  ({iops:7.0f} IOPS, avg {lat:5.1f} us)")

        # 4b. Random 4 KB QD=64 (IOCP async)
        n_4k_qd64 = 16000
        offs_4k_64 = (torch.randint(0, total_bytes // 4096, (n_4k_qd64,), generator=rng) * 4096).tolist()
        gbs4, iops4, lat4, _ = bench_nvme_iocp(tmp_file, offs_4k_64, 4096, qd=64)
        print(f"   Random   4 KB QD=64 (Win32 IOCP -> Pinned)     : {gbs4*1000:7.1f} MB/s  ({iops4:7.0f} IOPS, {gbs4/gbs:.1f}x vs QD1)")

        # 4c. Random 64 KB aligned superblocks QD=64 (Goldwave superblock target!)
        n_64k = 8192  # 512 MiB of random 64KB superblocks
        offs_64k = (torch.randint(0, total_bytes // 65536, (n_64k,), generator=rng) * 65536).tolist()
        gbs64, iops64, lat64, _ = bench_nvme_iocp(tmp_file, offs_64k, 65536, qd=64)
        print(f"   Random  64 KB QD=64 (Goldwave superblocks)     : {gbs64*1000:7.1f} MB/s  ({iops64:7.0f} IOPS, {gbs64/gbs:.1f}x vs 4K QD1)")

        # 4d. Sequential 256 KB QD=32 directly into CUDA Pinned Memory (full 1 GiB)
        offs_seq = [i * 262144 for i in range(total_bytes // 262144)]
        gbs_seq, iops_seq, _, _ = bench_nvme_iocp(tmp_file, offs_seq, 262144, qd=32)
        print(f"   Seq    256 KB QD=32 (Direct -> CUDA Pinned)    : {gbs_seq*1000:7.1f} MB/s  ({gbs_seq/gbs:.1f}x vs 4K QD1)")
    finally:
        if os.path.exists(tmp_file):
            os.remove(tmp_file)

    # 5. Network loopback baseline
    rtt_us, tcp_gbs = bench_tcp_loopback()
    print(f"\n[5. TCP Network Loop]   512B RPC RTT              : {rtt_us:7.1f} us")
    print(f"                        128MB TCP bulk stream     : {tcp_gbs:7.2f} GB/s")


if __name__ == "__main__":
    main()
