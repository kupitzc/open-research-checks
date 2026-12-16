"""
Goldwave-Fabric v3: Layer-Streaming Prefill + K-Means++ 64 KiB Superblocks +
Coordinate-Wise Superblock (kmin, kmax) Box-Bound Ranking + Cross-Platform Direct I/O
(Win32 Native C++ Sliding-Window IOCP / Python Win32 Fallback / Linux O_DIRECT pread)
+ Transactional GPU Superblock LRU.

Engineering improvements integrated after head-to-head benchmarking against PocketKV
(karankulshrestha/Pocketkv, Apache-2.0) and R01 cross-family adversarial audits (K01-K08):
  1. Per-superblock coordinate-wise (kmin, kmax) box-bound ranking over k-means++
     bucketed 64 KiB (128-token) superblocks (approximate page ranker: avoids mean-only
     washout in tested 16k needles, but does not guarantee retrieval at a fixed budget
     because coordinate envelopes can overestimate true max dot products and BF16 rounds).
  2. Layer-at-a-time streaming prefill — reuses a single [1, Hkv, T, D] GPU scratch pair
     across all layers and flushes each layer directly to storage (FILE_FLAG_NO_BUFFERING
     on Windows, O_DIRECT on Linux when supported).
  3. Double-buffered pinned staging banks with per-bank CUDA Events (K01): host waits on
     each bank's H2D completion event before refilling, resizing, or closing — eliminates
     async DMA staging races in both LRU and pure-cold full-selection modes.
  4. Transactional SuperblockLRU (K03): fills are published ONLY after both storage read
     and GPU index_copy_ succeed, and rolled back automatically on any error.
  5. Strict hot-KV capacity guard (K06) and real slot-preserving fallback + Linux O_DIRECT
     parity (K07) — zero silent skip or unusable fallback.

Supports both Qwen2 (e.g. Qwen/Qwen2.5-1.5B-Instruct, Qwen/Qwen2.5-7B-Instruct)
and Qwen3 (e.g. Qwen/Qwen3-1.7B, Qwen/Qwen3-8B).
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import time
import torch
import torch.nn.functional as F

from fabric_node import HEAD_DIM, PAGE_BYTES, TOKS_PER_PAGE
from iocp_native import create_superblock_lru, open_page_reader
from nvme_iocp import seed_spherical_centroids


def _rotate_half(x: torch.Tensor) -> torch.Tensor:
    x1, x2 = x.chunk(2, dim=-1)
    return torch.cat((-x2, x1), dim=-1)


def _apply_rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    return x * cos[:, None] + _rotate_half(x) * sin[:, None]


def _aligned_pinned(nbytes: int) -> torch.Tensor:
    raw = torch.empty(nbytes + 4096, dtype=torch.uint8, pin_memory=torch.cuda.is_available())
    off = (-raw.data_ptr()) % 4096
    return raw[off: off + nbytes]


class _DirectPageWriter:
    """Cross-platform 4096B-aligned sequential page writer (Win32 NO_BUFFERING or POSIX O_DIRECT)."""

    def __init__(self, path: str, require_direct: bool = False):
        self.path = path
        self.direct_io = False
        self._h = None
        self._fd = None
        self._libc = None
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            from nvme_iocp import (
                CREATE_ALWAYS,
                FILE_FLAG_NO_BUFFERING,
                GENERIC_WRITE,
                INVALID_HANDLE_VALUE,
                kernel32,
            )
            self._k32 = kernel32
            h = kernel32.CreateFileW(
                path, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, None
            )
            if h == INVALID_HANDLE_VALUE:
                raise OSError(ctypes.get_last_error(), f"CreateFileW failed: {path}")
            self._h = h
            self.direct_io = True
        else:
            flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
            o_direct = getattr(os, "O_DIRECT", 0)
            if o_direct:
                try:
                    self._fd = os.open(path, flags | o_direct, 0o644)
                    self._libc = ctypes.CDLL("libc.so.6", use_errno=True)
                    self._libc.write.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
                    self._libc.write.restype = ctypes.c_ssize_t
                    self.direct_io = True
                except OSError:
                    if require_direct:
                        raise
                    if self._fd is not None:
                        os.close(self._fd)
                    self._fd = os.open(path, flags, 0o644)
                    self._libc = None
                    self.direct_io = False
            else:
                if require_direct:
                    raise RuntimeError("O_DIRECT unavailable on this platform")
                self._fd = os.open(path, flags, 0o644)

    def write_aligned(self, buf_u8: torch.Tensor, nbytes: int) -> None:
        if nbytes <= 0:
            return
        if os.name == "nt":
            from ctypes import wintypes
            written = wintypes.DWORD(0)
            ok = self._k32.WriteFile(
                self._h, ctypes.c_void_p(buf_u8.data_ptr()), nbytes, ctypes.byref(written), None
            )
            if not ok or written.value != nbytes:
                raise OSError(ctypes.get_last_error(), "Direct NVMe write failed")
        elif self._libc is not None:
            ptr = buf_u8.data_ptr()
            rem = nbytes
            off = 0
            while rem > 0:
                w = self._libc.write(self._fd, ctypes.c_void_p(ptr + off), rem)
                if w <= 0:
                    raise OSError(ctypes.get_errno(), "O_DIRECT write failed")
                off += int(w)
                rem -= int(w)
        else:
            raw = memoryview(buf_u8[:nbytes].numpy())
            rem = nbytes
            off = 0
            while rem > 0:
                w = os.write(self._fd, raw[off:off + rem])
                if w <= 0:
                    raise OSError("POSIX write returned 0")
                off += w
                rem -= w

    def close(self) -> None:
        if self._h is not None:
            self._k32.CloseHandle(self._h)
            self._h = None
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None


class GoldwaveV3Engine:
    """
    Direct-loop Qwen2 / Qwen3 cold-NVMe inference engine with 64 KiB k-means++ superblocks,
    coordinate-wise (kmin, kmax) superblock box bounds, double-buffered fenced staging,
    cross-platform direct I/O, and transactional GPU Superblock LRU.
    """

    def __init__(
        self,
        model_id: str,
        nvme_path: str,
        dtype: torch.dtype = torch.bfloat16,
        device: str = "cuda",
        n_sink: int = 64,
        n_recent: int = 64,
        max_gen: int = 128,
        num_buckets: int = 48,
        bucketed: bool = True,
        gpu_lru_mib: float = 0.0,
        prefill_chunk: int = 2048,
        require_native: bool = False,
        force_fallback: bool = False,
        require_direct: bool = False,
        local_files_only: bool = False,
    ):
        self.model_id = model_id
        self.nvme_path = os.path.abspath(nvme_path)
        self.dtype = dtype
        self.device = device
        self.n_sink = n_sink
        self.n_recent = n_recent
        self.max_gen = max_gen
        self.num_buckets = num_buckets
        self.bucketed = bucketed
        self.gpu_lru_mib = gpu_lru_mib
        self.prefill_chunk = prefill_chunk
        self.require_native = bool(require_native)
        self.force_fallback = bool(force_fallback)
        self.require_direct = bool(require_direct)

        from transformers import AutoModelForCausalLM

        hf = AutoModelForCausalLM.from_pretrained(
            model_id, dtype=dtype, attn_implementation="sdpa", local_files_only=local_files_only
        )
        self.hf = hf.to(device).eval()
        cfg = hf.config
        m = hf.model
        self.embed = m.embed_tokens
        self.layers = m.layers
        self.norm = m.norm
        self.rotary = m.rotary_emb
        self.lm_head = hf.lm_head

        self.n_layers = cfg.num_hidden_layers
        self.n_heads = cfg.num_attention_heads
        self.n_kv = cfg.num_key_value_heads
        self.head_dim = getattr(cfg, "head_dim", None) or (cfg.hidden_size // self.n_heads)
        if self.head_dim != HEAD_DIM:
            raise ValueError(f"GoldwaveV3Engine requires head_dim={HEAD_DIM}, got {self.head_dim}")
        self.n_rep = self.n_heads // self.n_kv
        self.has_qk_norm = hasattr(self.layers[0].self_attn, "q_norm")

        self.reader = None
        self.reader_backend = "none"
        self.reader_direct_io = False
        self.writer_direct_io = False
        self.lru = None
        self.gpu_pool = None
        # K01: Double-buffered pinned staging banks + per-bank CUDA Events!
        self.staging_u8: list[torch.Tensor] = []
        self.staging_t: list[torch.Tensor] = []
        self.bank_events: list[torch.cuda.Event] = []
        self.bank_in_use: list[bool] = [False, False]
        self._bank_idx: int = 0
        self.staging_cap = 0

        self.hot_k: list[torch.Tensor | None] = [None] * self.n_layers
        self.hot_v: list[torch.Tensor | None] = [None] * self.n_layers
        self.kmin: list[torch.Tensor | None] = [None] * self.n_layers
        self.kmax: list[torch.Tensor | None] = [None] * self.n_layers
        self.layer_head_page_start = [[0] * self.n_kv for _ in range(self.n_layers)]
        self.pages_per_head = 0
        self.total_cold_pages = 0
        self.total_cold_bytes = 0
        self.length = 0
        self.hot_len = 0
        self.hot_cap = 0
        self._hot_init_len = 0
        self._prefill_len = 0

        self.stats: dict[str, float] = {}
        self._reset_stats()

    def _reset_stats(self):
        self.stats = dict(
            nvme_bytes=0,
            pages_read=0,
            pages_attempted=0,
            pages_requested=0,
            lru_hits=0,
            io_wait_s=0.0,
            upload_s=0.0,
            score_s=0.0,
            lru_s=0.0,
        )

    def _sync_all_banks(self):
        if str(self.device).startswith("cuda") and self.bank_events:
            for b in range(len(self.bank_events)):
                if self.bank_in_use[b]:
                    self.bank_events[b].synchronize()
                    self.bank_in_use[b] = False

    def _qkv(self, attn, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor):
        B, T, _ = x.shape
        q = attn.q_proj(x).view(B, T, self.n_heads, self.head_dim)
        k = attn.k_proj(x).view(B, T, self.n_kv, self.head_dim)
        v = attn.v_proj(x).view(B, T, self.n_kv, self.head_dim)
        if self.has_qk_norm:
            q = attn.q_norm(q)
            k = attn.k_norm(k)
        q = _apply_rope(q.transpose(1, 2), cos, sin)
        k = _apply_rope(k.transpose(1, 2), cos, sin)
        v = v.transpose(1, 2)
        return q, k, v

    def _cos_sin(self, h: torch.Tensor, start: int, end: int):
        pos = torch.arange(start, end, device=self.device).unsqueeze(0)
        return self.rotary(h, pos)

    def _close_io(self):
        self._sync_all_banks()
        if self.reader is not None:
            self.reader.close()
            self.reader = None

    def close(self):
        self._close_io()

    def configure_gpu_lru(self, gpu_lru_mib: float, max_batch_pages: int = 256):
        """Allocate or resize optional GPU Superblock LRU pool and double-buffered fenced staging banks."""
        self._sync_all_banks()
        self.gpu_lru_mib = gpu_lru_mib
        self.gpu_pool = None
        self.lru = None
        if str(self.device).startswith("cuda"):
            torch.cuda.empty_cache()

        self.staging_cap = max(max_batch_pages, self.n_kv * 64)
        self.staging_u8 = [_aligned_pinned(self.staging_cap * PAGE_BYTES) for _ in range(2)]
        self.staging_t = [
            buf.view(self.dtype).view(self.staging_cap, 2, TOKS_PER_PAGE, self.head_dim)
            for buf in self.staging_u8
        ]
        self.bank_events = (
            [torch.cuda.Event(), torch.cuda.Event()] if str(self.device).startswith("cuda") else []
        )
        self.bank_in_use = [False, False]
        self._bank_idx = 0

        if gpu_lru_mib > 0:
            n_slots = int((gpu_lru_mib * (1024 * 1024)) // PAGE_BYTES)
            if n_slots < self.n_kv * 32:
                raise ValueError("gpu_lru_mib too small to hold a single layer batch")
            self.gpu_pool = torch.empty(
                (n_slots, 2, TOKS_PER_PAGE, self.head_dim),
                dtype=self.dtype,
                device=self.device,
            )
            self.lru = create_superblock_lru(
                n_slots,
                require_native=self.require_native,
                force_fallback=self.force_fallback,
            )

    @torch.inference_mode()
    def prefill_and_offload(self, input_ids: torch.Tensor) -> tuple[torch.Tensor, dict]:
        """
        Layer-at-a-time streaming prefill: reuses ONE [1, Hkv, T, D] GPU KV scratch pair
        across all layers, buckets each layer's cold tokens into 64 KiB superblocks, computes
        per-superblock (kmin, kmax) box bounds, and streams directly to storage.
        """
        self._close_io()
        B, T = input_ids.shape
        if B != 1 or T < 2:
            raise ValueError("GoldwaveV3Engine expects batch=1, T>=2")

        s_end = min(self.n_sink, T)
        rem_after_sink = max(0, T - s_end - self.n_recent)
        n_pages_h = rem_after_sink // TOKS_PER_PAGE
        n_cold = n_pages_h * TOKS_PER_PAGE
        r_start = s_end + n_cold
        hot_init_len = s_end + (T - r_start)
        hot_cap = hot_init_len + self.max_gen

        self.pages_per_head = n_pages_h
        self._hot_init_len = hot_init_len
        self._prefill_len = T
        self.hot_len = hot_init_len
        self.hot_cap = hot_cap
        self.length = T

        writer = _DirectPageWriter(self.nvme_path, require_direct=self.require_direct)
        self.writer_direct_io = writer.direct_io

        flush_cap = 32
        flush_u8 = _aligned_pinned(flush_cap * PAGE_BYTES)
        flush_buf = flush_u8.view(self.dtype).view(flush_cap, 2, TOKS_PER_PAGE, self.head_dim)
        flush_n = 0

        def flush_disk():
            nonlocal flush_n
            if flush_n == 0:
                return
            writer.write_aligned(flush_u8, flush_n * PAGE_BYTES)
            flush_n = 0

        is_cuda = str(self.device).startswith("cuda")
        if is_cuda:
            torch.cuda.synchronize()
        t_start = time.perf_counter()
        offload_s = 0.0
        cluster_s = 0.0
        global_page = 0

        try:
            hidden = self.embed(input_ids)
            kc = torch.empty((1, self.n_kv, T, self.head_dim), dtype=self.dtype, device=self.device)
            vc = torch.empty_like(kc)

            for li, layer in enumerate(self.layers):
                attn = layer.self_attn
                for s in range(0, T, self.prefill_chunk):
                    e = min(T, s + self.prefill_chunk)
                    h_ch = hidden[:, s:e]
                    cos, sin = self._cos_sin(h_ch, s, e)
                    q, k, v = self._qkv(attn, layer.input_layernorm(h_ch), cos, sin)
                    kc[:, :, s:e] = k
                    vc[:, :, s:e] = v
                    if s == 0:
                        o = F.scaled_dot_product_attention(q, kc[:, :, :e], vc[:, :, :e], is_causal=True, enable_gqa=True)
                    else:
                        q_pos = torch.arange(s, e, device=self.device)[:, None]
                        k_pos = torch.arange(e, device=self.device)[None, :]
                        cmask = k_pos <= q_pos
                        o = F.scaled_dot_product_attention(q, kc[:, :, :e], vc[:, :, :e], attn_mask=cmask, enable_gqa=True)
                    h_ch = h_ch + attn.o_proj(o.transpose(1, 2).reshape(1, e - s, -1))
                    hidden[:, s:e] = h_ch + layer.mlp(layer.post_attention_layernorm(h_ch))

                hk = torch.empty((1, self.n_kv, hot_cap, self.head_dim), dtype=self.dtype, device=self.device)
                hv = torch.empty((1, self.n_kv, hot_cap, self.head_dim), dtype=self.dtype, device=self.device)
                hk[:, :, :s_end] = kc[:, :, :s_end]
                hv[:, :, :s_end] = vc[:, :, :s_end]
                hk[:, :, s_end:hot_init_len] = kc[:, :, r_start:T]
                hv[:, :, s_end:hot_init_len] = vc[:, :, r_start:T]
                self.hot_k[li] = hk
                self.hot_v[li] = hv

                if n_pages_h > 0:
                    # K12: Synchronize before starting offload timer so prior layer GPU compute is NOT misattributed!
                    if is_cuda:
                        torch.cuda.synchronize()
                    t_off = time.perf_counter()
                    k_cold = kc[0, :, s_end:r_start, :]
                    v_cold = vc[0, :, s_end:r_start, :]
                    mins_h, maxs_h = [], []

                    for kv_h in range(self.n_kv):
                        if self.bucketed:
                            t_cl = time.perf_counter()
                            kh_f = k_cold[kv_h].float()
                            mu_g = kh_f.mean(dim=0, keepdim=True)
                            kc_centered = kh_f - mu_g
                            kc_n = F.normalize(kc_centered, dim=-1)
                            if n_cold > 2048:
                                step = max(1, n_cold // 2048)
                                seed_src = kc_centered[::step][:2048]
                            else:
                                seed_src = kc_centered
                            cents = seed_spherical_centroids(
                                seed_src,
                                num_buckets=min(self.num_buckets, seed_src.shape[0]),
                                iters=6,
                                seed=2026 + li * 16 + kv_h,
                            )
                            asg = (kc_n @ cents.T).argmax(dim=-1)
                            order = torch.argsort(asg)
                            k_blk = k_cold[kv_h, order].view(n_pages_h, TOKS_PER_PAGE, self.head_dim)
                            v_blk = v_cold[kv_h, order].view(n_pages_h, TOKS_PER_PAGE, self.head_dim)
                            if is_cuda:
                                torch.cuda.synchronize()
                            cluster_s += time.perf_counter() - t_cl
                        else:
                            k_blk = k_cold[kv_h].view(n_pages_h, TOKS_PER_PAGE, self.head_dim)
                            v_blk = v_cold[kv_h].view(n_pages_h, TOKS_PER_PAGE, self.head_dim)

                        mins_h.append(k_blk.amin(dim=1))
                        maxs_h.append(k_blk.amax(dim=1))

                        self.layer_head_page_start[li][kv_h] = global_page
                        global_page += n_pages_h

                        k_cpu = k_blk.cpu()
                        v_cpu = v_blk.cpu()
                        for pi in range(n_pages_h):
                            flush_buf[flush_n, 0].copy_(k_cpu[pi])
                            flush_buf[flush_n, 1].copy_(v_cpu[pi])
                            flush_n += 1
                            if flush_n == flush_cap:
                                flush_disk()

                    self.kmin[li] = torch.stack(mins_h, dim=0).contiguous()
                    self.kmax[li] = torch.stack(maxs_h, dim=0).contiguous()
                    if is_cuda:
                        torch.cuda.synchronize()
                    offload_s += time.perf_counter() - t_off
                else:
                    self.kmin[li] = None
                    self.kmax[li] = None

            # K12: Include final disk flush inside offload_s!
            t_final = time.perf_counter()
            flush_disk()
            offload_s += time.perf_counter() - t_final

            logits = self.lm_head(self.norm(hidden[:, -1]))
            del kc, vc, hidden
        finally:
            writer.close()

        if is_cuda:
            torch.cuda.empty_cache()
        self.total_cold_pages = global_page
        self.total_cold_bytes = global_page * PAGE_BYTES
        if global_page > 0:
            self.reader, self.reader_backend, self.reader_direct_io = open_page_reader(
                self.nvme_path,
                PAGE_BYTES,
                64,
                require_native=self.require_native,
                force_fallback=self.force_fallback,
                require_direct=self.require_direct,
            )

        self.configure_gpu_lru(self.gpu_lru_mib, max_batch_pages=max(256, self.n_kv * max(64, n_pages_h)))
        if is_cuda:
            torch.cuda.synchronize()
        total_s = time.perf_counter() - t_start

        hot_kv_mib = sum(k.numel() * 2 + v.numel() * 2 for k, v in zip(self.hot_k, self.hot_v)) / 2**20
        idx_mib = sum(a.numel() * 2 + b.numel() * 2 for a, b in zip(self.kmin, self.kmax) if a is not None) / 2**20
        pool_mib = (self.gpu_pool.numel() * 2 / 2**20) if self.gpu_pool is not None else 0.0
        meta = dict(
            prompt_len=T,
            pages_per_head=n_pages_h,
            total_cold_pages=global_page,
            ssd_mb_written=round(self.total_cold_bytes / 1e6, 2),
            prefill_total_s=round(total_s, 4),
            offload_write_s=round(offload_s, 4),
            cluster_s=round(cluster_s, 4),
            hot_init_tokens=hot_init_len,
            hot_cap_tokens=hot_cap,
            hot_kv_mib=round(hot_kv_mib, 2),
            index_kminmax_mib=round(idx_mib, 2),
            gpu_pool_mib=round(pool_mib, 2),
            gpu_total_kv_mib=round(hot_kv_mib + pool_mib, 2),
            reader_backend=self.reader_backend,
            reader_direct_io=self.reader_direct_io,
            writer_direct_io=self.writer_direct_io,
        )
        return logits, meta

    def reset_for_gen(self):
        self._sync_all_banks()
        self.hot_len = self._hot_init_len
        self.length = self._prefill_len
        if self.lru is not None:
            self.lru.reset()
        self._reset_stats()

    def _acquire_staging_bank(self) -> int:
        """Select next pinned staging bank and wait for its prior H2D CUDA event before CPU reuse (K01)."""
        b = self._bank_idx & 1
        self._bank_idx += 1
        if self.bank_events and self.bank_in_use[b]:
            self.bank_events[b].synchronize()
            self.bank_in_use[b] = False
        return b

    def _record_staging_bank(self, b: int) -> None:
        if self.bank_events:
            self.bank_events[b].record(torch.cuda.current_stream())
            self.bank_in_use[b] = True

    def _fetch_cold_to_gpu(self, flat_pids: list[int]) -> torch.Tensor:
        """
        Fetches `flat_pids` returning GPU tensor [len(flat_pids), 2, 128, D].
        Enforces per-bank CUDA Event fencing (K01) and transactional LRU commit/rollback (K03).
        """
        n = len(flat_pids)
        if n > self.staging_cap:
            raise ValueError(f"Requested {n} pages exceeds staging_cap={self.staging_cap}")
        self.stats["pages_requested"] += n

        if self.lru is not None and self.gpu_pool is not None:
            t0 = time.perf_counter()
            slots, reads, upload_slots, hits = self.lru.acquire(flat_pids, False)
            self.stats["lru_s"] += time.perf_counter() - t0
            self.stats["lru_hits"] += hits
            n_miss = len(reads)
            if n_miss > 0:
                self.stats["pages_attempted"] += n_miss
                b = self._acquire_staging_bank()
                try:
                    t_io = time.perf_counter()
                    reads_sorted = sorted(reads, key=lambda x: x[0]) if n_miss > 1 else reads
                    self.reader.read_pages(self.staging_u8[b].data_ptr(), self.staging_cap, reads_sorted)
                    self.stats["io_wait_s"] += time.perf_counter() - t_io

                    t_up = time.perf_counter()
                    data_gpu = self.staging_t[b][:n_miss].to(self.device, non_blocking=True)
                    self._record_staging_bank(b)
                    up_idx = torch.tensor(upload_slots, dtype=torch.long, device=self.device)
                    self.gpu_pool.index_copy_(0, up_idx, data_gpu)
                    self.stats["upload_s"] += time.perf_counter() - t_up

                    # K03: Commit LRU mappings ONLY after both read AND GPU upload succeed!
                    self.lru.commit_pending()
                    self.stats["pages_read"] += n_miss
                    self.stats["nvme_bytes"] += n_miss * PAGE_BYTES
                except BaseException:
                    self.lru.rollback_pending()
                    raise

            slot_idx = torch.tensor(slots, dtype=torch.long, device=self.device)
            return self.gpu_pool.index_select(0, slot_idx)

        # Pure 0-MiB Cold NVMe mode (every selected superblock read fresh from NVMe!)
        self.stats["pages_attempted"] += n
        b = self._acquire_staging_bank()
        t_io = time.perf_counter()
        entries = [(pid, i) for i, pid in enumerate(flat_pids)]
        self.reader.read_pages(self.staging_u8[b].data_ptr(), self.staging_cap, entries)
        self.stats["io_wait_s"] += time.perf_counter() - t_io

        t_up = time.perf_counter()
        out = self.staging_t[b][:n].to(self.device, non_blocking=True)
        self._record_staging_bank(b)
        self.stats["upload_s"] += time.perf_counter() - t_up
        self.stats["pages_read"] += n
        self.stats["nvme_bytes"] += n * PAGE_BYTES
        return out

    @torch.inference_mode()
    def decode_step(self, token_id: torch.Tensor, k_pages: int) -> torch.Tensor:
        """One direct-loop autoregressive decode step with strict capacity guard (K06) and (kmin, kmax) ranking."""
        if self.hot_len >= self.hot_cap:
            raise RuntimeError(
                f"Hot KV capacity exhausted ({self.hot_len}/{self.hot_cap}); "
                "increase max_gen or call reset_for_gen() before decoding further."
            )
        pos = self.length
        n = pos + 1
        h_pos = self.hot_len
        h_next = h_pos + 1

        h = self.embed(token_id.view(1, 1))
        cos, sin = self._cos_sin(h, pos, n)

        P = self.pages_per_head
        use_cold = P > 0 and k_pages > 0
        kp = min(k_pages, P) if use_cold else 0

        for li, layer in enumerate(self.layers):
            attn = layer.self_attn
            q, k_new, v_new = self._qkv(attn, layer.input_layernorm(h), cos, sin)
            hk, hv = self.hot_k[li], self.hot_v[li]
            hk[:, :, h_pos:h_next] = k_new
            hv[:, :, h_pos:h_next] = v_new

            if not use_cold:
                o = F.scaled_dot_product_attention(q, hk[:, :, :h_next], hv[:, :, :h_next], enable_gqa=True)
            else:
                t_sc = time.perf_counter()
                if kp >= P:
                    sel_cpu = [list(range(P)) for _ in range(self.n_kv)]
                else:
                    qg = q[0].view(self.n_kv, self.n_rep, self.head_dim)
                    s_hi = torch.bmm(qg.clamp(min=0), self.kmax[li].transpose(-1, -2))
                    s_lo = torch.bmm(qg.clamp(max=0), self.kmin[li].transpose(-1, -2))
                    blk_score = (s_hi + s_lo).amax(dim=1)
                    sel_local = blk_score.topk(kp, dim=-1, sorted=False).indices
                    sel_local, _ = sel_local.sort(dim=-1)
                    sel_cpu = sel_local.tolist()
                self.stats["score_s"] += time.perf_counter() - t_sc

                starts = self.layer_head_page_start[li]
                flat_pids = [starts[hi] + lp for hi in range(self.n_kv) for lp in sel_cpu[hi]]
                cold_gpu = self._fetch_cold_to_gpu(flat_pids)
                g = cold_gpu.view(self.n_kv, kp, 2, TOKS_PER_PAGE, self.head_dim)
                k_mid = g[:, :, 0].reshape(1, self.n_kv, kp * TOKS_PER_PAGE, self.head_dim)
                v_mid = g[:, :, 1].reshape(1, self.n_kv, kp * TOKS_PER_PAGE, self.head_dim)
                K = torch.cat((hk[:, :, :h_next], k_mid), dim=2)
                V = torch.cat((hv[:, :, :h_next], v_mid), dim=2)
                o = F.scaled_dot_product_attention(q, K, V, enable_gqa=True)

            h = h + attn.o_proj(o.transpose(1, 2).reshape(1, 1, -1))
            h = h + layer.mlp(layer.post_attention_layernorm(h))

        self.hot_len = h_next
        self.length = n
        return self.lm_head(self.norm(h[:, -1]))
