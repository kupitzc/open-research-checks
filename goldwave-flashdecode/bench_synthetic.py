"""
Synthetic + Adversarial Benchmark Suite for Goldwave Living-Recursive FlashDecode
Compares PyTorch cuDNN SDPA vs Goldwave Exact Dense vs Goldwave Living Recursive
across 5 KV regimes (including an i.i.d. Gaussian negative control, realistic
low-frequency-semantic RoPE, diverging independent GQA needles, flat-spectrum RoPE
aliasing stress test, and coherent NoPE block memory), plus a 65,536-pair bound
soundness audit.

Usage:
  python bench_synthetic.py
"""
import argparse
import math
import os
import sys
import torch
import torch.nn.functional as F
from torch.nn.attention import SDPBackend, sdpa_kernel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from goldwave_kernel import GoldwaveEngine


def apply_rope(x: torch.Tensor, base: float = 500000.0, pos_offset: int = 0) -> torch.Tensor:
    _, _, T, D = x.shape
    half = D // 2
    inv_freq = 1.0 / (base ** (torch.arange(0, half, device=x.device, dtype=torch.float32) / half))
    pos = torch.arange(pos_offset, pos_offset + T, device=x.device, dtype=torch.float32)
    freqs = torch.outer(pos, inv_freq)
    cos = freqs.cos()[None, None, :, :]
    sin = freqs.sin()[None, None, :, :]
    xf = x.float()
    x1, x2 = xf[..., :half], xf[..., half:]
    return torch.cat([x1 * cos - x2 * sin, x1 * sin + x2 * cos], dim=-1).to(x.dtype)


def make_kv_regime(regime: str, B: int, Hkv: int, N: int, D: int = 128, seed: int = 2026):
    g = torch.Generator(device="cuda").manual_seed(seed)
    Hq = Hkv * 4
    half = D // 2
    pair_idx = torch.arange(D, device="cuda", dtype=torch.float32) % half

    if regime == "1_adversarial_isotropic":
        q = torch.randn(B, Hq, 1, D, dtype=torch.float16, device="cuda", generator=g)
        k = torch.randn(B, Hkv, N, D, dtype=torch.float16, device="cuda", generator=g)
        v = torch.randn(B, Hkv, N, D, dtype=torch.float16, device="cuda", generator=g)
        return q, k, v

    if regime == "2a_llama3_rope_realistic":
        n_topics = max(1, N // 256)
        low_freq_weight = torch.exp(-(half - 1 - pair_idx) / 14.0)
        low_freq_weight = low_freq_weight / low_freq_weight.norm() * math.sqrt(D) * 1.15
        tok_noise = torch.full((D,), 0.14, device="cuda", dtype=torch.float32)
        topic_k = torch.randn(B, Hkv, n_topics, D, dtype=torch.float32, device="cuda", generator=g) * low_freq_weight
        k_base = topic_k.repeat_interleave(256, dim=2)[:, :, :N, :]
        k_base = k_base + torch.randn(B, Hkv, N, D, dtype=torch.float32, device="cuda", generator=g) * tok_noise
        needle_topic = n_topics // 3
        q_base = topic_k[:, :, needle_topic:needle_topic + 1, :].repeat_interleave(4, dim=1) * 1.75
        q_base = q_base + torch.randn(B, Hq, 1, D, dtype=torch.float32, device="cuda", generator=g) * 0.25
        k_base[:, :, :4, :] = k_base[:, :, :4, :] + topic_k[:, :, needle_topic:needle_topic + 1, :] * 1.1
        k = apply_rope(k_base.half(), base=500000.0, pos_offset=0)
        q = apply_rope(q_base.half(), base=500000.0, pos_offset=N)
        v = torch.randn(B, Hkv, N, D, dtype=torch.float16, device="cuda", generator=g)
        return q, k, v

    if regime == "2b_llama3_rope_indep_gqa":
        n_topics = max(4, N // 256)
        low_freq_weight = torch.exp(-(half - 1 - pair_idx) / 14.0)
        low_freq_weight = low_freq_weight / low_freq_weight.norm() * math.sqrt(D) * 1.15
        tok_noise = torch.full((D,), 0.14, device="cuda", dtype=torch.float32)
        topic_k = torch.randn(B, Hkv, n_topics, D, dtype=torch.float32, device="cuda", generator=g) * low_freq_weight
        k_base = topic_k.repeat_interleave(256, dim=2)[:, :, :N, :]
        k_base = k_base + torch.randn(B, Hkv, N, D, dtype=torch.float32, device="cuda", generator=g) * tok_noise
        needles = [n_topics // 5, (2 * n_topics) // 5, (3 * n_topics) // 5, (4 * n_topics) // 5]
        q_list = []
        for h in range(Hkv):
            for g_i in range(4):
                nt = needles[g_i]
                qg = topic_k[:, h:h + 1, nt:nt + 1, :] * 1.75
                qg = qg + torch.randn(B, 1, 1, D, dtype=torch.float32, device="cuda", generator=g) * 0.25
                q_list.append(qg)
        q_base = torch.cat(q_list, dim=1)
        k = apply_rope(k_base.half(), base=500000.0, pos_offset=0)
        q = apply_rope(q_base.half(), base=500000.0, pos_offset=N)
        v = torch.randn(B, Hkv, N, D, dtype=torch.float16, device="cuda", generator=g)
        return q, k, v

    if regime == "2c_llama3_rope_flat_spec":
        n_topics = max(1, N // 256)
        topic_k = torch.randn(B, Hkv, n_topics, D, dtype=torch.float32, device="cuda", generator=g) * 1.1
        k_base = topic_k.repeat_interleave(256, dim=2)[:, :, :N, :]
        k_base = k_base + torch.randn(B, Hkv, N, D, dtype=torch.float32, device="cuda", generator=g) * 0.14
        needle_topic = n_topics // 3
        q_base = topic_k[:, :, needle_topic:needle_topic + 1, :].repeat_interleave(4, dim=1) * 1.75
        q_base = q_base + torch.randn(B, Hq, 1, D, dtype=torch.float32, device="cuda", generator=g) * 0.25
        k = apply_rope(k_base.half(), base=500000.0, pos_offset=0)
        q = apply_rope(q_base.half(), base=500000.0, pos_offset=N)
        v = torch.randn(B, Hkv, N, D, dtype=torch.float16, device="cuda", generator=g)
        return q, k, v

    if regime == "3_coherent_nope_memory":
        n_topics = max(1, N // 128)
        topic_k = torch.randn(B, Hkv, n_topics, D, dtype=torch.float32, device="cuda", generator=g) * 1.15
        k_base = topic_k.repeat_interleave(128, dim=2)[:, :, :N, :]
        k_base = k_base + torch.randn(B, Hkv, N, D, dtype=torch.float32, device="cuda", generator=g) * 0.12
        needle = n_topics // 2
        q_base = topic_k[:, :, needle:needle + 1, :].repeat_interleave(4, dim=1) * 1.65
        q_base = q_base + torch.randn(B, Hq, 1, D, dtype=torch.float32, device="cuda", generator=g) * 0.20
        v = torch.randn(B, Hkv, N, D, dtype=torch.float16, device="cuda", generator=g)
        return q_base.half(), k_base.half(), v

    raise ValueError(regime)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=80)
    ap.add_argument("--eps", type=float, default=1e-3)
    ap.add_argument("--bk", type=int, default=64)
    args = ap.parse_args()

    dev = torch.cuda.get_device_name(0)
    cc = torch.cuda.get_device_capability(0)
    print(f"GPU: {dev} (compute_{cc[0]}{cc[1]}), PyTorch {torch.__version__}")

    eng = GoldwaveEngine(gqa_g=4)
    s_ev = torch.cuda.Event(enable_timing=True)
    e_ev = torch.cuda.Event(enable_timing=True)
    B, Hkv, D = 1, 8, 128
    scale = 1.0 / math.sqrt(D)

    # Pick the single fastest supported PyTorch SDPA backend (prefer cuDNN 9 FlashDecoding!)
    _q0, _k0, _v0 = make_kv_regime("1_adversarial_isotropic", B, Hkv, 1024, D)
    chosen_backend = None
    for cand in (SDPBackend.CUDNN_ATTENTION, SDPBackend.FLASH_ATTENTION, SDPBackend.EFFICIENT_ATTENTION):
        try:
            with sdpa_kernel(cand):
                _ = F.scaled_dot_product_attention(_q0, _k0, _v0, enable_gqa=True)
            chosen_backend = cand
            break
        except RuntimeError:
            continue
    assert chosen_backend is not None, "No fused PyTorch SDPA backend available."
    print(f"Baseline SDPA backend: {chosen_backend.name}")

    def run_sdpa(q, k, v):
        with sdpa_kernel(chosen_backend):
            return F.scaled_dot_product_attention(q, k, v, enable_gqa=True)

    def bench(fn, iters=args.iters, warmup=15):
        for _ in range(warmup):
            fn()
        torch.cuda.synchronize()
        s_ev.record()
        for _ in range(iters):
            fn()
        e_ev.record()
        torch.cuda.synchronize()
        return (s_ev.elapsed_time(e_ev) / iters) * 1000.0

    print("\n=== PART 1: EXACT DENSE SPLIT-K vs PyTorch SDPA (ZERO APPROXIMATION) ===")
    print(f"{'N':>7} {'Splits':>6} {'SDPA_us':>9} {'Exact_us':>9} {'Exact_GBs':>10} {'Speedup':>8} {'MaxErr':>10}")
    for N, splits in [(4096, 10), (8192, 10), (16384, 20), (32768, 20), (65536, 30), (131072, 64)]:
        q, k, v = make_kv_regime("1_adversarial_isotropic", B, Hkv, N, D)
        ref = run_sdpa(q, k, v)
        out = eng.exact_decode(q, k, v, splits=splits)
        err = (out - ref).abs().max().item()
        t_ref = bench(lambda: run_sdpa(q, k, v))
        t_ex = bench(lambda: eng.exact_decode(q, k, v, splits=splits))
        kv_gb = (2 * B * Hkv * N * D * 2) / 1e9
        print(f"{N:7d} {splits:6d} {t_ref:9.2f} {t_ex:9.2f} {kv_gb/(t_ex*1e-6):10.1f} {t_ref/t_ex:7.2f}x {err:10.2e}")

    regimes = [
        "1_adversarial_isotropic",
        "2a_llama3_rope_realistic",
        "2b_llama3_rope_indep_gqa",
        "2c_llama3_rope_flat_spec",
        "3_coherent_nope_memory",
    ]
    for N in [65536, 131072]:
        print(f"\n=== PART 2: GOLDWAVE LIVING RECURSIVE (N={N:,}, Bk={args.bk}, eps={args.eps:.0e}) ===")
        print(f"{'Regime':<25} {'SDPA':>8} {'GWv2':>8} {'Speedup':>8} {'Pruned':>8} {'CertMax':>10} {'ErrMax':>10}")
        for reg in regimes:
            q, k, v = make_kv_regime(reg, B, Hkv, N, D)
            mu, w, r = eng.build_summary(k, Bk=args.bk)
            ref = run_sdpa(q, k, v)
            out, st = eng.goldwave_decode(q, k, v, mu, w, r, Bk=args.bk, eps=args.eps, return_stats=True)
            err = (out - ref).abs().max().item()
            cert = st["cert"].max().item()
            M = st["M"]
            pr = max(0.0, 100.0 * (1.0 - (st["active_count"].float().mean().item() + st["seed_count"].float().mean().item()) / M))
            t_ref = bench(lambda: run_sdpa(q, k, v))
            t_gw = bench(lambda: eng.goldwave_decode(q, k, v, mu, w, r, Bk=args.bk, eps=args.eps))
            print(f"{reg:<25} {t_ref:7.1f}u {t_gw:7.1f}u {t_ref/t_gw:7.2f}x {pr:7.1f}% {cert:10.2e} {err:10.2e}")

    print("\n=== PART 3: MATHEMATICAL SOUNDNESS AUDIT (Verify max_{j in b} s_j <= U_b) ===")
    N_chk, Bk_chk = 16384, 32
    M_chk = N_chk // Bk_chk
    for reg in ["1_adversarial_isotropic", "2a_llama3_rope_realistic", "2c_llama3_rope_flat_spec", "3_coherent_nope_memory"]:
        q, k, v = make_kv_regime(reg, 1, Hkv, N_chk, D)
        mu, w, r = eng.build_summary(k, Bk=Bk_chk)
        _, st = eng.goldwave_decode(q, k, v, mu, w, r, Bk=Bk_chk, eps=args.eps, return_stats=True)
        logits = torch.einsum("bhgd,bhnd->bhgn", q.view(1, Hkv, 4, D).float(), k.float()) * scale
        true_max = logits.view(1, Hkv, 4, M_chk, Bk_chk).max(dim=-1).values
        n_viol = int((true_max > st["U"]).sum().item())
        slack = (st["U"] - true_max).mean().item()
        print(f"  {reg:<25}: violations={n_viol}/{true_max.numel()}  mean_slack={slack:.2f} nats")
        assert n_viol == 0, f"Bound violation detected in {reg}!"

    print("\n=== PART 4: GOLDWAVE-SKETCH 2-BIT WHT (UNCLUSTERED 128D, 4 DIVERGING GQA HEADS) ===")
    from goldwave_sketch_kernel import GoldwaveSketchEngine
    seng = GoldwaveSketchEngine(gqa_g=4)
    print(f"{'N':>7} {'SDPA_us':>9} {'Sketch_us':>10} {'Speedup':>8} {'Pruned':>8} {'ErrMax':>10}")
    for N in (32768, 65536, 131072):
        torch.manual_seed(2026)
        k = torch.randn(1, Hkv, N, D, dtype=torch.float16, device="cuda")
        v = torch.randn(1, Hkv, N, D, dtype=torch.float16, device="cuda")
        q = torch.randn(1, Hkv * 4, 1, D, dtype=torch.float16, device="cuda")
        for h in range(Hkv):
            for g_i in range(4):
                pos = torch.randint(100, N - 100, (16,), device="cuda")
                k[0, h, pos] = (q[0, h * 4 + g_i, 0].float() * 1.4).half()
        mu_h, uv_s, sig_s = seng.build_sketch(k)
        ref = run_sdpa(q, k, v)
        out, st = seng.sketch_decode(q, k, v, mu_h, uv_s, sig_s, margin=8.0, return_stats=True)
        pr = 100.0 * (1.0 - (st["active_count"].float().mean().item() + st["seed_count"].float().mean().item()) / N)
        err = (out - ref).abs().max().item()
        t_ref = bench(lambda: run_sdpa(q, k, v))
        t_sk = bench(lambda: seng.sketch_decode(q, k, v, mu_h, uv_s, sig_s, margin=8.0))
        print(f"{N:7d} {t_ref:9.1f} {t_sk:10.1f} {t_ref/t_sk:7.2f}x {pr:7.2f}% {err:10.2e}")


if __name__ == "__main__":
    main()
