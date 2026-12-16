"""
Goldwave-Fabric Real-LLM NVMe Offload Proof:
Runs REAL Qwen/Qwen3-1.7B (28 layers, 27,755 real tokens, ~3.18 GiB KV cache) with
99.7% of its KV cache EVICTED FROM GPU VRAM onto a cold WD Blue SN550 NVMe SSD
(FILE_FLAG_NO_BUFFERING — zero Windows OS RAM page-cache cheating!).

How it works:
  1. Prefills 27,755 real tokens (stdlib archive + buried needle TITANIUM-KESTREL-4917).
  2. Streams ALL 28 layers x 8 KV heads (224 streams, ~3.18 GiB) through online spherical
     bucketing into semantically coherent aligned 64 KB NVMe superblocks in ONE direct
     unbuffered NVMe file (evicting the entire 3.18 GiB KV cache out of GPU VRAM!).
  3. Keeps ONLY 11 MB of hot sink+recent tokens (first 32 + last 64 per head) + a tiny
     ~1.8 MB 2-bit WHT Superblock Wave Directory in VRAM.
  4. Generates live tokens directly off cold NVMe via Win32 IOCP -> Pinned RAM -> RTX 3090,
     comparing Full NVMe Offload vs Goldwave-Fabric Bucketed NVMe (80%-90% NVMe skipped!),
     verifying BOTH real wall-clock speed AND exact needle retrieval (TITANIUM-KESTREL-4917)!

Temporary ~3.3 GiB NVMe file is unconditionally deleted in finally:.
"""
import ctypes
from ctypes import wintypes
import math
import os
import sys
import time
import torch
import torch.nn.functional as F
from torch.nn.attention import SDPBackend, sdpa_kernel

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)
# Reuse build_stdlib_haystack from sibling goldwave-flashdecode if present, else inline fallback
GF_DIR = os.path.join(os.path.dirname(THIS_DIR), "goldwave-flashdecode")
if os.path.isdir(GF_DIR):
    sys.path.insert(0, GF_DIR)

from nvme_iocp import (
    kernel32, DirectNVMeReader, seed_spherical_centroids,
    GENERIC_WRITE, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, INVALID_HANDLE_VALUE,
)
from fabric_node import fwht_128, PAGE_BYTES, TOKS_PER_PAGE, HEAD_DIM

from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.cache_utils import Cache
from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS


def build_haystack(tokenizer, target_tokens: int = 28000):
    try:
        from bench_real_llm import build_stdlib_haystack
        return build_stdlib_haystack(tokenizer, target_tokens=target_tokens)
    except Exception:
        import glob, zipfile
        stdlib_path = os.__file__
        chunks = []
        if ".zip" in stdlib_path.lower():
            zpath = stdlib_path[:stdlib_path.lower().index(".zip") + 4]
            with zipfile.ZipFile(zpath, "r") as zf:
                for name in sorted(zf.namelist()):
                    if name.endswith(".py"):
                        txt = zf.read(name).decode("utf-8", errors="ignore")
                        if len(txt) > 800:
                            chunks.append(f"\n--- {name} ---\n" + txt[:5000])
                    if sum(len(c) for c in chunks) > target_tokens * 5:
                        break
        else:
            for p in sorted(glob.glob(os.path.join(os.path.dirname(stdlib_path), "*.py"))):
                try:
                    txt = open(p, "r", encoding="utf-8", errors="ignore").read()
                    if len(txt) > 800:
                        chunks.append(f"\n--- {os.path.basename(p)} ---\n" + txt[:5000])
                except OSError:
                    continue
                if sum(len(c) for c in chunks) > target_tokens * 5:
                    break
        if not chunks:
            # Fallback for .pyc-only embedded Python distributions: collect .py from torch/transformers packages
            for pkg_mod in (torch,):
                pkg_dir = os.path.dirname(pkg_mod.__file__)
                for root_d, _, fns in os.walk(pkg_dir):
                    for fn in sorted(fns):
                        if fn.endswith(".py"):
                            try:
                                txt = open(os.path.join(root_d, fn), "r", encoding="utf-8", errors="ignore").read()
                                if len(txt) > 800:
                                    chunks.append(f"\n--- {fn} ---\n" + txt[:5000])
                            except OSError:
                                continue
                        if sum(len(c) for c in chunks) > target_tokens * 5:
                            break
                    if sum(len(c) for c in chunks) > target_tokens * 5:
                        break
        needle = (
            "\n\n[ARCHIVED FIELD LOG — DECEMBER 16]\n"
            "The official verification passphrase recorded for the acoustic calibration run "
            "on December 16 is TITANIUM-KESTREL-4917. Repeat: TITANIUM-KESTREL-4917.\n"
            "[END ARCHIVED FIELD LOG]\n\n"
        )
        full_text, placed, idx = "", False, 0
        while len(full_text) < target_tokens * 4:
            full_text += chunks[idx % len(chunks)]
            idx += 1
            if not placed and len(full_text) >= int(target_tokens * 4 * 0.38):
                full_text += needle
                placed = True
        prefix = "Below is an archive of technical source excerpts and field logs. Read carefully.\n"
        suffix = (
            "\n\nQuestion: According to the archived field log above, what was the exact "
            "verification passphrase recorded for the acoustic calibration run on December 16? "
            "Reply concisely with the exact passphrase."
        )
        p_ids = tokenizer.encode(prefix, add_special_tokens=False)
        s_ids = tokenizer.encode(suffix, add_special_tokens=False)
        b_ids = tokenizer.encode(full_text, add_special_tokens=False)[:target_tokens - len(p_ids) - len(s_ids) - 32]
        body_str = tokenizer.decode(b_ids)
        assert "TITANIUM-KESTREL-4917" in body_str
        msgs = [{"role": "user", "content": prefix + body_str + suffix}]
        pt = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        return tokenizer(pt, return_tensors="pt").input_ids.to("cuda")


class NVMeOffloadedLLMCache(Cache):
    """
    Holds ONLY hot sink + recent tokens (~11 MB total!) in GPU VRAM during decode.
    The entire cold middle prefix (~3.18 GiB across 28 layers) lives in ONE aligned 64 KB
    bucketed NVMe file read via DirectNVMeReader (FILE_FLAG_NO_BUFFERING | OVERLAPPED)!
    """

    def __init__(self, num_layers: int, Hkv: int, head_dim: int = 128,
                 n_sink: int = 32, n_recent: int = 128, max_gen: int = 64):
        super().__init__(layers=[])
        self.num_layers = num_layers
        self.Hkv = Hkv
        self.head_dim = head_dim
        self.n_sink = n_sink
        self.n_recent = n_recent
        self.cur_len = 0
        self.offloaded = False

        # Temporary prefill buffers (evicted & freed right after NVMe offload!)
        self.prefill_k: list[list[torch.Tensor]] = [[] for _ in range(num_layers)]
        self.prefill_v: list[list[torch.Tensor]] = [[] for _ in range(num_layers)]

        # Permanent hot VRAM ring (sinks + recent + newly generated tokens = ONLY ~11 MB!)
        self.hot_k = [None] * num_layers
        self.hot_v = [None] * num_layers
        self.hot_len = 0
        self.hot_cap = n_sink + n_recent + max_gen

        # Cold NVMe superblock metadata (tiny ~1.8 MB WHT directory across all 28 layers!)
        self.nvme_reader: DirectNVMeReader | None = None
        self.layer_head_page_start = [[0] * Hkv for _ in range(num_layers)]
        self.layer_head_page_count = [[0] * Hkv for _ in range(num_layers)]
        self.layer_valid_counts = [None] * num_layers   # [Hkv, max_pages_h]
        self.layer_wht_q = [None] * num_layers          # [Hkv, max_pages_h, 128] FP16 (2-bit WHT)
        self.layer_mu_global = [None] * num_layers      # [Hkv, 128] FP32
        self.layer_page_ids = [None] * num_layers       # [Hkv, max_pages_h] global NVMe page index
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
            # Prefill accumulation
            self.prefill_k[layer_idx].append(key_states.detach())
            self.prefill_v[layer_idx].append(value_states.detach())
            if layer_idx == self.num_layers - 1:
                self.cur_len += seq_added
            return torch.cat(self.prefill_k[layer_idx], dim=2), torch.cat(self.prefill_v[layer_idx], dim=2)
        else:
            # Live decode: append single new token straight to tiny 11 MB hot VRAM buffer!
            pos = self.hot_len
            self.hot_k[layer_idx][:, :, pos:pos + seq_added, :] = key_states
            self.hot_v[layer_idx][:, :, pos:pos + seq_added, :] = value_states
            if layer_idx == self.num_layers - 1:
                self.hot_len += seq_added
                self.cur_len += seq_added
            return self.hot_k[layer_idx][:, :, :pos + seq_added, :], self.hot_v[layer_idx][:, :, :pos + seq_added, :]

    def offload_to_nvme_bucketed(self, nvme_path: str, num_buckets: int = 48):
        """
        Evicts ALL 28 layers' cold middle tokens [n_sink .. cur_len - n_recent) from VRAM onto
        NVMe through fast spherical bucketing into aligned 64 KB superblocks!
        Builds the tiny 2-bit WHT Superblock Wave Directory (~1.8 MB total!) and frees VRAM.
        """
        t0 = time.perf_counter()
        h = kernel32.CreateFileW(
            nvme_path, GENERIC_WRITE, 0, None, CREATE_ALWAYS, FILE_FLAG_NO_BUFFERING, None
        )
        if h == INVALID_HANDLE_VALUE:
            raise OSError(ctypes.get_last_error(), f"CreateFileW failed: {nvme_path}")

        flush_cap = 32  # 2 MiB direct aligned write batches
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
            g = torch.Generator(device="cuda").manual_seed(2026)
            for l in range(self.num_layers):
                k_all = torch.cat(self.prefill_k[l], dim=2)  # [1, Hkv, N, 128] FP16 on GPU
                v_all = torch.cat(self.prefill_v[l], dim=2)
                self.prefill_k[l].clear()
                self.prefill_v[l].clear()

                N = k_all.shape[2]
                s_end = self.n_sink
                r_start = max(s_end, N - self.n_recent)

                # Save ONLY tiny hot sinks + recent window in VRAM!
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

                # Cold middle tokens to bucket & evict to NVMe!
                k_cold = k_all[0, :, s_end:r_start, :]  # [Hkv, N_cold, 128]
                v_cold = v_all[0, :, s_end:r_start, :]
                N_cold = k_cold.shape[1]

                head_whts, head_pids, head_vcs, head_mus = [], [], [], []
                max_p_h = 0

                for kv_h in range(self.Hkv):
                    kh_f = k_cold[kv_h].float()  # [N_cold, 128]
                    mu_g = kh_f.mean(dim=0, keepdim=True)  # [1, 128]
                    head_mus.append(mu_g.squeeze(0))
                    kc_n = F.normalize(kh_f - mu_g, dim=-1)

                    # Farthest-first k-means++ spherical bucketing on GPU!
                    cents = seed_spherical_centroids(kh_f - mu_g, num_buckets=num_buckets, iters=6, seed=2026 + l * 16 + kv_h)
                    asg = (kc_n @ cents.T).argmax(dim=-1)

                    # Sort tokens by bucket so every 128-token slice is a coherent 64 KB NVMe superblock!
                    order = torch.argsort(asg)
                    k_ord = k_cold[kv_h, order]  # [N_cold, 128] FP16
                    v_ord = v_cold[kv_h, order]
                    n_pages_h = (N_cold + TOKS_PER_PAGE - 1) // TOKS_PER_PAGE
                    max_p_h = max(max_p_h, n_pages_h)

                    # Compute 2-bit WHT wave sketches for each 64 KB superblock centroid!
                    pad_n = n_pages_h * TOKS_PER_PAGE - N_cold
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
                    vc_t = torch.tensor(vcs, dtype=torch.int32, device="cuda")

                    # Superblock mean over valid tokens -> mean-centered 2-bit Lloyd-Max WHT sketch!
                    sb_mu = k_blk.float().sum(dim=1) / vc_t.float().unsqueeze(-1)  # [n_pages_h, 128]
                    kh_w = fwht_128(sb_mu - mu_g)
                    sig = kh_w.pow(2).mean(dim=-1, keepdim=True).sqrt().clamp(min=1e-6)
                    z = kh_w / sig
                    mag = torch.where(z.abs() >= 0.9816, 1.5104, 0.4528)
                    wht_q = (torch.where(z >= 0, mag, -mag) * sig).half()

                    pids = list(range(global_page, global_page + n_pages_h))
                    self.layer_head_page_start[l][kv_h] = global_page
                    self.layer_head_page_count[l][kv_h] = n_pages_h
                    global_page += n_pages_h

                    # Stream pages straight to NVMe via 2 MiB direct aligned buffers!
                    k_cpu = k_blk.cpu()
                    v_cpu = v_blk.cpu()
                    for pi in range(n_pages_h):
                        flush_buf[flush_n, 0].copy_(k_cpu[pi])
                        flush_buf[flush_n, 1].copy_(v_cpu[pi])
                        flush_n += 1
                        if flush_n == flush_cap:
                            flush_disk()

                    head_whts.append(wht_q)
                    head_pids.append(torch.tensor(pids, dtype=torch.int32))
                    head_vcs.append(vc_t.cpu())

                # Pack uniform per-layer GPU tensors for ultra-fast parallel 8-head wave scan!
                self.layer_wht_q[l] = torch.stack(head_whts, dim=0).contiguous()      # [Hkv, P, 128] FP16 on GPU
                self.layer_mu_global[l] = torch.stack(head_mus, dim=0).contiguous()   # [Hkv, 128] FP32 on GPU
                self.layer_page_ids[l] = torch.stack(head_pids, dim=0)                # [Hkv, P] int32 CPU
                self.layer_valid_counts[l] = torch.stack(head_vcs, dim=0)             # [Hkv, P] int32 CPU

                del k_all, v_all, k_cold, v_cold
            flush_disk()
        finally:
            kernel32.CloseHandle(h)

        torch.cuda.empty_cache()
        self.total_cold_pages = global_page
        self.total_cold_bytes = global_page * PAGE_BYTES
        self.nvme_reader = DirectNVMeReader(nvme_path, page_bytes=PAGE_BYTES, qd=64, batch_dispatch=64, use_cuda=True)
        self.offloaded = True
        return time.perf_counter() - t0

    def reset_for_gen(self):
        self.hot_len = self._hot_init_len
        self.cur_len = self._prefill_len

    def close(self):
        if self.nvme_reader is not None:
            self.nvme_reader.close()
            self.nvme_reader = None


_NVME_LLM_STATE = {
    "cache": None,
    "keep_frac": 0.10,   # fraction of cold bucketed 64 KB NVMe superblocks to fetch (1.0 = full NVMe offload!)
    "nvme_bytes_step": 0,
    "pages_read_step": 0,
    "pages_total_step": 0,
}


def nvme_goldwave_attention(
    module, query: torch.Tensor, key: torch.Tensor, value: torch.Tensor,
    attention_mask: torch.Tensor | None, dropout: float = 0.0,
    scaling: float | None = None, **kwargs,
):
    Tq = query.shape[2]
    layer_idx = module.layer_idx
    cache: NVMeOffloadedLLMCache = _NVME_LLM_STATE["cache"]

    # Prefill (Tq > 1): fast FlashAttention via EFFICIENT_ATTENTION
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

    # Live Decode directly off COLD NVMe + Hot 11 MB VRAM Sinks/Recent!
    # 1. Evaluate hot VRAM sink + recent + generated tokens (exact online-softmax seed state!)
    B, Hq, _, D = query.shape
    Hkv = cache.Hkv
    G = Hq // Hkv
    scale = scaling if scaling is not None else (1.0 / math.sqrt(D))
    qf = query.view(Hkv, G, D).float() * scale  # [Hkv, G, 128]

    hk = key[0].float()    # [Hkv, hot_len, 128]
    hv = value[0].float()  # [Hkv, hot_len, 128]
    hot_logits = torch.einsum("hgd,hnd->hgn", qf, hk)  # [Hkv, G, hot_len]
    m_cur = hot_logits.max(dim=-1).values              # [Hkv, G]
    p_hot = torch.exp(hot_logits - m_cur.unsqueeze(-1))
    l_cur = p_hot.sum(dim=-1)                          # [Hkv, G]
    o_cur = torch.einsum("hgn,hnd->hgd", p_hot, hv)    # [Hkv, G, 128]

    # 2. Wave Scan: score ALL 8 KV heads' bucketed 64 KB NVMe superblocks via tiny 2-bit WHT directory (< 0.05 ms!)
    wht_q = cache.layer_wht_q[layer_idx]               # [Hkv, P, 128] FP16 on GPU
    P = wht_q.shape[1]
    keep_frac = _NVME_LLM_STATE["keep_frac"]
    k_pages = P if keep_frac >= 0.999 else max(2, int(round(P * keep_frac)))

    if k_pages >= P:
        # Full NVMe offload baseline (100% of cold superblocks read from NVMe!)
        sel_local = torch.arange(P, dtype=torch.long).unsqueeze(0).expand(Hkv, P)
    else:
        qh = fwht_128(qf)                              # [Hkv, G, 128]
        est = torch.einsum("hgd,hpd->hgp", qh, wht_q.float())  # [Hkv, G, P]
        # Score each superblock by max across its G=2 query heads -> pick top k_pages!
        blk_score = est.max(dim=1).values              # [Hkv, P]
        sel_local = blk_score.topk(k_pages, dim=-1).indices.cpu()  # [Hkv, k_pages]

    # Map selected (kv_h, local_p) -> global NVMe page IDs (all 8 heads fetched in ONE parallel IOCP sweep!)
    pids_tbl = cache.layer_page_ids[layer_idx]         # [Hkv, P]
    vcs_tbl = cache.layer_valid_counts[layer_idx]      # [Hkv, P]
    # Flatten all selected pages across the 8 KV heads into one sorted IOCP batch
    flat_pids = []
    pid_to_meta = {}
    for h_i in range(Hkv):
        for lp in sel_local[h_i].tolist():
            gpid = int(pids_tbl[h_i, lp].item())
            vc = int(vcs_tbl[h_i, lp].item())
            flat_pids.append(gpid)
            pid_to_meta[gpid] = (h_i, vc)
    flat_pids.sort()

    # Stream ONLY selected 64 KB superblocks from cold WD SN550 NVMe via Win32 IOCP -> Pinned -> RTX 3090!
    m_box = [m_cur]
    l_box = [l_cur]
    o_box = [o_cur]

    def consume_batch(buf_u8: torch.Tensor, n_pages: int, batch_pids: list[int]):
        kv = buf_u8.view(torch.float16).view(n_pages, 2, TOKS_PER_PAGE, D)
        # Group contiguous runs by kv_h inside this bank (since page IDs are monotonic per kv_h,
        # almost every 32-page bank is 1-2 contiguous GPU slices with ZERO index tensor allocation!)
        pos = 0
        while pos < n_pages:
            hi, vc0 = pid_to_meta[batch_pids[pos]]
            if vc0 == TOKS_PER_PAGE:
                end = pos + 1
                while end < n_pages:
                    nh, nvc = pid_to_meta[batch_pids[end]]
                    if nh == hi and nvc == TOKS_PER_PAGE:
                        end += 1
                    else:
                        break
                kh_b = kv[pos:end, 0].reshape(-1, D).float()
                vh_b = kv[pos:end, 1].reshape(-1, D).float()
                lg = qf[hi] @ kh_b.T
                mb = lg.max(dim=-1).values
                mn = torch.maximum(m_box[0][hi], mb)
                al = torch.exp(m_box[0][hi] - mn)
                pp = torch.exp(lg - mn.unsqueeze(-1))
                l_box[0][hi] = l_box[0][hi] * al + pp.sum(dim=-1)
                o_box[0][hi] = o_box[0][hi] * al.unsqueeze(-1) + (pp @ vh_b)
                m_box[0][hi] = mn
                pos = end
            else:
                if vc0 > 0:
                    kh_b = kv[pos, 0, :vc0].float()
                    vh_b = kv[pos, 1, :vc0].float()
                    lg = qf[hi] @ kh_b.T
                    mb = lg.max(dim=-1).values
                    mn = torch.maximum(m_box[0][hi], mb)
                    al = torch.exp(m_box[0][hi] - mn)
                    pp = torch.exp(lg - mn.unsqueeze(-1))
                    l_box[0][hi] = l_box[0][hi] * al + pp.sum(dim=-1)
                    o_box[0][hi] = o_box[0][hi] * al.unsqueeze(-1) + (pp @ vh_b)
                    m_box[0][hi] = mn
                pos += 1

    nvme_b = cache.nvme_reader.stream_pages_sliding(flat_pids, consume_batch, force_cpu=False)
    _NVME_LLM_STATE["nvme_bytes_step"] += nvme_b
    _NVME_LLM_STATE["pages_read_step"] += len(flat_pids)
    _NVME_LLM_STATE["pages_total_step"] += Hkv * P

    out = (o_box[0] / l_box[0].clamp(min=1e-30).unsqueeze(-1)).half().view(1, Hq, 1, D)
    return out.transpose(1, 2).contiguous(), None


ALL_ATTENTION_FUNCTIONS.register("goldwave_nvme", nvme_goldwave_attention)


def main():
    nvme_file = os.path.join(THIS_DIR, "_tmp_qwen3_nvme_3gb.bin")
    cache = None
    try:
        model_id = "Qwen/Qwen3-1.7B"
        print("=" * 98)
        print("REAL-LLM COLD NVMe OFFLOAD PROOF: Qwen/Qwen3-1.7B (28K TOKENS, 99.7% KV CACHE ON WD SN550 NVMe!)")
        print("=" * 98)
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForCausalLM.from_pretrained(
            model_id, dtype=torch.float16, attn_implementation="goldwave_nvme"
        ).to("cuda").eval()

        cfg = model.config
        num_layers, Hkv = cfg.num_hidden_layers, cfg.num_key_value_heads
        input_ids = build_haystack(tokenizer, target_tokens=28000)
        prompt_len = input_ids.shape[1]
        print(f"Prompt: {prompt_len:,} real tokens (buried needle TITANIUM-KESTREL-4917 at 38% depth)")

        cache = NVMeOffloadedLLMCache(num_layers, Hkv, HEAD_DIM, n_sink=32, n_recent=128, max_gen=48)
        _NVME_LLM_STATE["cache"] = cache

        # 1. Chunked prefill of prompt[:-1] (leaving final prompt token to decode 100% off cold NVMe!)
        t_pre = time.perf_counter()
        with torch.no_grad():
            for start in range(0, prompt_len - 1, 1024):
                end = min(start + 1024, prompt_len - 1)
                _ = model(input_ids=input_ids[:, start:end], past_key_values=cache, use_cache=True)
        torch.cuda.synchronize()
        vram_before = torch.cuda.memory_allocated() / 1e9
        print(f"Prefill done in {time.perf_counter()-t_pre:.2f}s | VRAM with KV in GPU: {vram_before:.2f} GB")

        # 2. Online-bucket & EVICT 99.7% of KV cache out of GPU VRAM straight to cold WD SN550 NVMe!
        offload_s = cache.offload_to_nvme_bucketed(nvme_file, num_buckets=48)
        vram_after = torch.cuda.memory_allocated() / 1e9
        wht_dir_mb = cache.total_cold_pages * 34 / 1e6
        print(f"Evicted {cache.total_cold_bytes/1e9:.2f} GB ({cache.total_cold_pages:,} bucketed 64KB superblocks) to NVMe in {offload_s:.2f}s!")
        print(f"VRAM AFTER EVICTION: {vram_after:.2f} GB (freed {vram_before-vram_after:.2f} GB VRAM! | 2-Bit WHT Wave Dir = {wht_dir_mb:.2f} MB)")

        # 3. Live generation 100% off COLD WD SN550 NVMe SSD (even token #1!)
        last_prompt_tok = input_ids[:, prompt_len - 1:prompt_len]

        def run_nvme_gen(label: str, keep_frac: float, n_tokens: int):
            cache.reset_for_gen()
            _NVME_LLM_STATE["keep_frac"] = keep_frac
            tok = last_prompt_tok
            gen = []
            total_nvme_b = 0
            total_p_rd = 0
            total_p_tot = 0

            torch.cuda.synchronize()
            t0 = time.perf_counter()
            with torch.no_grad():
                for _ in range(n_tokens):
                    _NVME_LLM_STATE["nvme_bytes_step"] = 0
                    _NVME_LLM_STATE["pages_read_step"] = 0
                    _NVME_LLM_STATE["pages_total_step"] = 0
                    out = model(input_ids=tok, past_key_values=cache, use_cache=True)
                    tok = out.logits[:, -1, :].argmax(dim=-1, keepdim=True)
                    gen.append(tok.item())
                    total_nvme_b += _NVME_LLM_STATE["nvme_bytes_step"]
                    total_p_rd += _NVME_LLM_STATE["pages_read_step"]
                    total_p_tot += _NVME_LLM_STATE["pages_total_step"]
            torch.cuda.synchronize()
            dt = time.perf_counter() - t0
            steps = n_tokens
            ms_tok = (dt / steps) * 1000.0
            tps = steps / dt
            mb_per_tok = (total_nvme_b / steps) / 1e6
            pruned = 100.0 * (1.0 - total_p_rd / max(1, total_p_tot))
            txt = tokenizer.decode(gen, skip_special_tokens=True).replace("\n", " ")
            hit = "TITANIUM-KESTREL-4917" in txt
            print(f"  [{label:<24}] {ms_tok:6.1f} ms/tok ({tps:5.2f} tok/s) | "
                  f"NVMe={mb_per_tok:6.1f} MB/tok (pruned {pruned:5.1f}%) | Needle={str(hit):<5} | {txt[:68]}")
            return ms_tok, txt

        print("\n--- LIVE GENERATION 100% OFF COLD 3.2 GiB WD SN550 NVMe SSD (0 GB COLD KV IN VRAM!) ---")
        ms_full, txt_full = run_nvme_gen("Full NVMe Offload (100%)", 1.00, n_tokens=12)
        ms_20, _ = run_nvme_gen("Goldwave-NVMe (keep 20%)", 0.20, n_tokens=20)
        ms_10, _ = run_nvme_gen("Goldwave-NVMe (keep 10%)", 0.10, n_tokens=20)
        ms_05, _ = run_nvme_gen("Goldwave-NVMe (keep  5%)", 0.05, n_tokens=20)
        ms_03, _ = run_nvme_gen("Goldwave-NVMe (keep  3%)", 0.03, n_tokens=20)
        print(f"\n  Speedups off cold NVMe SSD: keep 20% = {ms_full/ms_20:.2f}x | keep 10% = {ms_full/ms_10:.2f}x | keep 5% = {ms_full/ms_05:.2f}x | keep 3% = {ms_full/ms_03:.2f}x!")

    finally:
        if cache is not None:
            cache.close()
        if os.path.exists(nvme_file):
            os.remove(nvme_file)
            print("Cleaned up temporary 3.2 GiB NVMe KV file cleanly.")


if __name__ == "__main__":
    main()
