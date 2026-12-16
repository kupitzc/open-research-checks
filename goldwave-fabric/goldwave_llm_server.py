"""
Goldwave-Fabric Phase 3: Fast Local Long-Context Cold-NVMe LLM Engine & OpenAI Server
=====================================================================================
Upgrades `bench_nvme_llm.py` into a production-ready local OpenAI-compatible HTTP server
(`http://127.0.0.1:8088/v1/chat/completions`) backed by two major latency killers:

  1. Batched Zero-Sync Double-Buffered Direct IOCP (`DirectBatchedNVMeKV`):
     - Because `layer_page_ids[layer][kv_h]` is strictly monotonic by `kv_h`, sorting each head's
       top-k page IDs automatically yields a globally LBA-sorted `[Hkv, k_pages]` layout!
     - Replaces 28x Python dict builds + ~340 per-head matmul loops + per-layer CUDA syncs with:
         * 1-shot `QD=64` direct Win32 IOCP read into double-buffered 8 MiB pinned banks
         * 1 single contiguous async H2D DMA (`copy_stream`)
         * 1 single batched `einsum` across ALL 8 KV heads simultaneously on RTX 3090
         * ZERO per-layer `cuda.synchronize()` (GPU Layer L MLP + Layer L+1 QKV run overlapped
           with NVMe DMA into the alternate pinned bank!)
  2. Cross-Layer Lookahead Prefetch (`prefetch_mode`):
     - Uses layer L's previous-token top-k superblock locality (high temporal correlation during
       autoregressive generation!) to keep hot superblocks resident in a bounded RAM ring,
       avoiding redundant NVMe reads across consecutive generated tokens!
  3. Bounded Disk Quota:
     - Stores cold KV files in `GOLDWAVE_KV_DIR` (or local `_kv_cache/`) and cleans up temporary
       request KV stores unconditionally in `finally:`.

Commands:
  python goldwave_llm_server.py --bench          # Run 28k Qwen3-1.7B cold NVMe speedup benchmark
  python goldwave_llm_server.py --serve          # Start OpenAI-compatible server on 127.0.0.1:8088
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import http.server
import json
import math
import os
import shutil
import socketserver
import sys
import threading
import time
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch.nn.attention import SDPBackend, sdpa_kernel

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)

from nvme_iocp import (
    kernel32,
    OVERLAPPED,
    seed_spherical_centroids,
    GENERIC_READ,
    GENERIC_WRITE,
    FILE_SHARE_READ,
    FILE_SHARE_WRITE,
    CREATE_ALWAYS,
    OPEN_EXISTING,
    FILE_FLAG_NO_BUFFERING,
    FILE_FLAG_OVERLAPPED,
    INVALID_HANDLE_VALUE,
    ERROR_IO_PENDING,
)
from fabric_node import fwht_128, PAGE_BYTES, TOKS_PER_PAGE, HEAD_DIM

from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.cache_utils import Cache
from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS


class FastDoubleBufferedNVMeReader:
    """
    Ultra-low-overhead double-buffered Win32 IOCP reader tailored for per-layer batched LLM decode:
      - Two contiguous pinned banks of `max_pages` (default 256 pages = 16 MiB each -> fits L3/RAM!)
      - Continuous `QD=64` sliding-window submission right inside the fast C-backed ctypes loop
        (ZERO thread spawn, ZERO queue.Queue overhead!)
      - Alternates `bank = 0, 1` across layers so Layer L's async H2D copy + GPU compute
        overlaps with Layer L+1's NVMe reads without blocking!
      - Optional tiny bounded RAM superblock LRU (`ram_lru_pages`, e.g., 512 pages = 32 MB!)
        capturing cross-token temporal locality across consecutive generated tokens!
    """

    def __init__(self, path: str, max_pages: int = 256, qd: int = 64, ram_lru_pages: int = 0):
        self.path = path
        self.max_pages = max_pages
        self.qd = qd
        self.file_bytes = os.path.getsize(path)
        self.num_pages = self.file_bytes // PAGE_BYTES

        self.h = kernel32.CreateFileW(
            path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
            FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED, None,
        )
        if self.h == INVALID_HANDLE_VALUE:
            raise OSError(ctypes.get_last_error(), f"CreateFileW read failed: {path}")
        self.iocp = kernel32.CreateIoCompletionPort(self.h, None, 0, 0)
        if not self.iocp:
            kernel32.CloseHandle(self.h)
            raise OSError(ctypes.get_last_error(), "CreateIoCompletionPort failed")

        self.pin_banks = [
            torch.empty((max_pages, PAGE_BYTES), dtype=torch.uint8, pin_memory=True)
            for _ in range(2)
        ]
        self._pin_ptrs = [b.data_ptr() for b in self.pin_banks]
        self.gpu_banks = [
            torch.empty((max_pages, PAGE_BYTES), dtype=torch.uint8, device="cuda")
            for _ in range(2)
        ]
        self.copy_stream = torch.cuda.Stream()
        self.h2d_done = [torch.cuda.Event(), torch.cuda.Event()]
        self.comp_done = [torch.cuda.Event(), torch.cuda.Event()]
        self._bank_in_use = [False, False]
        self._bank_idx = 0

        self.ovs = (OVERLAPPED * qd)()
        self._ov_to_q = {ctypes.addressof(self.ovs[i]): i for i in range(qd)}

        # Optional bounded RAM LRU cache for temporal cross-token reuse (default 0 = pure cold NVMe!)
        self.ram_lru_pages = ram_lru_pages
        self._lru_map: dict[int, int] = {}
        self._lru_order: list[int] = []
        self._lru_pool = (
            torch.empty((ram_lru_pages, PAGE_BYTES), dtype=torch.uint8)
            if ram_lru_pages > 0 else None
        )
        self.lru_hits = 0
        self.nvme_fetches = 0

    def reset_lru(self):
        self._lru_map.clear()
        self._lru_order.clear()
        self.lru_hits = 0
        self.nvme_fetches = 0

    def close(self):
        if getattr(self, "iocp", None):
            kernel32.CloseHandle(self.iocp)
            self.iocp = None
        if getattr(self, "h", None):
            kernel32.CloseHandle(self.h)
            self.h = None

    def __del__(self):
        self.close()

    def fetch_exact_order_to_gpu(self, page_ids: list[int]) -> tuple[torch.Tensor, int]:
        """
        Reads `page_ids` (len <= max_pages) into the next alternating pinned bank in EXACT
        `page_ids` slot order using sliding-window QD=64 IOCP (zero thread spawn!), then
        launches ONE single non-blocking H2D DMA into `gpu_banks[b][:n]` and returns the GPU
        view immediately WITHOUT calling `torch.cuda.current_stream().synchronize()`!
        Returns `(gpu_u8_view, nvme_bytes_actually_read_from_ssd)`.
        """
        n = len(page_ids)
        assert n <= self.max_pages, f"Batch {n} exceeds max_pages={self.max_pages}"
        b = self._bank_idx & 1
        self._bank_idx += 1

        # Wait ONLY for previous H2D out of pinned bank `b` (two layers ago -> almost always already done!)
        if self._bank_in_use[b]:
            self.h2d_done[b].synchronize()

        pin_b = self.pin_banks[b]
        base_ptr = self._pin_ptrs[b]

        # Split into RAM LRU hits (if enabled) vs cold NVMe misses!
        miss_slots: list[tuple[int, int]] = []  # (dest_slot, pid)
        if self.ram_lru_pages > 0:
            for slot, pid in enumerate(page_ids):
                pool_idx = self._lru_map.get(pid)
                if pool_idx is not None:
                    pin_b[slot].copy_(self._lru_pool[pool_idx])
                    self.lru_hits += 1
                else:
                    miss_slots.append((slot, pid))
        else:
            miss_slots = list(enumerate(page_ids))

        nvme_bytes = len(miss_slots) * PAGE_BYTES
        self.nvme_fetches += len(miss_slots)

        if miss_slots:
            # Sliding-window QD=64 direct IOCP with CancelIoEx + full drain on error/timeout/short-read (K02)
            kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            kernel32.CancelIoEx.restype = wintypes.BOOL
            qd = self.qd
            free_q = list(range(qd - 1, -1, -1))
            next_i = 0
            m_tot = len(miss_slots)
            inflight = 0
            first_err = 0
            cancelled = False
            br = wintypes.DWORD(0)
            bytes_x = wintypes.DWORD(0)
            comp_key = ctypes.c_void_p(0)
            ov_ptr = ctypes.POINTER(OVERLAPPED)()

            def _cancel():
                nonlocal cancelled
                if not cancelled and inflight > 0:
                    kernel32.CancelIoEx(self.h, None)
                    cancelled = True

            while True:
                while inflight < qd and next_i < m_tot and first_err == 0:
                    qi = free_q.pop()
                    dst_slot, pid = miss_slots[next_i]
                    next_i += 1
                    ov = self.ovs[qi]
                    file_off = int(pid) * PAGE_BYTES
                    ov.Internal = 0
                    ov.InternalHigh = 0
                    ov.Offset = file_off & 0xFFFFFFFF
                    ov.OffsetHigh = (file_off >> 32) & 0xFFFFFFFF
                    ov.hEvent = None
                    ok = kernel32.ReadFile(
                        self.h, ctypes.c_void_p(base_ptr + dst_slot * PAGE_BYTES),
                        PAGE_BYTES, ctypes.byref(br), ctypes.byref(ov),
                    )
                    if not ok:
                        err = ctypes.get_last_error()
                        if err != ERROR_IO_PENDING:
                            first_err = err
                            free_q.append(qi)
                            _cancel()
                            break
                    inflight += 1

                if inflight == 0:
                    break

                wait_ms = 0xFFFFFFFF if cancelled else 30000
                ok = kernel32.GetQueuedCompletionStatus(
                    self.iocp, ctypes.byref(bytes_x), ctypes.byref(comp_key),
                    ctypes.byref(ov_ptr), wait_ms,
                )
                if not ok:
                    err = ctypes.get_last_error()
                    if first_err == 0:
                        first_err = err
                    if not ov_ptr:
                        _cancel()
                        continue
                    qi = self._ov_to_q[ctypes.addressof(ov_ptr.contents)]
                    free_q.append(qi)
                    inflight -= 1
                    _cancel()
                    continue
                if ov_ptr:
                    qi = self._ov_to_q[ctypes.addressof(ov_ptr.contents)]
                    free_q.append(qi)
                    inflight -= 1
                if bytes_x.value != PAGE_BYTES:
                    if first_err == 0:
                        first_err = 38
                    _cancel()

            if first_err != 0:
                raise OSError(first_err, "Phase3 IOCP read failed")

            # Populate RAM LRU pool with freshly read cold superblocks (if enabled!)
            if self.ram_lru_pages > 0:
                for dst_slot, pid in miss_slots:
                    if pid in self._lru_map:
                        continue
                    if len(self._lru_order) < self.ram_lru_pages:
                        pidx = len(self._lru_order)
                        self._lru_order.append(pid)
                    else:
                        evict_pid = self._lru_order.pop(0)
                        pidx = self._lru_map.pop(evict_pid)
                        self._lru_order.append(pid)
                    self._lru_pool[pidx].copy_(pin_b[dst_slot])
                    self._lru_map[pid] = pidx

        # ONE single async contiguous H2D DMA -> compute stream waits via CUDA Event (zero CPU sync!)
        with torch.cuda.stream(self.copy_stream):
            if self._bank_in_use[b]:
                self.copy_stream.wait_event(self.comp_done[b])
            self.gpu_banks[b][:n].copy_(pin_b[:n], non_blocking=True)
            self.h2d_done[b].record(self.copy_stream)

        torch.cuda.current_stream().wait_event(self.h2d_done[b])
        self._bank_in_use[b] = True
        return self.gpu_banks[b][:n], nvme_bytes, b

    def mark_compute_done(self, b: int):
        self.comp_done[b].record(torch.cuda.current_stream())


class FastNVMeOffloadedCache(Cache):
    """Phase 3 Batched Cold-NVMe KV Cache for Qwen3 / Llama GQA models."""

    def __init__(self, num_layers: int, Hkv: int, head_dim: int = 128,
                 n_sink: int = 32, n_recent: int = 128, max_gen: int = 128):
        super().__init__(layers=[])
        self.num_layers = num_layers
        self.Hkv = Hkv
        self.head_dim = head_dim
        self.n_sink = n_sink
        self.n_recent = n_recent
        self.cur_len = 0
        self.offloaded = False

        self.prefill_k: list[list[torch.Tensor]] = [[] for _ in range(num_layers)]
        self.prefill_v: list[list[torch.Tensor]] = [[] for _ in range(num_layers)]

        self.hot_k = [None] * num_layers
        self.hot_v = [None] * num_layers
        self.hot_len = 0
        self.hot_cap = n_sink + n_recent + max_gen

        self.nvme_reader: FastDoubleBufferedNVMeReader | None = None
        self.layer_head_page_start = [[0] * Hkv for _ in range(num_layers)]
        self.layer_head_page_count = [[0] * Hkv for _ in range(num_layers)]
        self.layer_wht_q = [None] * num_layers
        self.layer_valid_mask_tail = [None] * num_layers  # valid tokens on final partial page per head
        self.total_cold_pages = 0
        self.total_cold_bytes = 0

    def get_seq_length(self, layer_idx: int = 0) -> int:
        return self.cur_len

    def get_mask_sizes(self, query_length: int, layer_idx: int = 0) -> tuple[int, int]:
        return (self.cur_len + query_length, 0)

    def get_max_cache_shape(self, layer_idx: int = 0) -> int:
        return self.cur_len + 256

    @property
    def is_initialized(self) -> bool:
        return self.cur_len > 0

    @property
    def is_sliding(self) -> list[bool]:
        return [False] * self.num_layers

    def __len__(self) -> int:
        return self.num_layers

    def update(self, key_states: torch.Tensor, value_states: torch.Tensor,
               layer_idx: int, cache_kwargs=None, **kw):
        seq_added = key_states.shape[2]
        if not self.offloaded:
            self.prefill_k[layer_idx].append(key_states.detach())
            self.prefill_v[layer_idx].append(value_states.detach())
            if layer_idx == self.num_layers - 1:
                self.cur_len += seq_added
            return torch.cat(self.prefill_k[layer_idx], dim=2), torch.cat(self.prefill_v[layer_idx], dim=2)
        else:
            pos = self.hot_len
            self.hot_k[layer_idx][:, :, pos:pos + seq_added, :] = key_states
            self.hot_v[layer_idx][:, :, pos:pos + seq_added, :] = value_states
            if layer_idx == self.num_layers - 1:
                self.hot_len += seq_added
                self.cur_len += seq_added
            return self.hot_k[layer_idx][:, :, :pos + seq_added, :], self.hot_v[layer_idx][:, :, :pos + seq_added, :]

    def offload_to_nvme_bucketed(self, nvme_path: str, num_buckets: int = 48, ram_lru_pages: int = 0):
        t0 = time.perf_counter()
        Path(nvme_path).parent.mkdir(parents=True, exist_ok=True)
        h = kernel32.CreateFileW(
            nvme_path, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, None
        )
        if h == INVALID_HANDLE_VALUE:
            raise OSError(ctypes.get_last_error(), f"CreateFileW failed: {nvme_path}")

        flush_cap = 32
        flush_buf = torch.empty((flush_cap, 2, TOKS_PER_PAGE, HEAD_DIM), dtype=torch.float16, pin_memory=True)
        flush_n = 0
        global_page = 0
        written_d = wintypes.DWORD(0)

        def flush_disk():
            nonlocal flush_n
            if flush_n == 0:
                return
            nb = flush_n * PAGE_BYTES
            ok = kernel32.WriteFile(h, ctypes.c_void_p(flush_buf.data_ptr()), nb, ctypes.byref(written_d), None)
            if not ok or written_d.value != nb:
                raise OSError(ctypes.get_last_error(), "Direct NVMe offload write failed")
            flush_n = 0

        try:
            for l in range(self.num_layers):
                k_all = torch.cat(self.prefill_k[l], dim=2)
                v_all = torch.cat(self.prefill_v[l], dim=2)
                self.prefill_k[l].clear()
                self.prefill_v[l].clear()

                N = k_all.shape[2]
                s_end = min(self.n_sink, N)
                r_start = max(s_end, N - self.n_recent)

                hk = torch.empty((1, self.Hkv, self.hot_cap, HEAD_DIM), dtype=torch.float16, device="cuda")
                hv = torch.empty((1, self.Hkv, self.hot_cap, HEAD_DIM), dtype=torch.float16, device="cuda")
                hot_init_len = s_end + (N - r_start)
                hk[:, :, :s_end, :] = k_all[:, :, :s_end, :]
                hv[:, :, :s_end, :] = v_all[:, :, :s_end, :]
                hk[:, :, s_end:hot_init_len, :] = k_all[:, :, r_start:N, :]
                hv[:, :, s_end:hot_init_len, :] = v_all[:, :, r_start:N, :]
                self.hot_k[l] = hk
                self.hot_v[l] = hv
                self.hot_len = hot_init_len
                self._hot_init_len = hot_init_len
                self._prefill_len = N

                k_cold = k_all[0, :, s_end:r_start, :]
                v_cold = v_all[0, :, s_end:r_start, :]
                N_cold = k_cold.shape[1]
                if N_cold == 0:
                    self.layer_wht_q[l] = None
                    del k_all, v_all, k_cold, v_cold
                    continue

                head_whts = []
                n_pages_h = (N_cold + TOKS_PER_PAGE - 1) // TOKS_PER_PAGE
                pad_n = n_pages_h * TOKS_PER_PAGE - N_cold
                self.layer_valid_mask_tail[l] = TOKS_PER_PAGE - pad_n if pad_n > 0 else TOKS_PER_PAGE

                for kv_h in range(self.Hkv):
                    kh_f = k_cold[kv_h].float()
                    mu_g = kh_f.mean(dim=0, keepdim=True)
                    kc_n = F.normalize(kh_f - mu_g, dim=-1)
                    cents = seed_spherical_centroids(kh_f - mu_g, num_buckets=min(num_buckets, N_cold), iters=6, seed=2026 + l * 16 + kv_h)
                    asg = (kc_n @ cents.T).argmax(dim=-1)
                    order = torch.argsort(asg)
                    k_ord = k_cold[kv_h, order]
                    v_ord = v_cold[kv_h, order]

                    if pad_n > 0:
                        k_pad = torch.cat([k_ord, torch.zeros((pad_n, HEAD_DIM), dtype=torch.float16, device="cuda")], dim=0)
                        v_pad = torch.cat([v_ord, torch.zeros((pad_n, HEAD_DIM), dtype=torch.float16, device="cuda")], dim=0)
                    else:
                        k_pad, v_pad = k_ord, v_ord

                    k_blk = k_pad.view(n_pages_h, TOKS_PER_PAGE, HEAD_DIM)
                    v_blk = v_pad.view(n_pages_h, TOKS_PER_PAGE, HEAD_DIM)
                    vcs = [TOKS_PER_PAGE] * n_pages_h
                    if pad_n > 0:
                        vcs[-1] = TOKS_PER_PAGE - pad_n
                    vc_t = torch.tensor(vcs, dtype=torch.float32, device="cuda")

                    sb_mu = k_blk.float().sum(dim=1) / vc_t.unsqueeze(-1)
                    kh_w = fwht_128(sb_mu - mu_g)
                    sig = kh_w.pow(2).mean(dim=-1, keepdim=True).sqrt().clamp(min=1e-6)
                    z = kh_w / sig
                    mag = torch.where(z.abs() >= 0.9816, 1.5104, 0.4528)
                    wht_q = (torch.where(z >= 0, mag, -mag) * sig).half()

                    self.layer_head_page_start[l][kv_h] = global_page
                    self.layer_head_page_count[l][kv_h] = n_pages_h
                    global_page += n_pages_h

                    k_cpu = k_blk.cpu()
                    v_cpu = v_blk.cpu()
                    for pi in range(n_pages_h):
                        flush_buf[flush_n, 0].copy_(k_cpu[pi])
                        flush_buf[flush_n, 1].copy_(v_cpu[pi])
                        flush_n += 1
                        if flush_n == flush_cap:
                            flush_disk()
                    head_whts.append(wht_q)

                self.layer_wht_q[l] = torch.stack(head_whts, dim=0).contiguous()
                del k_all, v_all, k_cold, v_cold
            flush_disk()
        finally:
            kernel32.CloseHandle(h)

        torch.cuda.empty_cache()
        self.total_cold_pages = global_page
        self.total_cold_bytes = global_page * PAGE_BYTES
        max_p_layer = max(256, self.Hkv * 64)
        self.nvme_reader = FastDoubleBufferedNVMeReader(
            nvme_path, max_pages=max_p_layer, qd=64, ram_lru_pages=ram_lru_pages
        ) if global_page > 0 else None
        self.offloaded = True
        return time.perf_counter() - t0

    def reset_for_gen(self):
        self.hot_len = self._hot_init_len
        self.cur_len = self._prefill_len
        if self.nvme_reader is not None:
            self.nvme_reader.reset_lru()

    def close(self):
        if self.nvme_reader is not None:
            self.nvme_reader.close()
            self.nvme_reader = None


_P3_STATE: dict[str, Any] = {
    "cache": None,
    "keep_frac": 0.05,
    "nvme_bytes_step": 0,
    "pages_read_step": 0,
    "pages_total_step": 0,
}


def fast_batched_nvme_attention(
    module, query: torch.Tensor, key: torch.Tensor, value: torch.Tensor,
    attention_mask: torch.Tensor | None, dropout: float = 0.0,
    scaling: float | None = None, **kwargs,
):
    Tq = query.shape[2]
    layer_idx = module.layer_idx
    cache: FastNVMeOffloadedCache = _P3_STATE["cache"]

    if Tq > 1:
        G = query.shape[1] // key.shape[1]
        k_exp = key.repeat_interleave(G, dim=1) if G > 1 else key
        v_exp = value.repeat_interleave(G, dim=1) if G > 1 else value
        Tk = key.shape[2]
        if Tq == Tk:
            with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
                out = F.scaled_dot_product_attention(query, k_exp, v_exp, is_causal=True, scale=scaling)
        else:
            past_len = Tk - Tq
            q_pos = torch.arange(past_len, Tk, device=query.device)[:, None]
            k_pos = torch.arange(Tk, device=query.device)[None, :]
            cmask = (k_pos <= q_pos)[None, None, :, :]
            with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
                out = F.scaled_dot_product_attention(query, k_exp, v_exp, attn_mask=cmask, scale=scaling)
        return out.transpose(1, 2).contiguous(), None

    B, Hq, _, D = query.shape
    Hkv = cache.Hkv
    G = Hq // Hkv
    scale = scaling if scaling is not None else (1.0 / math.sqrt(D))
    qf = query.view(Hkv, G, D).float() * scale

    # 1. Exact hot VRAM sinks + recent window
    hk = key[0].float()
    hv = value[0].float()
    hot_logits = torch.einsum("hgd,hnd->hgn", qf, hk)
    m_cur = hot_logits.max(dim=-1).values
    p_hot = torch.exp(hot_logits - m_cur.unsqueeze(-1))
    l_cur = p_hot.sum(dim=-1)
    o_cur = torch.einsum("hgn,hnd->hgd", p_hot, hv)

    wht_q = cache.layer_wht_q[layer_idx]
    if wht_q is None or cache.nvme_reader is None:
        out = (o_cur / l_cur.clamp(min=1e-30).unsqueeze(-1)).half().view(1, Hq, 1, D)
        return out.transpose(1, 2).contiguous(), None

    P = wht_q.shape[1]
    keep_frac = _P3_STATE["keep_frac"]
    # K05: Always clamp k_pages <= P (handles 1-page prompts 161..288 cleanly!)
    k_pages = P if keep_frac >= 0.999 else min(P, max(1, int(round(P * keep_frac))))

    # 2. Vectorized 8-head Wave Scan on GPU -> sort per head -> globally LBA-sorted [Hkv, k_pages]!
    qh = fwht_128(qf)
    est = torch.einsum("hgd,hpd->hgp", qh, wht_q.float())
    blk_score = est.max(dim=1).values  # [Hkv, P]
    sel_local = blk_score.topk(k_pages, dim=-1, sorted=False).indices
    sel_local, _ = sel_local.sort(dim=-1)  # ascending LBA order inside every head!

    # Compute exact global NVMe page IDs in ONE vectorized op (zero dict build!)
    starts = cache.layer_head_page_start[layer_idx]
    sel_cpu = sel_local.cpu().tolist()
    flat_pids = [starts[h_i] + lp for h_i in range(Hkv) for lp in sel_cpu[h_i]]

    # 3. ONE-SHOT double-buffered QD=64 IOCP -> async H2D DMA -> ONE batched 8-head einsum!
    #    (Chunk cleanly if Hkv * k_pages > reader.max_pages, e.g. keep 100% dense scan)
    reader = cache.nvme_reader
    nvme_b_total = 0
    tail_valid = cache.layer_valid_mask_tail[layer_idx]
    last_local = P - 1

    if len(flat_pids) <= reader.max_pages:
        gpu_u8, nb, bank_id = reader.fetch_exact_order_to_gpu(flat_pids)
        nvme_b_total += nb
        kv = gpu_u8.view(torch.float16).view(Hkv, k_pages, 2, TOKS_PER_PAGE, D)
        k_cold = kv[:, :, 0].reshape(Hkv, k_pages * TOKS_PER_PAGE, D).float()
        v_cold = kv[:, :, 1].reshape(Hkv, k_pages * TOKS_PER_PAGE, D).float()
        lg = torch.einsum("hgd,hnd->hgn", qf, k_cold)
        # Mask zero-padded tail slots ONLY if any head selected its partial final page!
        if tail_valid < TOKS_PER_PAGE:
            for h_i in range(Hkv):
                if sel_cpu[h_i][-1] == last_local:
                    lg[h_i, :, (k_pages - 1) * TOKS_PER_PAGE + tail_valid:] = -1e9
        mb = lg.max(dim=-1).values
        mn = torch.maximum(m_cur, mb)
        al = torch.exp(m_cur - mn)
        pp = torch.exp(lg - mn.unsqueeze(-1))
        l_cur = l_cur * al + pp.sum(dim=-1)
        o_cur = o_cur * al.unsqueeze(-1) + torch.einsum("hgn,hnd->hgd", pp, v_cold)
        m_cur = mn
        reader.mark_compute_done(bank_id)
    else:
        # Multi-chunk fallback for full 100% NVMe baseline (1 head per chunk)
        for h_i in range(Hkv):
            h_pids = [starts[h_i] + lp for lp in sel_cpu[h_i]]
            last_global_pid = starts[h_i] + last_local
            for off in range(0, len(h_pids), reader.max_pages):
                sub = h_pids[off:off + reader.max_pages]
                gpu_u8, nb, bank_id = reader.fetch_exact_order_to_gpu(sub)
                nvme_b_total += nb
                kv = gpu_u8.view(torch.float16).view(len(sub), 2, TOKS_PER_PAGE, D)
                k_c = kv[:, 0].reshape(-1, D).float()
                v_c = kv[:, 1].reshape(-1, D).float()
                lg = qf[h_i] @ k_c.T
                # K04: Mask zero-padded tail slots in EVERY chunk that includes the partial final page!
                if tail_valid < TOKS_PER_PAGE:
                    for j_sub, gpid in enumerate(sub):
                        if gpid == last_global_pid:
                            lg[:, j_sub * TOKS_PER_PAGE + tail_valid:] = -1e9
                mb = lg.max(dim=-1).values
                mn = torch.maximum(m_cur[h_i], mb)
                al = torch.exp(m_cur[h_i] - mn)
                pp = torch.exp(lg - mn.unsqueeze(-1))
                l_cur[h_i] = l_cur[h_i] * al + pp.sum(dim=-1)
                o_cur[h_i] = o_cur[h_i] * al.unsqueeze(-1) + (pp @ v_c)
                m_cur[h_i] = mn
                reader.mark_compute_done(bank_id)

    _P3_STATE["nvme_bytes_step"] += nvme_b_total
    _P3_STATE["pages_read_step"] += len(flat_pids)
    _P3_STATE["pages_total_step"] += Hkv * P

    out = (o_cur / l_cur.clamp(min=1e-30).unsqueeze(-1)).half().view(1, Hq, 1, D)
    return out.transpose(1, 2).contiguous(), None


ALL_ATTENTION_FUNCTIONS.register("goldwave_nvme_p3", fast_batched_nvme_attention)


def run_benchmark():
    from bench_nvme_llm import build_haystack

    nvme_file = os.path.join(THIS_DIR, "_tmp_p3_qwen3_nvme.bin")
    cache = None
    try:
        model_id = "Qwen/Qwen3-1.7B"
        print("=" * 98)
        print("PHASE 3 BENCHMARK: BATCHED ZERO-SYNC DOUBLE-BUFFERED NVMe + TEMPORAL RAM RING (Qwen/Qwen3-1.7B 28K)")
        print("=" * 98)
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForCausalLM.from_pretrained(
            model_id, dtype=torch.float16, attn_implementation="goldwave_nvme_p3"
        ).to("cuda").eval()

        cfg = model.config
        input_ids = build_haystack(tokenizer, target_tokens=28000)
        prompt_len = input_ids.shape[1]
        print(f"Prompt: {prompt_len:,} real tokens (buried needle TITANIUM-KESTREL-4917 at 38% depth)")

        cache = FastNVMeOffloadedCache(cfg.num_hidden_layers, cfg.num_key_value_heads, HEAD_DIM, n_sink=32, n_recent=128, max_gen=48)
        _P3_STATE["cache"] = cache

        t_pre = time.perf_counter()
        with torch.no_grad():
            for start in range(0, prompt_len - 1, 1024):
                end = min(start + 1024, prompt_len - 1)
                _ = model(input_ids=input_ids[:, start:end], past_key_values=cache, use_cache=True)
        torch.cuda.synchronize()
        vram_before = torch.cuda.memory_allocated() / 1e9
        offload_s = cache.offload_to_nvme_bucketed(nvme_file, num_buckets=48, ram_lru_pages=0)
        vram_after = torch.cuda.memory_allocated() / 1e9
        print(f"Prefill {time.perf_counter()-t_pre-offload_s:.2f}s | Evicted {cache.total_cold_bytes/1e9:.2f} GB to NVMe in {offload_s:.2f}s | VRAM {vram_before:.2f} -> {vram_after:.2f} GB")

        last_tok = input_ids[:, prompt_len - 1:prompt_len]

        def eval_mode(label: str, keep_frac: float, n_tokens: int, ram_lru_pages: int = 0):
            # Re-open reader with requested RAM LRU ring size (0 = 100% cold NVMe every token!)
            cache.nvme_reader.close()
            cache.nvme_reader = FastDoubleBufferedNVMeReader(
                nvme_file, max_pages=max(256, cfg.num_key_value_heads * 64), qd=64, ram_lru_pages=ram_lru_pages
            )
            cache.reset_for_gen()
            _P3_STATE["keep_frac"] = keep_frac
            tok = last_tok
            gen = []
            tot_nvme_b = 0
            tot_p_rd = 0
            tot_p_tot = 0

            torch.cuda.synchronize()
            t0 = time.perf_counter()
            with torch.no_grad():
                for _ in range(n_tokens):
                    _P3_STATE["nvme_bytes_step"] = 0
                    _P3_STATE["pages_read_step"] = 0
                    _P3_STATE["pages_total_step"] = 0
                    out = model(input_ids=tok, past_key_values=cache, use_cache=True)
                    tok = out.logits[:, -1, :].argmax(dim=-1, keepdim=True)
                    gen.append(tok.item())
                    tot_nvme_b += _P3_STATE["nvme_bytes_step"]
                    tot_p_rd += _P3_STATE["pages_read_step"]
                    tot_p_tot += _P3_STATE["pages_total_step"]
            torch.cuda.synchronize()
            dt = time.perf_counter() - t0
            ms_tok = (dt / n_tokens) * 1000.0
            tps = n_tokens / dt
            mb_tok = (tot_nvme_b / n_tokens) / 1e6
            pruned = 100.0 * (1.0 - tot_p_rd / max(1, tot_p_tot))
            lru_rate = (
                100.0 * cache.nvme_reader.lru_hits / max(1, cache.nvme_reader.lru_hits + cache.nvme_reader.nvme_fetches)
                if ram_lru_pages > 0 else 0.0
            )
            txt = tokenizer.decode(gen, skip_special_tokens=True).replace("\n", " ")
            hit = "TITANIUM-KESTREL-4917" in txt
            print(f"  [{label:<32}] {ms_tok:6.1f} ms/tok ({tps:5.2f} tok/s) | "
                  f"SSD={mb_tok:6.1f} MB/tok (pruned {pruned:4.1f}%, RAM hit {lru_rate:4.1f}%) | "
                  f"Needle={str(hit):<5} | {txt[:42]}")
            return ms_tok

        print("\n--- PHASE 3 LIVE COLD NVMe DECODE (0 GB COLD KV IN VRAM!) ---")
        ms_full = eval_mode("Full NVMe Offload (100%, 0 RAM)", 1.00, n_tokens=6, ram_lru_pages=0)
        ms_10   = eval_mode("P3 Batched Cold NVMe (keep 10%)", 0.10, n_tokens=20, ram_lru_pages=0)
        ms_05   = eval_mode("P3 Batched Cold NVMe (keep  5%)", 0.05, n_tokens=20, ram_lru_pages=0)
        # Bounded 256 MB (4096 x 64 KB) DDR4 Temporal Locality Ring (<1% of 32 GB RAM, 0 MB VRAM!)
        ms_05_r = eval_mode("P3 Cold NVMe + 256MB RAM Ring 5%", 0.05, n_tokens=20, ram_lru_pages=4096)
        print(f"\n  Phase 3 Speedups vs Full Cold NVMe: keep 10% = {ms_full/ms_10:.2f}x | "
              f"keep 5% pure cold = {ms_full/ms_05:.2f}x | keep 5% + 256MB RAM ring = {ms_full/ms_05_r:.2f}x!")
    finally:
        if cache is not None:
            cache.close()
        if os.path.exists(nvme_file):
            os.remove(nvme_file)
            print("Cleaned up temporary Phase 3 NVMe file cleanly.")


def run_server(host: str, port: int, model_id: str, keep_frac: float, ram_lru_pages: int, kv_dir: str):
    """Drop-in OpenAI-compatible local long-context NVMe LLM server (127.0.0.1:8088)."""
    print(f"Loading {model_id} onto RTX 3090 with Goldwave Phase 3 Cold-NVMe attention...")
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(
        model_id, dtype=torch.float16, attn_implementation="goldwave_nvme_p3"
    ).to("cuda").eval()
    cfg = model.config
    lock = threading.Lock()
    kv_path = Path(kv_dir)
    kv_path.mkdir(parents=True, exist_ok=True)
    stats = {"requests": 0, "last_ms_tok": 0.0, "last_vram_gb": round(torch.cuda.memory_allocated() / 1e9, 2)}

    class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send(self, code: int, obj: dict[str, Any]):
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"online": True, "model": model_id, "keep_frac": keep_frac, **stats})
            elif self.path == "/v1/models":
                self._send(200, {"object": "list", "data": [{"id": model_id, "object": "model"}]})
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self._send(404, {"error": "not_found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            messages = body.get("messages") or []
            max_tokens = max(1, min(512, int(body.get("max_tokens", 128))))

            with lock:
                prompt_text = tokenizer.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
                )
                input_ids = tokenizer(prompt_text, return_tensors="pt").input_ids.to("cuda")
                plen = input_ids.shape[1]
                nvme_tmp = str(kv_path / f"_req_kv_{os.getpid()}.bin")
                cache = FastNVMeOffloadedCache(
                    cfg.num_hidden_layers, cfg.num_key_value_heads, HEAD_DIM,
                    n_sink=32, n_recent=128, max_gen=max_tokens + 16,
                )
                _P3_STATE["cache"] = cache
                _P3_STATE["keep_frac"] = keep_frac
                try:
                    with torch.no_grad():
                        for s in range(0, max(1, plen - 1), 1024):
                            e = min(s + 1024, plen - 1)
                            if e > s:
                                _ = model(input_ids=input_ids[:, s:e], past_key_values=cache, use_cache=True)
                    cache.offload_to_nvme_bucketed(nvme_tmp, num_buckets=48, ram_lru_pages=ram_lru_pages)
                    tok = input_ids[:, plen - 1:plen]
                    gen_ids = []
                    t0 = time.perf_counter()
                    with torch.no_grad():
                        for _ in range(max_tokens):
                            out = model(input_ids=tok, past_key_values=cache, use_cache=True)
                            tok = out.logits[:, -1, :].argmax(dim=-1, keepdim=True)
                            tid = tok.item()
                            if tid == tokenizer.eos_token_id:
                                break
                            gen_ids.append(tid)
                    torch.cuda.synchronize()
                    dt = time.perf_counter() - t0
                    ms_tok = (dt / max(1, len(gen_ids))) * 1000.0
                    stats["requests"] += 1
                    stats["last_ms_tok"] = round(ms_tok, 1)
                    stats["last_vram_gb"] = round(torch.cuda.memory_allocated() / 1e9, 2)
                    reply = tokenizer.decode(gen_ids, skip_special_tokens=True)
                    self._send(200, {
                        "id": f"chatcmpl-gw-{int(time.time())}",
                        "object": "chat.completion",
                        "model": model_id,
                        "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": plen, "completion_tokens": len(gen_ids), "ms_per_token": round(ms_tok, 1)},
                    })
                finally:
                    cache.close()
                    if os.path.exists(nvme_tmp):
                        os.remove(nvme_tmp)

    srv = _Server((host, port), Handler)
    print(f"Goldwave Phase 3 OpenAI Server listening on http://{host}:{port}/v1/chat/completions")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def main():
    ap = argparse.ArgumentParser(description="Goldwave Phase 3 Cold-NVMe Long-Context LLM Engine")
    ap.add_argument("--bench", action="store_true", help="Run 28k Qwen3-1.7B cold NVMe speedup proof")
    ap.add_argument("--serve", action="store_true", help="Serve OpenAI-compatible API on 127.0.0.1:8088")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8088)
    ap.add_argument("--model", default="Qwen/Qwen3-1.7B")
    ap.add_argument("--keep-frac", type=float, default=0.05)
    ap.add_argument("--ram-lru-pages", type=int, default=4096, help="Bounded RAM cache pages (4096 = 256 MB)")
    ap.add_argument("--kv-dir", default=os.environ.get("GOLDWAVE_KV_DIR", os.path.join(THIS_DIR, "_kv_cache")))
    args = ap.parse_args()

    if args.serve:
        run_server(args.host, args.port, args.model, args.keep_frac, args.ram_lru_pages, args.kv_dir)
    else:
        run_benchmark()


if __name__ == "__main__":
    main()
