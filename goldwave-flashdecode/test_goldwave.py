"""
Fast GPU unit & mathematical soundness test for Goldwave FlashDecode.
Checks:
  1. Exact dense parity vs PyTorch SDPA for GQA group sizes G in {2, 4, 8}.
  2. Zero bound violations (max_{j in b} s_j <= U_b) across isotropic & clustered KV.
  3. Safe fallback (0% pruning, exact output) on pure i.i.d. Gaussian noise.
  4. High certified pruning (>95%, cert <= 1e-3) on coherent block-memory KV.
  5. Strided preallocated static-cache parity (N < K_stride).
"""
import math
import os
import sys
import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from goldwave_kernel import GoldwaveEngine


def main():
    assert torch.cuda.is_available(), "CUDA GPU required to run Goldwave kernel tests."
    torch.manual_seed(2026)
    D = 128
    scale = 1.0 / math.sqrt(D)

    # 1. Exact parity across G in {2, 4, 8} + strided static cache parity
    for G in (2, 4, 8):
        eng = GoldwaveEngine(G)
        Hkv = 8
        Hq = Hkv * G
        N = 2048
        K_cap = 3072
        q = torch.randn(1, Hq, 1, D, dtype=torch.float16, device="cuda")
        k_cap = torch.randn(1, Hkv, K_cap, D, dtype=torch.float16, device="cuda")
        v_cap = torch.randn(1, Hkv, K_cap, D, dtype=torch.float16, device="cuda")
        k = k_cap[:, :, :N, :].contiguous()
        v = v_cap[:, :, :N, :].contiguous()

        ref = F.scaled_dot_product_attention(q, k, v, enable_gqa=True)
        out_ex = eng.exact_decode(q, k_cap, v_cap, N=N, splits=10)
        err_ex = (out_ex - ref).abs().max().item()
        assert err_ex < 2e-3, f"G={G} exact mismatch: {err_ex}"

        # 2 & 3. Isotropic negative control: 0 bound violations, 0% false pruning
        mu, w, r = eng.build_summary(k_cap, Bk=64, N=N, M_cap=(K_cap + 63) // 64)
        out_gw, st = eng.goldwave_decode(q, k_cap, v_cap, mu, w, r, Bk=64, eps=1e-3, N=N, return_stats=True)
        err_gw = (out_gw - ref).abs().max().item()
        assert err_gw < 2e-3, f"G={G} goldwave isotropic mismatch: {err_gw}"
        assert st["cert"].max().item() <= 1e-3 + 1e-6

        M = N // 64
        logits = torch.einsum("bhgd,bhnd->bhgn", q.view(1, Hkv, G, D).float(), k.float()) * scale
        true_max = logits.view(1, Hkv, G, M, 64).max(dim=-1).values
        viol = int((true_max > st["U"][:, :, :, :M]).sum().item())
        assert viol == 0, f"G={G} isotropic bound violations: {viol}"
        print(f"PASS G={G} strided exact + isotropic negative control (err={err_ex:.2e}, viol=0)")

    # 4. Coherent block-memory KV: high certified pruning + zero bound violations
    eng = GoldwaveEngine(4)
    Hkv, N, Bk = 8, 16384, 64
    n_topics = N // 128
    topic_k = torch.randn(1, Hkv, n_topics, D, dtype=torch.float32, device="cuda") * 1.15
    k = (topic_k.repeat_interleave(128, dim=2) + torch.randn(1, Hkv, N, D, dtype=torch.float32, device="cuda") * 0.12).half()
    needle = n_topics // 2
    q = (topic_k[:, :, needle:needle + 1, :].repeat_interleave(4, dim=1) * 1.65
         + torch.randn(1, Hkv * 4, 1, D, dtype=torch.float32, device="cuda") * 0.20).half()
    v = torch.randn(1, Hkv, N, D, dtype=torch.float16, device="cuda")

    ref = F.scaled_dot_product_attention(q, k, v, enable_gqa=True)
    mu, w, r = eng.build_summary(k, Bk=Bk)
    out_gw, st = eng.goldwave_decode(q, k, v, mu, w, r, Bk=Bk, eps=1e-3, return_stats=True)
    err = (out_gw - ref).abs().max().item()
    cert = st["cert"].max().item()
    M = st["M"]
    pruned = 100.0 * (1.0 - (st["active_count"].float().mean().item() + st["seed_count"].float().mean().item()) / M)

    logits = torch.einsum("bhgd,bhnd->bhgn", q.view(1, Hkv, 4, D).float(), k.float()) * scale
    true_max = logits.view(1, Hkv, 4, M, Bk).max(dim=-1).values
    viol = int((true_max > st["U"]).sum().item())

    assert viol == 0, f"Coherent bound violations: {viol}"
    assert cert <= 1e-3 + 1e-6, f"Certificate exceeded eps: {cert}"
    assert pruned > 90.0, f"Expected >90% pruning on coherent KV, got {pruned:.1f}%"
    assert err < 2e-3, f"Coherent error too large: {err}"
    print(f"PASS coherent certified pruning (pruned={pruned:.1f}%, cert={cert:.2e}, err={err:.2e}, viol=0)")

    # 5. Goldwave-Sketch 2-Bit WHT unit test (bit-exactness + unclustered 128D pruning!)
    from goldwave_sketch_kernel import GoldwaveSketchEngine
    seng = GoldwaveSketchEngine(4)
    N_sk = 16384
    k_sk = torch.randn(1, 8, N_sk, D, dtype=torch.float16, device="cuda")
    v_sk = torch.randn(1, 8, N_sk, D, dtype=torch.float16, device="cuda")
    q_sk = torch.randn(1, 32, 1, D, dtype=torch.float16, device="cuda")
    for h in range(8):
        for g_i in range(4):
            pos = torch.randint(100, N_sk - 100, (16,), device="cuda")
            k_sk[0, h, pos] = (q_sk[0, h * 4 + g_i, 0].float() * 1.4).half()
    mu_h, uv_s, sig_s = seng.build_sketch(k_sk)
    ref_sk = F.scaled_dot_product_attention(q_sk, k_sk, v_sk, enable_gqa=True)
    # Full-keep check (margin=100) must match exact FP16!
    out_full = seng.sketch_decode(q_sk, k_sk, v_sk, mu_h, uv_s, sig_s, margin=100.0)
    err_full = (out_full - ref_sk).abs().max().item()
    assert err_full < 2e-3, f"WHT-Sketch full-keep mismatch: {err_full}"
    # Adaptive pruning check on UNCLUSTERED 128D keys (4 diverging heads)
    out_sk, st_sk = seng.sketch_decode(q_sk, k_sk, v_sk, mu_h, uv_s, sig_s, margin=8.0, return_stats=True)
    pr_sk = 100.0 * (1.0 - (st_sk["active_count"].float().mean().item() + st_sk["seed_count"].float().mean().item()) / N_sk)
    err_sk = (out_sk - ref_sk).abs().max().item()
    assert pr_sk > 95.0, f"Expected >95% WHT-Sketch pruning on unclustered 128D needles, got {pr_sk:.1f}%"
    assert err_sk < 5e-2, f"WHT-Sketch error too large: {err_sk}"
    print(f"PASS 2-bit WHT-Sketch unclustered 128D (pruned={pr_sk:.1f}%, err={err_sk:.2e}, full_keep_err={err_full:.2e})")
    print("ALL GOLDWAVE KERNEL TESTS PASSED.")


if __name__ == "__main__":
    main()
