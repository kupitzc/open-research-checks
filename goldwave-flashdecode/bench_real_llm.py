"""
Real Open-Weights LLM Evaluation for Goldwave FlashDecode & Goldwave-Sketch (2-Bit WHT)
Compares on real trained weights (default: Qwen/Qwen3-1.7B, FP16, ~28k needle-in-a-haystack):
  1. Stock NVIDIA cuDNN 9 SDPA
  2. Goldwave Exact Dense Split-K (zero approximation, native strided static cache)
  3. Goldwave Certified Chunk Envelopes (exposes the 128D worst-case geometric-ball wall)
  4. Goldwave-Sketch 2-Bit WHT Living-Recursive (mean-centered Walsh-Hadamard 2-bit
     wave scan + live seed condensation -> breaks the 128D wall on real LLM weights!)

Usage:
  python bench_real_llm.py --model Qwen/Qwen3-1.7B --tokens 28000
"""
import argparse
import glob
import math
import os
import sys
import time
import zipfile
import torch
import torch.nn.functional as F
from torch.nn.attention import SDPBackend, sdpa_kernel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from goldwave_kernel import GoldwaveEngine
from goldwave_sketch_kernel import GoldwaveSketchEngine

from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.cache_utils import Cache
from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS


class GoldwaveStaticCache(Cache):
    def __init__(self, num_layers: int, B: int, Hkv: int, max_len: int, head_dim: int,
                 engine: GoldwaveEngine, sketch_engine: GoldwaveSketchEngine, Bk: int = 64):
        super().__init__(layers=[])
        self.num_layers = num_layers
        self.B = B
        self.Hkv = Hkv
        self.max_len = max_len
        self.head_dim = head_dim
        self.engine = engine
        self.sketch_engine = sketch_engine
        self.Bk = Bk
        self.M_cap = (max_len + Bk - 1) // Bk
        self.cur_len = 0
        self.summaries_ready = False
        self.sketches_ready = False
        self.update_mode = "none"  # "none" | "envelope" | "sketch"

        self.k_bufs = [torch.empty(B, Hkv, max_len, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.v_bufs = [torch.empty(B, Hkv, max_len, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        # Certified envelope buffers
        self.mu_bufs = [torch.empty(B, Hkv, self.M_cap, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.w_bufs  = [torch.empty(B, Hkv, self.M_cap, head_dim, dtype=torch.float16, device="cuda") for _ in range(num_layers)]
        self.r_bufs  = [torch.empty(B, Hkv, self.M_cap, dtype=torch.float32, device="cuda") for _ in range(num_layers)]
        # 2-bit WHT wave-sketch buffers (34 bytes/token vs 512 bytes FP16 K+V)
        self.mu_head = [torch.zeros(B, Hkv, head_dim, dtype=torch.float32, device="cuda") for _ in range(num_layers)]
        self.uv_bufs = [torch.empty(B, Hkv, max_len, 8, dtype=torch.int32, device="cuda") for _ in range(num_layers)]
        self.sig_bufs = [torch.empty(B, Hkv, max_len, dtype=torch.float16, device="cuda") for _ in range(num_layers)]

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
        if seq_added == 1:
            if self.update_mode == "envelope" and self.summaries_ready:
                last_blk = (end - 1) // self.Bk
                self.engine.build_summary(
                    self.k_bufs[layer_idx], self.Bk,
                    mu=self.mu_bufs[layer_idx], w=self.w_bufs[layer_idx], r=self.r_bufs[layer_idx],
                    N=end, M_cap=self.M_cap, blk_offset=last_blk, num_blks=1,
                )
            elif self.update_mode == "sketch" and self.sketches_ready:
                # O(1) single-token WHT sketch update (1 warp!) using frozen prefill mu_head!
                self.sketch_engine.build_sketch(
                    self.k_bufs[layer_idx],
                    mu_head=self.mu_head[layer_idx],
                    uv_buf=self.uv_bufs[layer_idx],
                    sig_buf=self.sig_bufs[layer_idx],
                    N=end, tok_offset=end - 1, num_toks=1,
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

    def build_all_sketches(self):
        for l in range(self.num_layers):
            self.mu_head[l] = self.k_bufs[l][:, :, :self.cur_len, :].float().mean(dim=2).contiguous()
            self.sketch_engine.build_sketch(
                self.k_bufs[l],
                mu_head=self.mu_head[l],
                uv_buf=self.uv_bufs[l],
                sig_buf=self.sig_bufs[l],
                N=self.cur_len, tok_offset=0, num_toks=self.cur_len,
            )
        self.sketches_ready = True


_GW_STATE = {
    "mode": "cudnn",
    "cache": None,
    "engine": None,
    "sketch_engine": None,
    "eps": 1e-3,
    "margin": 10.0,
    "capture_q": None,
}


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

    mode = _GW_STATE["mode"]
    if mode == "cudnn":
        with sdpa_kernel(SDPBackend.CUDNN_ATTENTION):
            out = F.scaled_dot_product_attention(
                query, key, value, attn_mask=None, is_causal=False, scale=scaling, enable_gqa=True
            )
        return out.transpose(1, 2).contiguous(), None

    cache: GoldwaveStaticCache = _GW_STATE["cache"]
    cur_len = key.shape[2]
    k_full = cache.k_bufs[layer_idx]
    v_full = cache.v_bufs[layer_idx]

    if mode == "exact":
        eng: GoldwaveEngine = _GW_STATE["engine"]
        splits = 20 if cur_len >= 16384 else 10
        out = eng.exact_decode(query, k_full, v_full, N=cur_len, scale=scaling, splits=splits)
        return out.transpose(1, 2).contiguous(), None

    if mode == "envelope":
        eng: GoldwaveEngine = _GW_STATE["engine"]
        out = eng.goldwave_decode(
            query, k_full, v_full,
            cache.mu_bufs[layer_idx], cache.w_bufs[layer_idx], cache.r_bufs[layer_idx],
            Bk=cache.Bk, eps=_GW_STATE["eps"], N=cur_len, scale=scaling,
            wave_splits=10, part_splits=20, return_stats=False,
        )
        return out.transpose(1, 2).contiguous(), None

    if mode == "sketch":
        seng: GoldwaveSketchEngine = _GW_STATE["sketch_engine"]
        out = seng.sketch_decode(
            query, k_full, v_full,
            cache.mu_head[layer_idx], cache.uv_bufs[layer_idx], cache.sig_bufs[layer_idx],
            N=cur_len, margin=_GW_STATE["margin"], scale=scaling,
            return_stats=False,
        )
        return out.transpose(1, 2).contiguous(), None

    raise ValueError(mode)


ALL_ATTENTION_FUNCTIONS.register("goldwave_public", goldwave_attention_interface)


def build_stdlib_haystack(tokenizer, target_tokens: int = 28000):
    stdlib_path = os.__file__
    chunks = []
    if ".zip" in stdlib_path.lower():
        zpath = stdlib_path[:stdlib_path.lower().index(".zip") + 4]
        try:
            with zipfile.ZipFile(zpath, "r") as zf:
                for name in sorted(zf.namelist()):
                    if name.endswith(".py"):
                        txt = zf.read(name).decode("utf-8", errors="ignore")
                        if len(txt) > 800:
                            chunks.append(f"\n--- Module excerpt ({name}) ---\n" + txt[:5000])
                    if sum(len(c) for c in chunks) > target_tokens * 5:
                        break
        except Exception:
            pass
    if not chunks:
        stdlib_dir = os.path.dirname(stdlib_path)
        for fp in sorted(glob.glob(os.path.join(stdlib_dir, "*.py"))):
            try:
                txt = open(fp, "r", encoding="utf-8", errors="ignore").read()
                if len(txt) > 800:
                    chunks.append(f"\n--- Module excerpt ({os.path.basename(fp)}) ---\n" + txt[:5000])
            except Exception:
                pass
            if sum(len(c) for c in chunks) > target_tokens * 5:
                break
    if not chunks:
        tdir = os.path.dirname(torch.__file__)
        for fp in sorted(glob.glob(os.path.join(tdir, "*.py")) + glob.glob(os.path.join(tdir, "nn", "*.py"))):
            try:
                txt = open(fp, "r", encoding="utf-8", errors="ignore").read()
                if len(txt) > 800:
                    chunks.append(f"\n--- Module excerpt ({os.path.basename(fp)}) ---\n" + txt[:5000])
            except Exception:
                pass
            if sum(len(c) for c in chunks) > target_tokens * 5:
                break
    assert chunks, "Could not locate any Python source excerpts for haystack."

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
    seng = GoldwaveSketchEngine(G)
    _GW_STATE["engine"] = eng
    _GW_STATE["sketch_engine"] = seng

    input_ids = build_stdlib_haystack(tokenizer, target_tokens=args.tokens)
    prompt_len = input_ids.shape[1]
    print(f"Prompt tokens: {prompt_len:,} (layers={num_layers}, Hq={Hq}, Hkv={Hkv}, G={G}, D={D})")

    cache = GoldwaveStaticCache(num_layers, 1, Hkv, prompt_len + args.gen_steps + 64, D, eng, seng, Bk=64)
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

    # Build both certified envelopes and 2-bit WHT wave sketches once after prefill
    cache.build_all_summaries(Bk=64)
    t_sk0 = time.perf_counter()
    cache.build_all_sketches()
    torch.cuda.synchronize()
    sketch_build_ms = (time.perf_counter() - t_sk0) * 1000.0

    # =========================================================================
    # EXPERIMENT 1: RAW 28-LAYER ATTENTION SPEED & ACCURACY (CONTIGUOUS KV)
    # =========================================================================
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
    ex_errs, ex_rels = [], []
    for l in range(num_layers):
        o = eng.exact_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l], N=prompt_len, scale=scale, splits=20)
        ae = (o - refs[l]).abs().max().item()
        ex_errs.append(ae)
        ex_rels.append(ae / (refs[l].abs().max().item() + 1e-6))
    t_exact = bench_layers(lambda: [eng.exact_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l], N=prompt_len, scale=scale, splits=20) for l in range(num_layers)])

    env_prunes = []
    for l in range(num_layers):
        _, st = eng.goldwave_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l],
                                    cache.mu_bufs[l], cache.w_bufs[l], cache.r_bufs[l],
                                    Bk=64, eps=1e-3, N=prompt_len, scale=scale, return_stats=True)
        M = st["M"]
        env_prunes.append(max(0.0, 100.0 * (1.0 - (st["active_count"].float().mean().item() + st["seed_count"].float().mean().item()) / M)))
    t_env = bench_layers(lambda: [eng.goldwave_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l],
                                                      cache.mu_bufs[l], cache.w_bufs[l], cache.r_bufs[l],
                                                      Bk=64, eps=1e-3, N=prompt_len, scale=scale) for l in range(num_layers)])

    print(f"\n[Raw Attention ({num_layers} real layers, N={prompt_len:,} tokens, sketch_build={sketch_build_ms:.1f}ms)]")
    print(f"  PyTorch cuDNN 9      : {t_sdpa:.3f} ms/tok")
    print(f"  Exact Dense          : {t_exact:.3f} ms/tok ({t_sdpa/t_exact:.2f}x) | max_err={max(ex_errs):.2e} (rel={max(ex_rels):.2e})")
    print(f"  Certified Env (128D) : {t_env:.3f} ms/tok ({t_sdpa/t_env:.2f}x) | pruned={sum(env_prunes)/len(env_prunes):5.2f}%")

    for margin in (8.0, 9.5, 11.0):
        sk_prunes, sk_rels = [], []
        for l in range(num_layers):
            o, st = seng.sketch_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l],
                                       cache.mu_head[l], cache.uv_bufs[l], cache.sig_bufs[l],
                                       N=prompt_len, margin=margin, scale=scale, return_stats=True)
            kept = (st["active_count"].float().mean().item() + st["seed_count"].float().mean().item()) / prompt_len
            sk_prunes.append(max(0.0, 100.0 * (1.0 - kept)))
            sk_rels.append((o - refs[l]).abs().max().item() / (refs[l].abs().max().item() + 1e-6))
        t_sk = bench_layers(lambda m=margin: [seng.sketch_decode(real_qs[l], cache.k_bufs[l], cache.v_bufs[l],
                                                                 cache.mu_head[l], cache.uv_bufs[l], cache.sig_bufs[l],
                                                                 N=prompt_len, margin=m, scale=scale) for l in range(num_layers)])
        print(f"  WHT-Sketch (m={margin:4.1f}) : {t_sk:.3f} ms/tok ({t_sdpa/t_sk:.2f}x) | "
              f"pruned={sum(sk_prunes)/len(sk_prunes):5.1f}% | mean_rel={sum(sk_rels)/len(sk_rels):.4f} max_rel={max(sk_rels):.4f}")

    del k_slices, v_slices
    torch.cuda.empty_cache()

    # =========================================================================
    # EXPERIMENT 2: LIVE END-TO-END GENERATION (48 TOKENS, NEEDLE RETRIEVAL!)
    # =========================================================================
    def run_gen(mode: str, eps: float = 1e-3, margin: float = 10.0):
        cache.reset_to(prompt_len)
        cache.update_mode = mode if mode in ("envelope", "sketch") else "none"
        _GW_STATE["mode"] = mode
        _GW_STATE["eps"] = eps
        _GW_STATE["margin"] = margin
        tok = first_tok
        gen = [tok.item()]
        with torch.no_grad():
            _ = model(input_ids=tok, past_key_values=cache, use_cache=True)
        cache.reset_to(prompt_len)
        if mode == "envelope":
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

    print(f"\n[End-to-End Live Generation ({prompt_len:,} tokens -> {args.gen_steps} new tokens)]")
    ref_ids, ref_tps, ref_txt = run_gen("cudnn")
    print(f"  PyTorch cuDNN 9      : {ref_tps:6.2f} tok/s | {ref_txt[:115]}")
    for lbl, mode, margin in [
        ("Exact Dense", "exact", 10.0),
        ("Certified Env 1e-3", "envelope", 10.0),
        ("WHT-Sketch m=8.0", "sketch", 8.0),
        ("WHT-Sketch m=9.5", "sketch", 9.5),
        ("WHT-Sketch m=11.0", "sketch", 11.0),
    ]:
        ids, tps, txt = run_gen(mode, margin=margin)
        m = sum(1 for a, b in zip(ids, ref_ids) if a == b)
        has_needle = "TITANIUM-KESTREL-4917" in txt
        print(f"  {lbl:<20} : {tps:6.2f} tok/s ({tps/ref_tps:.2f}x) | Match={m:2d}/{len(ref_ids)} | Needle={str(has_needle):<5} | {txt[:95]}")


if __name__ == "__main__":
    main()
