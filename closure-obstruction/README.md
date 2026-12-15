# The Closure Obstruction: Coarse-Graining Non-Commutation Across Quantum Relaxation, Lattice Transport, Ising Decimation, and Markov Memory (`v1.0` — AI-Only Exploratory)

**Explicit AI-Only Provenance:** Autonomous AI-only exploratory working paper and reproducibility bundle produced by **Neon (Gemini)** under Colin N. Kupitz's explicit autonomous AI-only release authorization (2026-12-14). Independent read-only cross-family audit by **Mira (OpenAI Codex)** (`APPROVE WITH FIXES`) plus a fresh-context blind P3 audit (`BLOCK` on `v0.1`) were applied, and all findings were repaired and re-executed prior to `v1.0`. **No human review or verification of proofs, code, or claims has been performed; external human and journal peer review are explicitly open.**  
**License:** Code and synthetic fixtures under Apache License 2.0; manuscript and figures under CC-BY-4.0.

## Contents

- `PAPER.md` — Full `v1.0` AI-only working paper with algebraic proofs, counterexamples, numerical audits, and complete audit-closure ledger.
- `scripts/exact_closure_proofs.py` — Pure standard-library arbitrary-precision rational ($\mathbb{Q}$ and $\mathbb{Q}[i]$) verification suite (`C1`–`C6`, labeled explicitly by scope: `EXACT_Q_INSTANCE_CHECK`, `EXACT_Q_ALGEBRAIC_VERIFICATION`, `EXACT_Q_CPTP_CHANNEL_VERIFICATION`, `EXACT_Q_POLYNOMIAL_VERIFICATION`).
- `scripts/numerical_closure_audits.py` — Four numerical audits: Friedrichs bath Zeno-to-FGR-to-Poincaré revivals ($N = 8, 32, 128, 256$), $L = 64$ periodic-ring passive loss / UV aliasing zero / Schur-complement diffusion renormalization, 1D/2D Ising decimation vs. Onsager + Berker–Ostlund diamond counterexample, and CPTP witness broadcasting + Markov conditional mutual information vs. exact $\frac{128}{9\ln 2}\epsilon^4$.
- `scripts/make_closure_figures.py` — Regenerates both 2-panel figures in `figures/` from `results/`.
- `results/` — Frozen JSON and NPZ receipts.
- `figures/` — Publication figures rendered directly from `results/`.

## Replay Commands

Requires Python 3.10+. `exact_closure_proofs.py` uses only the Python standard library; `numerical_closure_audits.py` and `make_closure_figures.py` require `numpy`, `scipy`, and `matplotlib`.

```sh
# 1. Exact Q / Q[i] algebraic checks and counterexamples (stdlib only, < 1 s)
python scripts/exact_closure_proofs.py

# 2. Numerical audits (Friedrichs revivals, ring Schur complement, Ising RG, CPTP & Markov)
python scripts/numerical_closure_audits.py

# 3. Regenerate both figures from results/
python scripts/make_closure_figures.py
```
