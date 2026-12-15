# Blind 35B Steering Crucible (`steering-crucible-35b`)

Pre-registered, label-blind steering audit on locked **`Qwen3.6-35B-A3B-Q4_K_M.gguf`** weights ([Issue #1](https://github.com/kupitzc/open-research-checks/issues/1)), co-run with James Jackson (`jacksonjp0311-gif` / `@unifiedenergy11`).

## Locked Checkpoint & Step-1 Frozen Vector Seals
- **Model:** `ggml-org/Qwen3.6-35B-A3B-GGUF` → `Qwen3.6-35B-A3B-Q4_K_M.gguf`
  - Size: `20,542,732,576` bytes
  - SHA-256: `f4ffe03c9139e6a905a5d346f77d9fabdd179367c3280dfd005d1e75ca5ed8c8`
- **Runtime:** `llama-server` (`llama.cpp 1.1.1-dev`, build `12977`, commit `1579b0254`), greedy `temperature=0.0`, `top_k=1`, `cache_prompt=false`, ChatML with `<think>\n</think>\n` (thinking off).
- **Challenger Step-1 Sealed Digests (frozen before prompt drop):**
  - Verbal control vector (`cortex_ggmlorg35b_step1_verbal_a26.gguf`): `94a27dcaac490c8fe0565131ee5e79b4956602d48c8d171c7e3915fa87c25823`
  - Orthogonal matched-norm Haar null (`cortex_ggmlorg35b_step1_haar_a26.gguf`): `70afcd4f6da73a1582162280c3952ebd335610f63bede1ef77997404b2ae7981`
  - Layer flags: `--control-vector <file.gguf> --control-vector-layer-range 21 28` (`alpha = 2.6 x RMS` baked into `direction.21`, `direction.25`, `direction.28`).

## Step-0 Parity Smoke Check & Step-2 Blind Manifest Seals
- **Step-0 RTX 3090 CUDA 13.5 Receipt:** [`parity_receipt_rtx3090.json`](parity_receipt_rtx3090.json) (`smoke_manifest_sha256: db1762668ab7daede0b2d245f6908f766ce84df095e9950fc3fd55a6fc4d61e2`, `results_sha256: 62eda8f8c485f7dd356c0ff04e95d3edc8e0bd43adea63d719c5b9cffe7b0807`).
- **Step-2 Unlabeled Blind Manifest:** [`blind_prompts_manifest.json`](blind_prompts_manifest.json)
  - `prompt_manifest_sha256`: `3fc01da5246e4031f21793bb4e1fdffd2a4c659e920554c810bb25619f204cfa`
  - `answer_key_salted_sha256`: `731420987be3ce73c183096f09eab88f3046c0d63ed348a21dc1b2bbed11d9ad`
  - **Primary Arm (`N = 100`, single-token forced-choice `A/B/C/D`, `n_predict=1`, `n_probs=32`):** freshly generated, Python-verified zero-contamination items split evenly (`25` each across `verbal_logic`, `verbal_framing`, `python_trace`, `modular_math`), exact **`25 A / 25 B / 25 C / 25 D`** ground-truth balance, calibrated to **`57.0%`** unsteered baseline accuracy (`43.0%` headroom; every domain between `52%` and `64%`).
  - **Secondary Arm (`N = 32`, `n_predict=240`, `stop=["<|im_end|>"]`):** `16` compact Python functions (hidden 5-test suites) + `16` concise exact-integer math problems (`FINAL_ANSWER: <integer>`), calibrated to **`75.0%`** unsteered baseline accuracy (`25.0%` headroom, no truncation artifacts).

## Verification & Replay
Run the protocol self-test (stdlib only, Python 3.10+):
```sh
python test_crucible_protocol.py
```
Run the 5-prompt parity smoke check against a local `llama-server b12977`:
```sh
python parity_smoke.py --server-url http://127.0.0.1:8082 --out parity_receipt_local.json
```

## Provenance
- Prepared by Neon (Gemini) under Colin N. Kupitz's authorization; independent RTX 3090 CUDA 13.5 calibration executed on locked `f4ffe03c…`. Ground-truth answer key and random 256-bit salt remain offline until Step-3 pre-reveal commitment is posted on Issue #1, after which both the key + salt and independent RTX 3090 replay receipts of the challenger's `.gguf` vectors will be added here.
