"""
JIT compiler/loader for `iocp_native.cpp` (Win32 native C++ sliding-window IOCP + C++ SuperblockLRU)
PLUS real slot-preserving fallback backends:
  - WindowsFallbackFileReader: pure-Python Win32 IOCP with CancelIoEx + full drain + mutex serialization.
  - PosixDirectFileReader: Linux/POSIX `O_DIRECT` + multi-threaded `os.pread` into exact staging slots.
  - PySuperblockLRU: exact transactional Python mirror of C++ `SuperblockLRU`.

Zero silent failure when `require_native=True`; real tested slot-preserving fallback otherwise (K02/K03/K07).
"""
from __future__ import annotations

import collections
import concurrent.futures
import ctypes
import hashlib
import importlib.util
import os
import sys
import sysconfig
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

import torch


def _build_windows_iocp(src: Path, output: Path) -> None:
    from setuptools._distutils.ccompiler import new_compiler

    compiler = new_compiler(compiler="msvc")
    inc_main = sysconfig.get_path("include")
    includes = [str(Path(torch.__file__).parent / "include")]
    if inc_main and os.path.isfile(os.path.join(inc_main, "Python.h")):
        includes.insert(0, inc_main)
    else:
        env_inc = os.environ.get("PYTHON_INCLUDE_DIR", "").strip()
        if env_inc and os.path.isfile(os.path.join(env_inc, "Python.h")):
            includes.insert(0, env_inc)
        elif inc_main:
            includes.insert(0, inc_main)
    lib_dirs = []
    for prefix in (sys.base_prefix, sys.prefix):
        d = str(Path(prefix) / "libs")
        if os.path.isdir(d) and d not in lib_dirs:
            lib_dirs.append(d)
    env_lib = os.environ.get("PYTHON_LIB_DIR", "").strip()
    if env_lib and os.path.isdir(env_lib) and env_lib not in lib_dirs:
        lib_dirs.append(env_lib)

    objects = compiler.compile(
        [str(src)],
        output_dir=str(output.parent),
        include_dirs=includes,
        extra_postargs=["/std:c++17", "/O2", "/EHsc", "/utf-8"],
    )
    compiler.link_shared_object(
        objects,
        str(output),
        library_dirs=lib_dirs,
        extra_postargs=[f"/IMPLIB:{output.with_suffix('.lib')}"],
    )


@lru_cache(maxsize=2)
def _load_native_cached(require_native: bool):
    if os.name != "nt":
        if require_native:
            raise RuntimeError("Native Win32 IOCP extension is only supported on Windows (use PosixDirectFileReader on Linux).")
        return None
    src = Path(__file__).with_name("iocp_native.cpp")
    if not src.exists():
        if require_native:
            raise FileNotFoundError(f"Missing native IOCP source: {src}")
        return None
    try:
        cache = Path.home() / ".cache" / "goldwave_fabric"
        cache.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(
            src.read_bytes() + f"py{sys.version_info[:2]}".encode()
        ).hexdigest()[:16]
        ext = sysconfig.get_config_var("EXT_SUFFIX") or ".pyd"
        target = cache / f"_goldwave_iocp_{key}{ext}"
        if not target.exists():
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                out = Path(tmp) / target.name
                _build_windows_iocp(src, out)
                out.replace(target)
        spec = importlib.util.spec_from_file_location("_goldwave_iocp", target)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        if require_native:
            raise
        return None


def load_native_iocp(*, require_native: bool = False):
    return _load_native_cached(bool(require_native))


class PySuperblockLRU:
    """Exact transactional Python mirror of C++ SuperblockLRU (K03/K07)."""

    def __init__(self, capacity: int):
        self._capacity = int(capacity)
        self._order: collections.OrderedDict[int, tuple[int, bool]] = collections.OrderedDict()
        self._free_slots: list[int] = list(range(self._capacity - 1, -1, -1)) if self._capacity > 0 else []
        self._pending: list[int] = []

    def reset(self) -> None:
        self._order.clear()
        self._pending.clear()
        self._free_slots = list(range(self._capacity - 1, -1, -1)) if self._capacity > 0 else []

    def capacity(self) -> int:
        return self._capacity

    def size(self) -> int:
        return len(self._order)

    def commit_pending(self) -> None:
        for pid in self._pending:
            val = self._order.get(pid)
            if val is not None:
                self._order[pid] = (val[0], True)
        self._pending.clear()

    def rollback_pending(self) -> None:
        for pid in self._pending:
            val = self._order.get(pid)
            if val is not None and not val[1]:
                self._free_slots.append(val[0])
                del self._order[pid]
        self._pending.clear()

    def invalidate(self, pids: list[int]) -> None:
        for pid in pids:
            val = self._order.pop(int(pid), None)
            if val is not None:
                self._free_slots.append(val[0])

    def acquire(self, pids: list[int], commit: bool = True):
        if self._pending:
            self.rollback_pending()
        if len(set(pids)) > self._capacity:
            raise ValueError("unique batch pages exceed SuperblockLRU capacity")
        n = len(pids)
        slots = [-1] * n
        miss_pos: list[int] = []
        hits = 0

        for i, pid in enumerate(pids):
            val = self._order.get(pid)
            if val is not None and val[1]:
                self._order.move_to_end(pid)
                slots[i] = val[0]
                hits += 1
            else:
                miss_pos.append(i)

        reads: list[tuple[int, int]] = []
        upload_slots: list[int] = []
        for pos in miss_pos:
            pid = int(pids[pos])
            dup = self._order.get(pid)
            if dup is not None:
                slots[pos] = dup[0]
                continue
            if self._free_slots:
                slot = self._free_slots.pop()
            else:
                _, (slot, _) = self._order.popitem(last=False)
            self._order[pid] = (slot, bool(commit))
            if not commit:
                self._pending.append(pid)
            slots[pos] = slot
            reads.append((pid, len(upload_slots)))
            upload_slots.append(slot)
        return slots, reads, upload_slots, hits


class WindowsFallbackFileReader:
    """Slot-preserving pure-Python Win32 IOCP reader with CancelIoEx drain and serialization (K02/K07)."""

    def __init__(self, path: str, page_bytes: int = 65536, qd: int = 64):
        from ctypes import wintypes
        from nvme_iocp import (
            ERROR_IO_PENDING,
            FILE_FLAG_NO_BUFFERING,
            FILE_FLAG_OVERLAPPED,
            FILE_SHARE_READ,
            FILE_SHARE_WRITE,
            GENERIC_READ,
            INVALID_HANDLE_VALUE,
            OPEN_EXISTING,
            OVERLAPPED,
            kernel32,
        )

        if page_bytes <= 0 or (page_bytes % 4096) != 0:
            raise ValueError("page_bytes must be a positive multiple of 4096")
        self._k32 = kernel32
        self._wintypes = wintypes
        self._OVERLAPPED = OVERLAPPED
        self._ERROR_IO_PENDING = ERROR_IO_PENDING
        self._k32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        self._k32.CancelIoEx.restype = wintypes.BOOL

        self._mu = threading.Lock()
        self.page_bytes = int(page_bytes)
        self.qd = max(1, int(qd))
        self.direct_io = True
        self.h = kernel32.CreateFileW(
            path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
            FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED, None,
        )
        if self.h == INVALID_HANDLE_VALUE:
            raise OSError(ctypes.get_last_error(), f"CreateFileW failed: {path}")
        self.iocp = kernel32.CreateIoCompletionPort(self.h, None, 0, 0)
        if not self.iocp:
            err = ctypes.get_last_error()
            kernel32.CloseHandle(self.h)
            self.h = None
            raise OSError(err, "CreateIoCompletionPort failed")
        self._ovs = (OVERLAPPED * self.qd)()
        self._ov_to_q = {ctypes.addressof(self._ovs[i]): i for i in range(self.qd)}

    def close(self) -> None:
        with self._mu:
            if getattr(self, "iocp", None):
                self._k32.CloseHandle(self.iocp)
                self.iocp = None
            if getattr(self, "h", None):
                self._k32.CloseHandle(self.h)
                self.h = None

    def __del__(self):
        self.close()

    def read_pages(
        self,
        dst_base_addr: int,
        max_slots: int,
        entries: list[tuple[int, int]],
        timeout_ms: int = 30000,
    ) -> None:
        with self._mu:
            total = len(entries)
            if total == 0:
                return
            if not self.h or not self.iocp:
                raise RuntimeError("WindowsFallbackFileReader is closed")
            if dst_base_addr == 0 or (dst_base_addr % 4096) != 0:
                raise ValueError("dst_base_addr must be non-null and 4096-byte aligned")
            for _, slot in entries:
                if slot < 0 or slot >= max_slots:
                    raise IndexError(f"dst slot {slot} out of range (max_slots={max_slots})")

            pb = self.page_bytes
            q = min(self.qd, total)
            free_q = list(range(q - 1, -1, -1))
            next_i = 0
            inflight = 0
            first_err = 0
            cancelled = False
            br = self._wintypes.DWORD(0)
            bytes_x = self._wintypes.DWORD(0)
            comp_key = ctypes.c_void_p(0)
            ov_ptr = ctypes.POINTER(self._OVERLAPPED)()

            def trigger_cancel():
                nonlocal cancelled
                if not cancelled and inflight > 0:
                    self._k32.CancelIoEx(self.h, None)
                    cancelled = True

            while True:
                while inflight < q and next_i < total and first_err == 0:
                    qi = free_q.pop()
                    pid, slot = entries[next_i]
                    next_i += 1
                    ov = self._ovs[qi]
                    off = int(pid) * pb
                    ov.Internal = 0
                    ov.InternalHigh = 0
                    ov.Offset = off & 0xFFFFFFFF
                    ov.OffsetHigh = (off >> 32) & 0xFFFFFFFF
                    ov.hEvent = None
                    ok = self._k32.ReadFile(
                        self.h,
                        ctypes.c_void_p(dst_base_addr + int(slot) * pb),
                        pb,
                        ctypes.byref(br),
                        ctypes.byref(ov),
                    )
                    if not ok:
                        err = ctypes.get_last_error()
                        if err != self._ERROR_IO_PENDING:
                            first_err = err
                            free_q.append(qi)
                            trigger_cancel()
                            break
                    inflight += 1

                if inflight == 0:
                    break

                wait_ms = 0xFFFFFFFF if cancelled else int(timeout_ms)
                ok = self._k32.GetQueuedCompletionStatus(
                    self.iocp, ctypes.byref(bytes_x), ctypes.byref(comp_key),
                    ctypes.byref(ov_ptr), wait_ms,
                )
                if not ok:
                    err = ctypes.get_last_error()
                    if first_err == 0:
                        first_err = err
                    if not ov_ptr:
                        trigger_cancel()
                        continue
                    qi = self._ov_to_q[ctypes.addressof(ov_ptr.contents)]
                    free_q.append(qi)
                    inflight -= 1
                    trigger_cancel()
                    continue
                if ov_ptr:
                    qi = self._ov_to_q[ctypes.addressof(ov_ptr.contents)]
                    free_q.append(qi)
                    inflight -= 1
                if bytes_x.value != pb:
                    if first_err == 0:
                        first_err = 38  # ERROR_HANDLE_EOF
                    trigger_cancel()

            if first_err != 0:
                raise OSError(first_err, "WindowsFallbackFileReader::read_pages failed")


class PosixDirectFileReader:
    """Linux/POSIX direct I/O (`O_DIRECT` + `os.pread` thread pool) reader with exact slot ordering (K07/K11)."""

    def __init__(self, path: str, page_bytes: int = 65536, qd: int = 32, require_direct: bool = False):
        if page_bytes <= 0 or (page_bytes % 4096) != 0:
            raise ValueError("page_bytes must be a positive multiple of 4096")
        self._mu = threading.Lock()
        self.page_bytes = int(page_bytes)
        self.qd = max(1, min(32, int(qd)))
        self.direct_io = False
        flags = os.O_RDONLY
        o_direct = getattr(os, "O_DIRECT", 0)
        self.fd: int | None = None
        if o_direct:
            try:
                self.fd = os.open(path, flags | o_direct)
                self.direct_io = True
            except OSError:
                if require_direct:
                    raise
                self.fd = os.open(path, flags)
                self.direct_io = False
        else:
            if require_direct:
                raise RuntimeError("O_DIRECT is unavailable on this platform")
            self.fd = os.open(path, flags)
        self._libc = None
        if self.direct_io:
            try:
                self._libc = ctypes.CDLL("libc.so.6", use_errno=True)
                self._libc.pread.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_longlong]
                self._libc.pread.restype = ctypes.c_ssize_t
            except OSError:
                self._libc = None
                # Re-open buffered if libc pread unavailable for direct aligned pointer writes
                os.close(self.fd)
                if require_direct:
                    raise RuntimeError("libc.so.6 pread unavailable for O_DIRECT aligned reads")
                self.fd = os.open(path, flags)
                self.direct_io = False
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.qd)

    def close(self) -> None:
        with self._mu:
            if getattr(self, "_pool", None) is not None:
                self._pool.shutdown(wait=True)
                self._pool = None
            if getattr(self, "fd", None) is not None:
                os.close(self.fd)
                self.fd = None

    def __del__(self):
        self.close()

    def read_pages(
        self,
        dst_base_addr: int,
        max_slots: int,
        entries: list[tuple[int, int]],
        timeout_ms: int = 30000,
    ) -> None:
        with self._mu:
            if not entries:
                return
            if self.fd is None or self._pool is None:
                raise RuntimeError("PosixDirectFileReader is closed")
            if dst_base_addr == 0 or (dst_base_addr % 4096) != 0:
                raise ValueError("dst_base_addr must be non-null and 4096-byte aligned")
            for _, slot in entries:
                if slot < 0 or slot >= max_slots:
                    raise IndexError(f"dst slot {slot} out of range")

            pb = self.page_bytes
            fd = self.fd
            libc = self._libc

            def _read_one(item: tuple[int, int]) -> None:
                pid, slot = item
                off = int(pid) * pb
                dst = dst_base_addr + int(slot) * pb
                if libc is not None:
                    n = libc.pread(fd, ctypes.c_void_p(dst), pb, off)
                    if n != pb:
                        err = ctypes.get_errno() if n < 0 else 5
                        raise OSError(err, f"O_DIRECT pread short/failed for page {pid}: got {n}/{pb}")
                else:
                    buf = os.pread(fd, pb, off)
                    if len(buf) != pb:
                        raise EOFError(f"Short pread for page {pid}: got {len(buf)}/{pb}")
                    ctypes.memmove(dst, buf, pb)

            futs = [self._pool.submit(_read_one, item) for item in entries]
            first_exc: BaseException | None = None
            for fut in futs:
                try:
                    fut.result()
                except BaseException as exc:
                    if first_exc is None:
                        first_exc = exc
            if first_exc is not None:
                raise first_exc


def open_page_reader(
    path: str,
    page_bytes: int = 65536,
    qd: int = 64,
    *,
    require_native: bool = False,
    force_fallback: bool = False,
    require_direct: bool = False,
):
    """Open the best verified slot-preserving page reader for the current OS."""
    if os.name == "nt":
        if not force_fallback:
            mod = load_native_iocp(require_native=require_native)
            if mod is not None:
                return mod.IOCPFileReader(path, page_bytes, qd), "win32_native_iocp", True
        return WindowsFallbackFileReader(path, page_bytes, qd), "win32_python_iocp", True
    if require_native:
        raise RuntimeError("Win32 native IOCP requested on non-Windows OS")
    rdr = PosixDirectFileReader(path, page_bytes, min(32, qd), require_direct=require_direct)
    return rdr, ("posix_o_direct" if rdr.direct_io else "posix_pread_buffered"), rdr.direct_io


def create_superblock_lru(capacity: int, *, require_native: bool = False, force_fallback: bool = False):
    if os.name == "nt" and not force_fallback:
        mod = load_native_iocp(require_native=require_native)
        if mod is not None:
            return mod.SuperblockLRU(capacity)
    return PySuperblockLRU(capacity)
