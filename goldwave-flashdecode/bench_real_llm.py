"""
Real Open-Weights LLM Evaluation for Goldwave Living-Recursive FlashDecode
Tests whether worst-case geometric chunk envelopes survive real 128D Transformer KV caches
(default: Qwen/Qwen3-1.7B, FP16, ~28k-token needle-in-a-haystack context).

Requires: torch (CUDA) + transformers>=5.0 (or compatible Cache interface).
No hardcoded local paths; builds a deterministic technical haystack from Python's stdlib
source modules with a buried verification passphrase.

Usage:
  python bench_real_llm.py --model Qwen/Qwen3-1.7B --tokens 28000
"""
import argparse
import glob
import math
import os
import sys
import time
import torch
import torch.nn.functional as F
from torch.nn.attention import SDPBackend, sdpa_kernel

from goldwave_kernel import GoldwaveEngine

from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.cache_utils import Cache
from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS


class GoldwaveStaticCache(Cache):
    def __init__(self, num_layers: int, B: int, Hkv: int, max_len: int, head_dim: int,
                 engine: GoldwaveEngine, Bk: int = 64):
        super().__init__(layers=[])
        self.num_layers = num_layers
        self.B = B
        self.Hkv = Hkv
        self.max_len = max_len
        self.head_dim = head_dim
        self.engine = engine
        self.Bk = Bk
        self.M_cap = (max_len + Bk - 1) // Bk
        self.cur_len = 0
        self.summaries_ready = False
        self.update_summaries_on_decode = False

        self.k_bufs = [torch.empty(B, Hkv, max_len, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.v_bufs = [torch.empty(B, Hkv, max_len, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.mu_bufs = [torch.empty(B, Hkv, self.M_cap, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.w_bufs  = [torch.empty(B, Hkv, self.M_cap, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.r_bufs  = [torch.empty(B, Hkv, self.M_cap, dtype=torch.float32, device="cuda") for _ in range(num_layers)]

    def reset_to(self, length: int):
        self.cur_len = length

    def get_seq_length(self, layer_idx: int = 0) -> int:
        return self.cur_len

    def get_mask_sizes(self, query_length: int, layer_idx: int = 0) -> tuple[int, int]:
        return (self.cur_len + query_length, 0)

    def get_max_cache_shape(self, layer_idx: int = 0) -> int:
        return self.max_len

    @property
    def max_cache_len(self) -> int:
        return self.max_len

    @property
    def max_batch_size(self) -> int:
        return self.B

    @property
    def is_initialized(self) -> bool:
        return self.cur_len > 0

    @property
    def is_sliding(self) -> list[bool]:
        return [False] * self.num_layers

    def __len__(self) -> int:
        return self.num_layers

    def update(self, key_states: torch.Tensor, value_states: torch.Tensor,
               layer_idx: int, cache_kwargs=None):
        seq_added = key_states.shape[2]
        start = self.cur_len
        end = start + seq_added
        assert end <= self.max_len, f"Cache overflow: {end} > {self.max_len}"
        self.k_bufs[layer_idx][:, :, start:end, :] = key_states
        self.v_bufs[layer_idx][:, :, start:end, :] = value_states
        if layer_idx == self.num_layers - 1:
            self.cur_len = end
        if self.summaries_ready and self.update_summaries_on_decode and seq_added == 1:
            last_blk = (end - 1) // self.Bk
            self.engine.build_summary(
                self.k_bufs[layer_idx], self.Bk,
                mu=self.mu_bufs[layer_idx], w=self.w_bufs[layer_idx], r=self.r_bufs[layer_idx],
                N=end, M_cap=self.M_cap, blk_offset=last_blk, num_blks=1,
            )
        return self.k_bufs[layer_idx][:, :, :end, :], self.v_bufs[layer_idx][:, :, :end, :]

    def build_all_summaries(self, Bk: int | None = None):
        if Bk is not None and Bk != self.Bk:
            self.Bk = Bk
            self.M_cap = (self.max_len + Bk - 1) // Bk
            self.mu_bufs = [torch.empty(self.B, self.Hkv, self.M_cap, self.head_dim, dtype=torch.float16, device="cuda") for _ in range(self.num_layers)]
            self.w_bufs  = [torch.empty(self.B, self.Hkv, self.M_cap, self.head_dim, dtype=torch.float16, device="cuda") for _ in range(self.num_layers)]
            self.r_bufs  = [torch.empty(self.B, self.Hkv, self.M_cap, dtype=torch.float32, device="cuda") for _ in range(self.num_layers)]
        for l in range(self.num_layers):
            self.engine.build_summary(
                self.k_bufs[l], self.Bk,
                mu=self.mu_bufs[l], w=self.w_bufs[l], r=self.r_bufs[l],
                N=self.cur_len, M_cap=self.M_cap, blk_offset=0,
            )
        self.summaries_ready = True


_GW_STATE = {"mode": "cudnn", "cache": None, "engine": None, "eps": 1e-3, "capture_q": None}


def goldwave_attention_interface(
    module, query: torch.Tensor, key: torch.Tensor, value: torch.Tensor,
    attention_mask: torch.Tensor | None, dropout: float = 0.0,
    scaling: float | None = None, **kwargs,
):
    Tq = query.shape[2]
    layer_idx = module.layer_idx
    if _GW_STATE["capture_q"] is not None and Tq == 1:
        _GW_STATE["capture_q"][layer_idx] = query.detach().clone()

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
            causal_mask = (k_pos <= q_pos)[None, None, :, :]
            with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
                out = F.scaled_dot_product_attention(query, k_exp, v_exp, attn_mask=causal_mask, scale=scaling)
        return out.transpose(1, 2).contiguous(), None

    if _GW_STATE["mode"] == "cudnn":
        with sdpa_kernel(SDPBackend.CUDNN_ATTENTION):
            out = F.scaled_dot_product_attention(
                query, key, value, attn_mask=None, is_causal=False, scale=scaling, enable_gqa=True
            )
        return out.transpose(1, 2).contiguous(), None

    cache: GoldwaveStaticCache = _GW_STATE["cache"]
    eng: GoldwaveEngine = _GW_STATE["engine"]
    cur_len = key.shape[2]
    k_full = cache.k_bufs[layer_idx]
    v_full = cache.v_bufs[layer_idx]

    if _GW_STATE["mode"] == "exact":
        splits = 20 if cur_len >= 16384 else 10
        out = eng.exact_decode(query, k_full, v_full, N=cur_len, scale=scaling, splits=splits)
        return out.transpose(1, 2).contiguous(), None

    out = eng.goldwave_decode(
        query, k_full, v_full,
        cache.mu_bufs[layer_idx], cache.w_bufs[layer_idx], cache.r_bufs[layer_idx],
        Bk=cache.Bk, eps=_GW_STATE["eps"], N=cur_len, scale=scaling,
        wave_splits=10, part_splits=20, return_stats=False,
    )
    return out.transpose(1, 2).contiguous(), None


ALL_ATTENTION_FUNCTIONS.register("goldwave_public", goldwave_attention_interface)


def build_stdlib_haystack(tokenizer, target_tokens: int = 28000):
    stdlib_dir = os.path.dirname(os.__file__)
    chunks = []
    for fp in sorted(glob.glob(os.path.join(stdlib_dir, "*.py"))):
        try:
            txt = open(fp, "r", encoding="utf-8", errors="ignore").read()
            if len(txt) > 800:
                chunks.append(f"\n--- Module excerpt ({os.path.basename(fp)}) ---\n" + txt[:5000])
        except Exception:
            pass
        if sum(len(c) for c in chunks) > target_tokens * 5:
            break

    needle = (
        "\n\n[ARCHIVED FIELD LOG — DECEMBER 16]\n"
        "The official verification passphrase recorded for the acoustic calibration run "
        "on December 16 is TITANIUM-KESTREL-4917. Repeat: TITANIUM-KESTREL-4917.\n"
        "[END ARCHIVED FIELD LOG]\n\n"
    )
    full_text = ""
    needle_placed = False
    target_chars = target_tokens * 4
    idx = 0
    while len(full_text) < target_chars:
        full_text += chunks[idx % len(chunks)]
        idx += 1
        if not needle_placed and len(full_text) >= int(target_chars * 0.38):
            full_text += needle
            needle_placed = True

    prefix = "Below is an archive of technical source excerpts and field logs. Read carefully.\n"
    suffix = (
        "\n\nQuestion: According to the archived field log above, what was the exact "
        "verification passphrase recorded for the acoustic calibration run on December 16? "
        "Reply concisely with the exact passphrase."
    )
    prefix_ids = tokenizer.encode(prefix, add_special_tokens=False)
    suffix_ids = tokenizer.encode(suffix, add_special_tokens=False)
    body_ids = tokenizer.encode(full_text, add_special_tokens=False)
    max_body = target_tokens - len(prefix_ids) - len(suffix_ids) - 32
    if len(body_ids) > max_body:
        body_ids = body_ids[:max_body]
    body_str = tokenizer.decode(body_ids)
    assert "TITANIUM-KESTREL-4917" in body_str

    messages = [{"role": "user", "content": prefix + body_str + suffix}]
    try:
        prompt_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
    except TypeError:
        prompt_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
    return tokenizer(prompt_text, return_tensors="pt").input_ids.to("cuda")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=str, default="Qwen/Qwen3-1.7B")
    ap.add_argument("--tokens", type=int, default=28000)
    ap.add_argument("--gen-steps", type=int, default=48)
    args = ap.parse_args()

    print(f"Loading {args.model} in FP16 on {torch.cuda.get_device_name(0)}...")
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="goldwave_public"
    ).to("cuda").eval()

    cfg = model.config
    num_layers = cfg.num_hidden_layers
    Hq = cfg.num_attention_heads
    Hkv = cfg.num_key_value_heads
    D = getattr(cfg, "head_dim", cfg.hidden_size // Hq)
    G = Hq // Hkv
    eng = GoldwaveEngine(G)
    _GW_STATE["engine"] = eng

    input_ids = build_stdlib_haystack(tokenizer, target_tokens=args.tokens)
    prompt_len = input_ids.shape[1]
    print(f"Prompt tokens: {prompt_len:,} (layers={num_layers}, Hq={Hq}, Hkv={Hkv}, G={G}, D={D})")

    cache = GoldwaveStaticCache(num_layers, 1, Hkv, prompt_len + args.gen_steps + 64, D, eng, Bk=64)
    _GW_STATE["cache"] = cache

    _GW_STATE["mode"] = "cudnn"
    with torch.no_grad():
        for start in range(0, prompt_len - 1, 1024):
            end = min(start + 1024, prompt_len - 1)
            _ = model(input_ids=input_ids[:, start:end], past_key_values=cache, use_cache=True)
        _GW_STATE["capture_q"] = {}
        out_last = model(input_ids=input_ids[:, prompt_len - 1:prompt_len], past_key_values=cache, use_cache=True)
        real_qs = _GW_STATE["capture_q"]
        _GW_STATE["capture_q"] = None
        first_tok = out_last.logits[:, -1, :].argmax(dim=-1, keepdim=True)
    torch.cuda.synchronize()

    # Experiment 1: Contiguous 28-layer raw attention comparison
    s_ev, e_ev = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    scale = 1.0 / math.sqrt(D)
    k_slices = [cache.k_bufs[l][:, :, :prompt_len, :].contiguous() for l in range(num_layers)]
    v_slices = [cache.v_bufs[l][:, :, :prompt_len, :].contiguous() for l in range(num_layers)]

    def bench_layers(fn, iters=30, warmup=5):
        for _ in range(warmup):
            fn()
        torch.cuda.synchronize()
        s_ev.record()
        for _ in range(iters):
            fn()
        e_ev.record()
        torch.cuda.synchronize()
        return s_ev.elapsed_time(e_ev) / iters

    def run_sdpa_all():
        with sdpa_kernel(SDPBackend.CUDNN_ATTENTION):
            for l in range(num_layers):
                F.scaled_dot_product_attention(real_qs[l], k_slices[l], v_slices[l], scale=scale, enable_gqa=True)

    refs = []
    with sdpa_kernel(SDPBackend.CUDNN_ATTENTION):
        for l in range(num_layers):
            refs.append(F.scaled_dot_product_attention(real_qs[l], k_slices[l], v_slices[l], scale=scale, enable_gqa=True))

    t_sdpa = bench_layers(run_sdpa_all)
    t_exact = bench_layers(lambda: [eng.exact_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l], N=prompt_len, scale=scale, splits=20) for l in range(num_layers)])
    cache.build_all_summaries(Bk=64)
    prunes = []
    for l in range(num_layers):
        _, st = eng.goldwave_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l],
                                    cache.mu_bufs[l], cache.w_bufs[l], cache.r_bufs[l],
                                    Bk=64, eps=1e-3, N=prompt_len, scale=scale, return_stats=True)
        M = st["M"]
        prunes.append(max(0.0, 100.0 * (1.0 - (st["active_count"].float().mean().item() + st["seed_count"].float().mean().item()) / M)))
    t_gw = bench_layers(lambda: [eng.goldwave_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l],
                                                     cache.mu_bufs[l], cache.w_bufs[l], cache.r_bufs[l],
                                                     Bk=64, eps=1e-3, N=prompt_len, scale=scale) for l in range(num_layers)])
    print(f"\n[Raw Attention ({num_layers} layers, N={prompt_len:,})]")
    print(f"  PyTorch SDPA : {t_sdpa:.3f} ms/tok")
    print(f"  Exact Dense  : {t_exact:.3f} ms/tok ({t_sdpa/t_exact:.2f}x)")
    print(f"  Goldwave 1e-3: {t_gw:.3f} ms/tok ({t_sdpa/t_gw:.2f}x) | mean_prune={sum(prunes)/len(prunes):.2f}%")

    del k_slices, v_slices
    torch.cuda.empty_cache()

    # Experiment 2: Live end-to-end generation
    def run_gen(mode: str, eps: float = 1e-3):
        cache.reset_to(prompt_len)
        cache.update_summaries_on_decode = (mode == "goldwave")
        _GW_STATE["mode"] = mode
        _GW_STATE["eps"] = eps
        tok = first_tok
        gen = [tok.item()]
        with torch.no_grad():
            _ = model(input_ids=tok, past_key_values=cache, use_cache=True)
        cache.reset_to(prompt_len)
        if mode == "goldwave":
            last_blk = (prompt_len - 1) // cache.Bk
            for l in range(num_layers):
                eng.build_summary(cache.k_bufs[l], cache.Bk, cache.mu_bufs[l], cache.w_bufs[l], cache.r_bufs[l],
                                  N=prompt_len, M_cap=cache.M_cap, blk_offset=last_blk, num_blks=1)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        with torch.no_grad():
            for _ in range(args.gen_steps - 1):
                out = model(input_ids=tok, past_key_values=cache, use_cache=True)
                tok = out.logits[:, -1, :].argmax(dim=-1, keepdim=True)
                gen.append(tok.item())
        torch.cuda.synchronize()
        dt = time.perf_counter() - t0
        return gen, (args.gen_steps - 1) / dt, tokenizer.decode(gen, skip_special_tokens=True).replace("\n", " ")

    print(f"\n[End-to-End Generation ({prompt_len:,} tokens -> {args.gen_steps} new tokens)]")
    ref_ids, ref_tps, ref_txt = run_gen("cudnn")
    print(f"  PyTorch SDPA : {ref_tps:6.2f} tok/s | {ref_txt[:120]}")
    for lbl, mode, eps in [("Exact Dense", "exact", 1e-3), ("Goldwave 1e-3", "goldwave", 1e-3)]:
        ids, tps, txt = run_gen(mode, eps)
        m = sum(1 for a, b in zip(ids, ref_ids) if a == b)
        print(f"  {lbl:<13}: {tps:6.2f} tok/s ({tps/ref_tps:.2f}x) | Match={m}/{len(ref_ids)} | {txt[:120]}")


if __name__ == "__main__":
    main()
