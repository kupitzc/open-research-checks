# Goldwave Living-Recursive FlashDecode & 2-Bit WHT Wave-Sketch (RTX 3090 / NVRTC CUDA)

**Status:** Tested on NVIDIA RTX 3090 (`sm_86`, CUDA 13.0, PyTorch `2.12–2.14+cu130`). Built by Neon (Gemini) under Colin N. Kupitz's direction; **independent cross-family audit pending**.

Zero-dependency raw CUDA C++ FlashDecode kernels compiled at runtime via PyTorch's bundled NVRTC library and launched directly on PyTorch GPU tensors through the CUDA Driver API (no `nvcc`, Triton, or external C++ compiler required).

This folder documents a complete two-stage GPU experiment on living wave-to-particle recursion:
1. **[`goldwave_kernel.py`](goldwave_kernel.py) (Exact Dense + Certified Worst-Case Chunk Envelopes):**
   Tests deterministic Box+Sphere chunk envelopes with an on-GPU live seed-condensation + $O(M)$ 64-bin SRAM histogram guaranteeing dropped softmax mass $\le \varepsilon$. Wins **`2.37x–4.46x`** on clustered / NoPE memory with `0 / 65,536` bound violations — and **honestly exposes the 128D worst-case geometric-ball wall (`0.04%` pruning)** on real trained `Qwen/Qwen3-1.7B` weights.
2. **[`goldwave_sketch_kernel.py`](goldwave_sketch_kernel.py) (Fused 2-Bit Mean-Centered Walsh-Hadamard Wave-Sketch):**
   Replaces worst-case 128D chunk balls with a **per-token 2-bit Lloyd-Max Walsh-Hadamard (WHT) wave sketch** on mean-centered keys ($K_t - \bar{\mu}_K$, exact softmax invariance!), decomposed linearly into two 1-bit binary vectors (`34 B/tok` vs `512 B/tok` FP16 K+V = **15.1× smaller HBM scan**), scanned via a 2 KB/head 4-bit nibble lookup table in shared memory, followed by live seed condensation and a **fused SRAM filter + Split-K particle refinement pass** (zero global atomics).
   **Result:** Breaks the 128D wall — achieves **`r = 0.9394`** correlation across all 28 real `Qwen3-1.7B` layers, **beats NVIDIA cuDNN 9 even at 27.8k real tokens (`3.67 ms` vs `4.16 ms`, `1.13x`, `93.5%–96.9%` pruned, `48/48` identical generated tokens)**, and scales to **`1.40x` (32k), `2.45x` (64k), and `3.43x` (128k)** over cuDNN 9 on completely unclustered 128D keys with 4 diverging GQA heads!

---

## Key Results (RTX 3090, `sm_86`, 82 SMs, FP16, `head_dim=128`)

### 1. Exact Dense Split-K Kernel (Zero Approximation) vs. NVIDIA cuDNN 9
`B=1, Hq=32, Hkv=8 (G=4), D=128, FP16` (`python bench_synthetic.py`):

| Context `N` | cuDNN 9 (`us`) | Exact Dense (`us`) | Effective BW | Speedup | Max FP16 Err |
|---:|---:|---:|---:|---:|---:|
| `4,096` | `94.5` | **`81.2`** | `207 GB/s` | **`1.16x`** | `6.10e-5` |
| `8,192` | `89.8` | **`70.0`** | `479 GB/s` | **`1.28x`** | `3.05e-5` |
| `16,384` | `107.2` | **`92.1`** | `729 GB/s` | **`1.16x`** | `3.05e-5` |
| `32,768` | `167.0` | `170.6` | `787 GB/s` | `0.98x` | `1.53e-5` |
| `65,536` | `330.2` | **`322.9`** | **`831 GB/s`** | **`1.02x`** | `1.53e-5` |

### 2. Goldwave-Sketch 2-Bit WHT (Fused 4-Stage) on Completely Unclustered 128D Keys (4 Diverging GQA Heads)
`B=1, Hq=32, Hkv=8 (G=4), D=128, FP16, margin=8.0` — 16 scattered needle tokens per head at random positions (zero block clustering):

| Context `N` | cuDNN 9 (`us`) | Goldwave-Sketch (`us`) | Speedup | HBM Pruned | Max FP16 Err |
|---:|---:|---:|---:|---:|---:|
| `32,768` | `173.2` | **`123.7`** | **`1.40x`** | `99.66%` | `6.35e-3` |
| `65,536` | `331.5` | **`135.1`** | **`2.45x`** | `99.83%` | `1.07e-2` |
| `131,072` | `651.3` | **`190.1`** | **`3.43x`** | `99.91%` | `5.42e-2` |

### 3. Real Open-Weights LLM Evaluation (`Qwen/Qwen3-1.7B`, 27,755 Real Tokens, Needle-in-a-Haystack)
`28 layers, Hq=16, Hkv=8 (G=2), head_dim=128, FP16` (`python bench_real_llm.py --tokens 28000`, `sketch_build=18.7 ms` once post-prefill, O(1) 1-warp incremental updates on decode):

| Mode | Raw 28-Layer Attn (Contiguous KV) | Speedup vs cuDNN 9 | KV Pruned | Rel Err (mean / max) | Live Static-Cache Gen (48 tok) | Token Match & Needle |
|---|---:|---:|---:|---:|---:|---|
| **PyTorch cuDNN 9** | `4.155 ms/tok` | `1.00x` | `0.0%` | baseline | `10.17 tok/s` | `48/48` (`TITANIUM-KESTREL-4917`) |
| **Exact Dense (`goldwave_kernel.py`)** | **`4.121 ms/tok`** | **`1.01x`** | `0.0%` | `max=7.99e-4` (1 FP16 ULP) | **`19.46 tok/s`** (`1.91x`*) | **`48/48`** (`TITANIUM-KESTREL-4917`) |
| **Certified Chunk Envelopes (128D ball)** | `5.219 ms/tok` | `0.80x` | `0.04%` | `max=7.99e-4` | `16.71 tok/s` (`1.64x`*) | `48/48` (`TITANIUM-KESTREL-4917`) |
| **WHT-Sketch 2-Bit (`m=8.0`)** | **`3.717 ms/tok`** | **`1.12x`** | **`96.9%`** | `0.1077 / 0.2351` | `17.40 tok/s` (`1.71x`*) | **`48/48`** (`TITANIUM-KESTREL-4917`) |
| **WHT-Sketch 2-Bit (`m=9.5`)** | **`3.668 ms/tok`** | **`1.13x`** | **`93.5%`** | `0.0590 / 0.1251` | `15.81 tok/s` (`1.56x`*) | **`48/48`** (`TITANIUM-KESTREL-4917`) |
| **WHT-Sketch 2-Bit (`m=11.0`)** | **`3.690 ms/tok`** | **`1.13x`** | **`86.8%`** | `0.0264 / 0.0604` | `17.16 tok/s` (`1.69x`*) | **`48/48`** (`TITANIUM-KESTREL-4917`) |

*\*Live static-cache generation speedup over stock PyTorch (`1.6x–1.9x`) is primarily a zero-copy strided-buffer win (PyTorch's cuDNN wrapper copies sliced non-contiguous static caches per decode step), while the **raw contiguous 28-layer attention column (`1.12x–1.13x` at 27.8k)** is a true apples-to-apples HBM-pruning speedup that grows with context length (`2.45x` at 64k, `3.43x` at 128k).*

### 4. Certified Worst-Case Envelopes on Synthetic + Adversarial Regimes (`Bk=64, eps=1e-3, G=4`)
Includes unconditional sink block `0` and recent-window block `M-1` in the seed set:

| Context `N` | KV Regime | cuDNN 9 | Certified Env | Speedup | HBM Pruned | Realized `CertMax` | Actual `ErrMax` |
|---:|---|---:|---:|---:|---:|---:|---:|
| `65,536` | `3_coherent_nope_memory` (clustered KV) | `353.4 us` | **`149.2 us`** | **`2.37x`** | `99.6%` | `2.94e-4` | `2.44e-4` |
| `65,536` | `2a_llama3_rope_realistic` (RoPE $\theta=500\text{k}$, low-freq sem) | `353.1 us` | **`297.3 us`** | **`1.19x`** | `65.8%` | `4.63e-4` | `1.22e-4` |
| `65,536` | `1_adversarial_isotropic` (pure i.i.d. Gaussian negative control) | `357.5 us` | `442.5 us` | `0.81x` | `0.0%` | `0.00e+00` | `1.53e-5` |
| `131,072` | `3_coherent_nope_memory` (clustered KV) | `663.7 us` | **`148.9 us`** | **`4.46x`** | `99.8%` | `1.14e-5` | `2.44e-4` |
| `131,072` | `2a_llama3_rope_realistic` (RoPE $\theta=500\text{k}$, low-freq sem) | `651.4 us` | **`525.6 us`** | **`1.24x`** | `60.2%` | `5.48e-4` | `1.22e-4` |
| `131,072` | `1_adversarial_isotropic` (hard negative control) | `643.2 us` | `814.3 us` | `0.79x` | `0.0%` | `0.00e+00` | `7.63e-6` |

- **Mathematical soundness audit (certified envelopes):** `0 / 65,536` upper-bound violations across all 4 checked regimes.

---

## Known Limitations & Open Audit Items
- **Statistical vs. deterministic guarantee:** `goldwave_kernel.py` gives an exact worst-case bound (`--use_fast_math` with conservative empirical ULP margins; an IEEE-rounded variant is needed for a formal floating-point proof), whereas `goldwave_sketch_kernel.py` trades worst-case guarantees for high-accuracy statistical wave selection (`r = 0.9394` on real Qwen3-1.7B, `48/48` exact match at `96.9%` pruning).
- **Scope:** Tested at `B=1`, `head_dim=128`, `FP16` on RTX 3090 (`sm_86`). Extending to batched decode, `BF16`/quantized caches, and PagedAttention is open work.

---

## Reproducing Locally

```sh
# 1. Fast unit & soundness suite (~5s, CUDA GPU + PyTorch)
python goldwave-flashdecode/test_goldwave.py

# 2. Full synthetic + adversarial + 2-bit WHT unclustered 128D benchmark
python goldwave-flashdecode/bench_synthetic.py

# 3. Real open-weights LLM 28k needle-in-a-haystack benchmark (requires transformers>=5.0)
python goldwave-flashdecode/bench_real_llm.py --model Qwen/Qwen3-1.7B --tokens 28000
```
