"""
Optional JIT compiler & loader for `iocp_native.cpp` (Win32 native C++ sliding-window IOCP
+ C++ SuperblockLRU). Uses `sys.base_prefix` so MSVC linking works cleanly inside Windows
virtual environments (`venv`) as well as base Python installs, and falls back gracefully
to pure-Python `ctypes` if MSVC is unavailable.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
import sysconfig
import tempfile
from functools import lru_cache
from pathlib import Path

import torch


def _build_windows_iocp(src: Path, output: Path) -> None:
    from setuptools._distutils.ccompiler import new_compiler

    compiler = new_compiler(compiler="msvc")
    includes = [
        sysconfig.get_path("include"),
        str(Path(torch.__file__).parent / "include"),
    ]
    lib_dirs = []
    for prefix in (sys.base_prefix, sys.prefix):
        d = str(Path(prefix) / "libs")
        if os.path.isdir(d) and d not in lib_dirs:
            lib_dirs.append(d)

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


@lru_cache(maxsize=1)
def load_native_iocp():
    if os.name != "nt":
        return None
    src = Path(__file__).with_name("iocp_native.cpp")
    if not src.exists():
        return None
    cache = Path.home() / ".cache" / "goldwave_fabric"
    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(
        src.read_bytes() + f"{sys.version_info[:2]}:{torch.__version__}".encode()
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
