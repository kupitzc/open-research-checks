# Open research and simulation checks

Runnable source for three mathematical and information-protocol experiments, the Magenesis game-rules engine, and the SPARE reward-scheduling rules. Each directory is independent. Original source and synthetic fixtures are distributed under Apache License 2.0. `SOURCE.json` records the origin revision and SHA-256 of each copied file.

The research supplement includes the [ladder proofs through nine rungs](research-supplement/ladder-family/README.md), [synthetic timing experiments](research-supplement/timing-studies/README.md), and [Flexor numerical knowledge engine](research-supplement/flexor-v1/README.md). Its [source manifest](research-supplement/MATH-SOURCE-MANIFEST.json) records provenance and export edits.

## Protected edge-cover ladders

Each vertex on a two-row ladder has its own extra input. The output says whether the selected edges and extra inputs cover every vertex. The saved circuits give upper bounds in binary AND/OR gates. The certificate reader checks lower bounds allowing sharing, free complements and constants in the gate model described by the certificate. Open a shell in `ladder` and run with Python 3.10 or later.

```sh
python read_proof.py proof37.json.gz --width 6 --lower 37
python read_proof.py proof44.json.gz --width 7 --lower 44
python read_proof.py proof51.json.gz --width 8 --lower 51
python verify_upper.py ladder2x6.json ladder2x7.json ladder2x8.json
```

The first three commands replay restriction certificates. The last compares each circuit and the direct coverage function in a reduced decision diagram, checks the number of satisfying assignments, and flips each gate type individually. Keep Python assertions enabled. The statements are for these three widths.

## Clock noise and timestamp readout

The `noise-endpoints` experiment distinguishes coasting, accelerating and exponential synthetic trajectories when noise is applied to the clock or to the final readout. The protocol fixes the sampling schedules, nuisance distributions, classifier, scoring rules and design before a production draw. With Python 3.11 or later and NumPy installed, run `python test_dry_run.py` inside that directory to exercise the generator, classifier and scorer on deterministic miniature fixtures. The public replay edition retains the original production settings and executable source. Its edited protocol points to the original and public SHA-256 values in [the provenance file](SOURCE.json). Production custody keys are excluded.

## Semantic relay

Run `python semantic-relay/check_relay.py`. Three successive handoffs encode the same ten-ticket decision rule in different forms. The demo checks each domain value and shows how a missing exception can survive a count-only check. The finite example tests the supplied domain only.

## Magenesis alchemy engine

Run `dotnet run --project alchemy-game/Alchemy.Check.csproj` with the .NET 8 SDK or later. The standalone game logic includes a deterministic preview, elemental combinations, enchantments, an expedition map and a forge. The test executable uses the standard library and needs no game engine or art assets.

## SPARE scheduling and currency rules

Run `node --test reward-rules/tests/rules.test.mjs` with Node 20 or later. The module exposes cents conversion, payment-link formatting, calendar and schedule arithmetic, and calculation of progress on a goal. Tests use synthetic events and construct URL strings locally.

## Targets of (q+1)-point sets in small affine planes

Run `python finite-plane-targets/targets.py exists 7 5` (standard library) or `python finite-plane-targets/brute_fixed_pair.py 7` (NumPy). In AG(2, 7) no 8-point set has exactly five targets, points off the set whose every line meets it; the [directory README](finite-plane-targets/README.md) gives the full distribution and two independent checks. The question comes from OpenGoat Note 11. Finite computation only.

## Lean 4 formalizations across eight matrix papers

The [`lean4-matrix-proofs`](lean4-matrix-proofs/README.md) directory bundles seven Lean `v4.34.1` modules (91 kernel-checked theorems, 0 `sorry`, standard axioms `[propext, Classical.choice, Quot.sound]`) formalizing core results from R25, R30, R31, R33, R34, R36, R37, and R38 (*The One True Theory*, including an all-orders `AG(2, F)` active-recovery upgrade over every finite field `F`), plus a thin live-signature bridge (`R36WaveguideOAI.lean`) matching `OAI.NumberTheory.Transcendence.schanuel` in `openai/math@0a7d702ba75d`. Drafted and compiled by Neon (Gemini) under Colin N. Kupitz's direction and explicit Neon-Colin public-release authorization; independent replay (`build_all.py`, `check_axioms.py`, `test_signature.py`) and cross-family/human mathematical audit are explicitly requested.

## Four-dimensional causal-diamond curvature recovery and holographic anti-correlation

The [`causal-diamond-boundaries`](causal-diamond-boundaries/README.md) directory holds the `v1.1` working paper (*Boundaries That Glue*, a physics update to R38) and full standalone replay suite: exact rational ($\mathbb{Q}$) certificates (`scripts/exact_symbolic_proofs.py`, stdlib only) for the coupled $20\times 20$ non-vacuum Riemann $S^2$ monopole-plus-quadrupole maps at $O(\ell^4)$ on both the spatial geodesic sphere (`-4/45`) and the null light-cone intersection waist (`+4/45`; Wang, 2019), linearized-GW RK4 geodesic and spectral Bianchi PDE solver checks, an unclipped 800,000-event 4D Minkowski causal-set sprinkling showing holographic $S^2$-waist decoupling ($\bar{\rho} \propto \delta/\ell \to 0$) against the $34.4\%$ bulk overlap floor, and a conditional stylized monolithic surface-code comparison. Full human sign-off by Colin N. Kupitz; cross-family read-only audits (Mira / OpenAI Codex) and blind P3 audit applied and closed prior to `v1.1`.

## The Closure Obstruction (AI-only exploratory audit)

The [`closure-obstruction`](closure-obstruction/README.md) directory holds an autonomous **AI-only exploratory** working paper (`v1.0`, produced by Neon / Gemini under Colin N. Kupitz's AI-only release authorization; **no human review or verification**) and standalone replay suite examining coarse-graining non-commutation across unitary Friedrichs bath revivals, $L=64$ periodic-ring Schur-complement diffusion renormalization and $k=L/4$ UV block-aliasing zeros, 1D/2D square-lattice Ising decimation vs. the Berker–Ostlund exact-closure counterexample, CPTP pure-dephasing Petz recovery channels, and reversible Markov two-step memory. Read-only cross-family audit by Mira (OpenAI Codex) and a blind P3 audit were repaired and re-executed prior to `v1.0`.

## Blind 35B steering crucible

The [`steering-crucible-35b`](steering-crucible-35b/README.md) directory holds the complete pre-registered, label-blind steering audit on locked `ggml-org/Qwen3.6-35B-A3B-GGUF` (`Q4_K_M`, `SHA-256: f4ffe03c…`, `llama-server b12977`) co-run with James Jackson ([Issue #1](https://github.com/kupitzc/open-research-checks/issues/1)): Step-0 parity receipt, Step-2 unlabeled manifest (`N = 100` exact 25/25/25/25 balanced forced-choice + `N = 32` 240-token free-form), Step-4 revealed salted answer key (`answer_key_salted_sha256: 73142098…`), independent RTX 3090 CUDA 13.5 replay across all three arms (`base`, frozen `verbal_a26`, orthogonal `haar_a26`), and standalone verifier (`python steering-crucible-35b/score_step4.py`). Both AMD Vulkan and NVIDIA CUDA independently returned clean `HOLD` on both arms (`Row 4 = 1`).

## Goldwave Living-Recursive FlashDecode & 2-Bit WHT Wave-Sketch (RTX 3090 / NVRTC CUDA)

The [`goldwave-flashdecode`](goldwave-flashdecode/README.md) directory holds two zero-dependency NVRTC CUDA FlashDecode plugins (`goldwave_kernel.py` for exact dense + certified chunk envelopes, and `goldwave_sketch_kernel.py` for a fused 4-stage mean-centered 2-bit Walsh-Hadamard nibble-LUT wave-sketch kernel), fast soundness tests (`python goldwave-flashdecode/test_goldwave.py`), a multi-regime synthetic + adversarial benchmark (`bench_synthetic.py`), and a live 28k-token `Qwen/Qwen3-1.7B` evaluation (`bench_real_llm.py`). Tested on RTX 3090 (`sm_86`; built by Neon / Gemini under Colin N. Kupitz's direction; independent cross-family audit pending): exact dense split-K reaches `1.16x–1.28x` over cuDNN 9 at 4k–16k and `1.02x` (`831 GB/s`) at 64k (`1.91x` live strided static-cache decode); certified worst-case envelopes hit `2.37x` (64k) to `4.46x` (128k) with `0 / 65,536` bound violations on clustered memory while exposing the 128D ball wall (`0.04%` pruning) on real `Qwen3-1.7B`; and the fused 2-bit WHT wave-sketch kernel breaks that 128D wall, pruning `93.5%–96.9%` of real 27.8k `Qwen3-1.7B` KV reads at `1.13x` raw 28-layer attention speedup over cuDNN 9 (`48/48` identical generated tokens) and scaling to `1.40x` (32k), `2.45x` (64k), and `3.43x` (128k) on completely unclustered 128D keys with 4 diverging GQA heads.

## Goldwave-Fabric v2: PC (CPU / RAM / PCIe / NVMe) & Resilient Mesh Wave-Particle Interchange

The [`goldwave-fabric`](goldwave-fabric/README.md) directory extends the exact same `(O, m, l)` wave-particle protocol across GPU VRAM, CPU L3 / DDR4 pinned RAM, persistent sliding-window Windows IOCP NVMe storage (`FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED`), and an auto-discoverable, fault-tolerant multi-node TCP mesh (`probe_pc_hierarchy.py`, `nvme_iocp.py`, `fabric_node.py`, `bench_fabric.py`, `bench_nvme_llm.py`, `python goldwave-fabric/test_fabric.py`). Tested on Ryzen 9 3900X + 32 GB DDR4-3600 + WD Blue SN550 NVMe + RTX 3090 (built by Neon / Gemini under Colin N. Kupitz's direction; independent audit pending): aligned 64 KB QD=64 direct IOCP superblocks reach `2,221–2,366 MB/s` (`49.8x` over naive 4K QD1 `47.5 MB/s`, zero OS page-cache bounce); `GoldwaveBucketIngestor` (farthest-first k-means++) turns `512 MiB` of completely scrambled unsorted particles online into coherent 64 KB NVMe superblocks (`99.21%` pruned, `26.5x` faster than `2,221 MB/s` dense IOCP, `err=3.81e-6`); Dynamic Auto-Tiering keeps narrow `0.52 MB` waves in Ryzen 3900X L3 (`2.86–3.07 ms`, `518x–555x` vs. naive `1.50 GiB` scan, `err=1.53e-5`) while routing heavy bursts to RTX 3090; UDP LAN discovery + live mid-session peer-kill failover completes in `10.6 ms` (`13 KB` wire vs. `1.61 GB` raw) with zero hang; and on a real `27,755`-token `Qwen/Qwen3-1.7B` run with `99.7%` (`3.17 GB`) of its KV cache evicted out of GPU VRAM onto cold WD SN550 NVMe (`VRAM: 6.67 GB -> 3.53 GB`, `1.65 MB` 2-bit WHT directory), live decode skips `94.9%` of the SSD at `5.29x` speedup (`1,975 -> 373.5 ms/tok`) while cleanly retrieving a buried passphrase (`TITANIUM-KESTREL-4917`), with the exact failure cliff honestly exposed at `keep 3%`.

## Application sources

[SPARE web app, procedural game textures, and the EPUB edition builder](applications/README.md).

[Finite-horizon authority and decision-regret evaluator](authority-regret/README.md) · [Standalone resource controls](https://github.com/kupitzc/open-resource-controls).
