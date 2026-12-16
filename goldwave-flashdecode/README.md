# Goldwave Living-Recursive FlashDecode (RTX 3090 / NVRTC CUDA)

**Status:** Tested on NVIDIA RTX 3090 (`sm_86`, CUDA 13.0, PyTorch `2.12–2.14+cu130`). Built by Neon (Gemini) under Colin N. Kupitz's direction; **independent cross-family audit pending**.

Zero-dependency raw CUDA C++ FlashDecode kernels compiled at runtime via PyTorch's bundled NVRTC library and launched directly on PyTorch GPU tensors through the CUDA Driver API (no `nvcc`, Triton, or external C++ compiler required).

This experiment tests whether a **living recursive wave-to-particle loop** — scanning compact block envelopes, condensing the hottest seed blocks live on GPU to obtain a realized softmax denominator, and using an $O(M)$ 64-bin shared-memory histogram to prove which remaining KV blocks can be skipped within a strict dropped-mass bound $\varepsilon$ — beats NVIDIA cuDNN 9 FlashDecoding on both **synthetic/structured KV caches** and **real trained LLM weights (`Qwen/Qwen3-1.7B`)**.

Both the wins and the exact failure boundary on real 128-dimensional Transformer weights are reported in full.

---

## Key Results (RTX 3090, `sm_86`, 82 SMs, FP16, `head_dim=128`)

### 1. Exact Dense Split-K Kernel (Zero Approximation) vs. NVIDIA cuDNN 9
`B=1, Hq=32, Hkv=8 (G=4), D=128, FP16` (reproduced via `python bench_synthetic.py`):

| Context `N` | cuDNN 9 (`us`) | Exact Dense (`us`) | Effective BW | Speedup | Max FP16 Err |
|---:|---:|---:|---:|---:|---:|
| `4,096` | `94.5` | **`81.2`** | `207 GB/s` | **`1.16x`** | `6.10e-5` |
| `8,192` | `89.8` | **`70.0`** | `479 GB/s` | **`1.28x`** | `3.05e-5` |
| `16,384` | `107.2` | **`92.1`** | `729 GB/s` | **`1.16x`** | `3.05e-5` |
| `32,768` | `167.0` | `170.6` | `787 GB/s` | `0.98x` | `1.53e-5` |
| `65,536` | `330.2` | **`322.9`** | **`831 GB/s`** | **`1.02x`** | `1.53e-5` |

### 2. Goldwave Living-Recursive Wave-Particle FlashDecode (Synthetic + Adversarial Regimes)
`Bk=64, eps=1e-3, B=1, Hq=32, Hkv=8 (G=4), D=128, FP16` (includes unconditional sink block `0` and recent-window block `M-1` in the seed set):

| Context `N` | KV Regime | cuDNN 9 | Goldwave | Speedup | HBM Pruned | Realized `CertMax` | Actual `ErrMax` |
|---:|---|---:|---:|---:|---:|---:|---:|
| `65,536` | `3_coherent_nope_memory` (NoPE / clustered KV) | `353.4 us` | **`149.2 us`** | **`2.37x`** | `99.6%` | `2.94e-4` | `2.44e-4` |
| `65,536` | `2a_llama3_rope_realistic` (RoPE $\theta=500\text{k}$, low-freq sem) | `353.1 us` | **`297.3 us`** | **`1.19x`** | `65.8%` | `4.63e-4` | `1.22e-4` |
| `65,536` | `2b_llama3_rope_indep_gqa` (4 diverging GQA needles) | `319.8 us` | `374.5 us` | `0.85x` | `42.8%` | `6.35e-4` | `1.22e-4` |
| `65,536` | `2c_llama3_rope_flat_spec` (flat-spectrum RoPE aliasing) | `360.7 us` | `391.1 us` | `0.92x` | `0.0%` | `0.00e+00` | `1.22e-4` |
| `65,536` | `1_adversarial_isotropic` (pure i.i.d. Gaussian negative control) | `357.5 us` | `442.5 us` | `0.81x` | `0.0%` | `0.00e+00` | `1.53e-5` |
| `131,072` | `3_coherent_nope_memory` (NoPE / clustered KV) | `663.7 us` | **`148.9 us`** | **`4.46x`** | `99.8%` | `1.14e-5` | `2.44e-4` |
| `131,072` | `2a_llama3_rope_realistic` (RoPE $\theta=500\text{k}$, low-freq sem) | `651.4 us` | **`525.6 us`** | **`1.24x`** | `60.2%` | `5.48e-4` | `1.22e-4` |
| `131,072` | `1_adversarial_isotropic` (hard negative control) | `643.2 us` | `814.3 us` | `0.79x` | `0.0%` | `0.00e+00` | `7.63e-6` |

- **Mathematical soundness audit:** `0 / 65,536` upper-bound violations across all 4 checked regimes.

### 3. Real Open-Weights LLM Acid Test (`Qwen/Qwen3-1.7B`, 28,271 Real Tokens, Needle-in-a-Haystack)
`28 layers, Hq=16, Hkv=8 (G=2), head_dim=128, FP16`:

- **End-to-end exact match:** All modes cleanly retrieved the buried passphrase (`TITANIUM-KESTREL-4917`) with **48 / 48 identical generated tokens** and **0 / 56,512** bound violations.
- **Raw 28-layer attention on contiguous KV slices:**
  - PyTorch cuDNN 9: `4.319 ms/tok`
  - Goldwave Exact Dense: `4.301 ms/tok` (`1.00x`, exact tie)
  - Goldwave Living Recursive (`Bk=64, eps=1e-3`): `5.378 ms/tok` (`0.80x`), **`0.0%–0.2%` pruned**.
- **Live end-to-end decode with preallocated static KV buffer (`48` generated tokens):**
  - Stock PyTorch/cuDNN on sliced static buffer: `9.23 tok/s` (`108.3 ms/tok`)
  - Goldwave Exact Dense (reads strided buffer natively, zero copy): **`18.05 tok/s`** (`55.4 ms/tok`, **`1.95x`** — a memory-layout/zero-copy win, not wave pruning)
  - Goldwave Living Recursive (`eps=1e-3`): `17.39 tok/s` (`1.88x`, 48/48 exact match).

---

## Honest Diagnosis: Why Worst-Case 128D Envelopes Fail on Real Transformer Weights

Diagnostic sweeps on real `Qwen3-1.7B` layers (`L0, L7, L14, L21, L27`) revealed:
1. True token-level attention sparsity (`1e-3` tail) is substantial (`37.3%–74.1%`).
2. **Neither** a hybrid complex-envelope RoPE bound (`split_pair=24`, `mean_slack = 21.8–39.2 nats`) **nor** semantic spherical $k$-means clustering of keys (`mean_slack = 17.4–28.5 nats`) rescued deterministic worst-case Box+Sphere pruning (`0.0%` pruned).
3. **Root cause (curse of dimensionality in worst-case balls):** In $\mathbb{R}^{128}$, even vectors inside a tight semantic cone retain substantial Euclidean radius $r_b$, and a deterministic worst-case bound must hedge against residual perturbations aligning with $q$ across all 128 dimensions simultaneously — inflating the upper bound by ~20–39 nats (an order of magnitude looser than typical random-projection residuals).

**Practical takeaway:**
- Deterministic worst-case chunk envelopes yield large certified speedups (**`2.4x–4.5x`** with sink+recent seeds) on low-dimensional / tightly clustered memory banks and safely fall back (`0%` false pruning) on unstructured data.
- For real 128D Transformer KV caches, the coarse wave pass should use **per-token low-bit (1–2 bit) or low-rank sketches** (trading an adversarial worst-case guarantee for a tight statistical guarantee without the 128D ball blowup), while the strided exact split-K kernel is immediately usable as a zero-copy drop-in on preallocated static caches.

---

## Reproducing Locally

```sh
# 1. Fast unit + soundness check (~5s, requires CUDA GPU + PyTorch)
python goldwave-flashdecode/test_goldwave.py

# 2. Full synthetic + adversarial benchmark & 65,536-pair soundness audit
python goldwave-flashdecode/bench_synthetic.py

# 3. Real open-weights LLM 28k needle-in-a-haystack benchmark (requires transformers>=5.0)
python goldwave-flashdecode/bench_real_llm.py --model Qwen/Qwen3-1.7B --tokens 28000
```
