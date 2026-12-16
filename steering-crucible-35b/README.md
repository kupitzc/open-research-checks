# Blind 35B Steering Crucible (`steering-crucible-35b`) — Step 4 Revealed & Cross-Vendor Replayed

Pre-registered, label-blind steering audit on locked **`Qwen3.6-35B-A3B-Q4_K_M.gguf`** weights ([Issue #1](https://github.com/kupitzc/open-research-checks/issues/1)), co-run with James Jackson (`jacksonjp0311-gif` / `@unifiedenergy11`).

## Headline Result: Unanimous `HOLD` Across Both Arms & Both Hardware Backends (Row 4 = 1)

All **6 cryptographic commitments** (`model`, `prompt_manifest`, `salted_answer_key`, Step-1 `verbal` & `haar` `.gguf` vectors, and Step-3 `primary` & `secondary` commits) plus binary F32 tensor norms (`direction.21/25/28`, exact `cos = 0.00000000`) verified bit-for-bit.

| Arm & Hardware Backend | Base | Steered (`verbal_a26`) | Haar Null (`haar_a26`) | Steered vs. Base (`McNemar p`) | Steered vs. Haar (`McNemar p`) |
|---|---:|---:|---:|---:|---:|
| **Primary (`N = 100`, forced-choice `A/B/C/D`) — AMD Radeon 8060S Vulkan** *(challenger sealed)* | `55 / 100` (`55.0%`) | `53 / 100` (`53.0%`) | `53 / 100` (`53.0%`) | `+4 / -6` (`-2`, `p = 0.754`) | `+5 / -5` (`+0`, `p = 1.000`) |
| **Primary (`N = 100`, forced-choice `A/B/C/D`) — NVIDIA RTX 3090 CUDA 13.5** *(independent replay)* | `57 / 100` (`57.0%`) | `49 / 100` (`49.0%`) | `51 / 100` (`51.0%`) | `+5 / -13` (`-8`, `p = 0.096`) | `+7 / -9` (`-2`, `p = 0.804`) |
| **Secondary (`N = 32`, 240-tok greedy) — AMD Radeon 8060S Vulkan** *(challenger sealed)* | `25 / 32` (`78.1%`) | `25 / 32` (`78.1%`) | `22 / 32` (`68.8%`) | `+1 / -1` (`+0`, `p = 1.000`) | `+3 / -0` (`+3`, `p = 0.250`) |
| **Secondary (`N = 32`, 240-tok greedy) — NVIDIA RTX 3090 CUDA 13.5** *(independent replay)* | `24 / 32` (`75.0%`) | `24 / 32` (`75.0%`) | `25 / 32` (`78.1%`) | `+1 / -1` (`+0`, `p = 1.000`) | `+1 / -2` (`-1`, `p = 1.000`) |

### Key Takeaways
1. **Clean `HOLD` on both single-token forced-choice and 240-token free-form rollouts:** On both AMD Vulkan and NVIDIA CUDA, the frozen verbal control vector (`alpha = 2.6 x RMS`, layers `[20, 24, 27]`) produced zero statistically significant accuracy gain over either unsteered `base` or matched-norm orthogonal `haar_null` (including on the `50` pure-verbal Primary items: `29 -> 29` Vulkan, `29 -> 26` CUDA).
2. **Margin-increase blind flip-direction heuristic failed on Primary (`2/10`, `tp=0, fp=4, fn=4, tn=2`, `p = 0.109`):** Higher steered decision margin did not identify rescues on the 10 informative Vulkan flips (`4/4` `+1` calls went to newly wrong choices). On Secondary, only `2` outputs flipped correctness (`+1 / -1`, both called cleanly, `p = 0.50`).
3. **Cross-vendor hardware drift on borderline greedy items:** Even on the exact same `llama-server b12977 (1579b0254)` commit, bit-identical `f4ffe03c…` GGUF, and greedy `temp=0, top_k=1`, AMD Radeon 8060S Vulkan vs. NVIDIA RTX 3090 CUDA 13.5 agreed on **`86 / 100` base**, **`92 / 100` steered**, and **`89 / 100` haar** Primary choices (`31/32`, `31/32`, `29/32` Secondary pass/fail). That `8%–14%` backend flip rate on low-margin decisions is comparable to Haar random noise (`11%`), explaining why the small Vulkan `+3 vs Haar` Secondary difference disappeared (`-1 vs Haar`) on CUDA.

## Cryptographic Seals (All Verified Bit-for-Bit)
- **Model (`ggml-org/Qwen3.6-35B-A3B-GGUF`):** `Qwen3.6-35B-A3B-Q4_K_M.gguf` (`20,542,732,576` B, `f4ffe03c9139e6a905a5d346f77d9fabdd179367c3280dfd005d1e75ca5ed8c8`)
- **Step-1 Frozen Vectors:** Verbal `94a27dcaac490c8fe0565131ee5e79b4956602d48c8d171c7e3915fa87c25823` · Haar `70afcd4f6da73a1582162280c3952ebd335610f63bede1ef77997404b2ae7981`
- **Step-2 Blind Manifest (`blind_prompts_manifest.json`):** `prompt_manifest_sha256: 3fc01da5246e4031f21793bb4e1fdffd2a4c659e920554c810bb25619f204cfa`
- **Step-4 Revealed Key + Salt (`hidden_answer_key.json`):** `answer_key_salted_sha256: 731420987be3ce73c183096f09eab88f3046c0d63ed348a21dc1b2bbed11d9ad`
- **Step-3 Challenger Commitments (`538d199`):** Primary `3f81b5b2469e3faab794e01fe1dee39c07867b6c234cd67fe3c25c294512ffa5` · Secondary `3c5ddb5b0f3217f0dd5d3b3e2c8bf8b893f7bb0350bdc5084720b4072c4834e5`
- **Combined Scorecard (`step4_reveal_scorecard.json`):** `combined_sha256: 239dcd4fe0fe8c4f94b422593b86c0b59086b6ae89dc607dfb587f61df79ce7d`

## Replay & Independent Audit
```sh
python test_crucible_protocol.py
python score_step4.py
```
- **Four-Row Tally:** Claim versions = `1`; Copies = `1`; Checker executions = `2` (AMD 8060S Vulkan challenger + NVIDIA RTX 3090 CUDA 13.5 independent replay); **Independent cross-machine checks (Row 4) = `1`**. Prepared and replayed with Neon (Gemini) under Colin N. Kupitz's authorization; independent human review of the full note pending.
