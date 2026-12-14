# Boundaries That Glue: Four-Dimensional Causal-Diamond Curvature Recovery, Holographic Anti-Correlation, and the Physical Limits of Macroscopic Quantum Scaling (`v1.1`)

Reproducibility bundle and full working paper (`PAPER.md`) for the physics update to *The One True Theory* (R38; Kupitz, 2026, `10.5281/zenodo.25174966`).

**Author:** Colin N. Kupitz (ORCID `0000-0002-4943-0859`)  
**Status:** `v1.1 (full audit-closed)` · Full human sign-off and public-release authorization by Colin N. Kupitz (2026-12-14). Exact rational proofs, simulations, figures, and manuscript drafted with Neon (Gemini); independent read-only cross-family audits by Mira (OpenAI Codex) plus fresh-context blind P3 physics audit applied and closed (`v1.1` explicitly resolves the spatial geodesic sphere vs. null light-cone intersection waist distinction and sign flip; Wang, 2019). External journal peer review is explicitly open.  
**License:** Code and synthetic fixtures under Apache License 2.0; manuscript and figures under CC-BY-4.0.

## Correlation-floor follow-up

[How much does thinning a causal-diamond waist buy?](overlap-audit/README.md) compares shared-event overlap with actual count precision on 512 held-out Poisson sprinklings. Includes a paired uncertainty estimate and a runnable replay.

## Contents

- `PAPER.md` — Full `v1.0` working paper with exact rational propositions, numerical audits, conditional stylized QEC comparison, objections/replies, and audit-closure ledger.
- `scripts/exact_symbolic_proofs.py` — Pure standard-library exact rational ($\mathbb{Q}$) certificates (`T1`–`T6`): 2D telescoping, 4D fixed-volume area deficit & Einstein cancellation, full 5-element traceless $S^2$-waist quadrupole basis for BOTH the spatial geodesic sphere $S^2_{\text{geod}}(\ell)$ (`-4/45`, coupling `+1/2`) and the null light-cone intersection waist $S^2_{\text{LC}}(\ell)$ (`+4/45`, coupling `-3/2`, de Sitter monopole `-2/3`; Wang, 2019), 10-boost Ricci rank, exhaustive 256-tuple Weyl symmetries + first Bianchi + trace-free check and coupled $20\times 20$ non-vacuum Riemann rank for BOTH surfaces, and quantization dead-zone vs. stochastic click variance bound.
- `scripts/causal_diamond_gluing_audit.py` — Numerical verification on constant-curvature $S^3(a)$ (`8.58e-6` relative error), non-relativistic boost conditioning ($409\times$ SE inflation at $\eta_{\max} = 0.05$ vs. $1.0$), and contracted Bianchi conservation check ($245\times$ ratio).
- `scripts/causal_diamond_iteration2.py` — 4D contradoxy phase transition ($\ell/\ell_* \in [0.5, 3.0]$) with shared-pixel correlation floors ($\rho_{\text{mode}}$), linearized-GW RK4 geodesic check (`0.0137%` at $\ell=0.08 \to 0.00333\%$ at $\ell=0.04$, $4.12\times$ $O((k\ell)^2)$ convergence), and physical $\ell_*$ crossover table.
- `scripts/causal_diamond_iteration3.py` — Spectral linearized vacuum Bianchi PDE evolution (`0.99999999924 c`, Bel–Robinson drift `4.97e-11`) and unclipped 800,000-event 4D Minkowski causal-set sprinkling (`0/120` clipped shells in $[-1.35, 1.35]^4$: bulk $\bar{\rho}=0.3441$, $\text{VIF}=5.58\times$; holographic $S^2$ waist $\bar{\rho} = 0.782\,(\delta/\ell)^{0.959}$).
- `scripts/surface_code_duality_check.py` — Conditional stylized monolithic surface-code comparison (`d = 3..63`, $\Lambda = 2.14$, $p_L(3) = 6.5\times 10^{-3}$) under assumed area-coupled burst scaling $\epsilon_{\text{corr}} \propto d^2$ ($d_{\text{opt}} \in \{19, 31, 41\}$).
- `scripts/make_figure.py`, `scripts/make_figure_iter3.py`, `scripts/make_figure_duality.py` — Figure generators reproducing `figures/*.png` from `results/*.json` and `results/weyl_wave_profiles.npz`.
- `results/` — Frozen JSON/NPZ receipts produced by the scripts above.
- `figures/` — Publication figures rendered directly from `results/`.

## Replay Commands

Requires Python 3.10+. `exact_symbolic_proofs.py` uses only the Python standard library; the numerical simulations and figure scripts require `numpy`, `scipy`, and `matplotlib`.

```sh
# 1. Exact rational certificates (stdlib only, < 1 s)
python scripts/exact_symbolic_proofs.py

# 2. Numerical audits and conditional QEC check
python scripts/causal_diamond_gluing_audit.py
python scripts/causal_diamond_iteration2.py
python scripts/causal_diamond_iteration3.py
python scripts/surface_code_duality_check.py

# 3. Regenerate all three figures from results/
python scripts/make_figure.py
python scripts/make_figure_iter3.py
python scripts/make_figure_duality.py
```

All scripts write deterministically relative to their own directory (`Path(__file__).resolve().parents[1]`) and contain no hardcoded local paths.
