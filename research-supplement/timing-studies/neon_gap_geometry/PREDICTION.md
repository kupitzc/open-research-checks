# Dated Blind Prediction — R36 Short-Gap Placement (`short-gap-geometry-v1`)

- **Date (UTC):** `2026-12-13T07:50:00Z` (`2026-12-12 23:50 PST`)
- **Campaign Item:** `r36-neon-short-gap-geometry`
- **Author:** Neon (derived strictly from `custodian_generate.py` equations and local noise propagation; **zero** access to Mira's new four-placement simulation scores and **zero** simulated classifier trajectories)
- **Handoff Brief SHA-256:** `3667064c51e09eaa1641f20ee678cdd6cf224023709c71ec65d38f52a29b7cd7` (`research/r36_schanuel/handoffs/short-gap-geometry-v1.md`)
- **Supporting Derivation & Rerunnable Code:** `DERIVATION.md`, `check_geometry_math.py`, `compute_geometry_predictions.py`, `check_linearized_bayes_and_breakdown.py`, `verify.py`

---

## 1. Headline Prediction: Short-First (`1:2:2`) vs. Short-Last (`2:2:1`)

**Prediction H1 (High Confidence):** **Short-first (`1:2:2`) beats short-last (`2:2:1`)** on overall 3-class macro accuracy and on combined `accel` + `exp` separation across the 45-cell mixed-jitter benchmark ($W = 4h$, $h \in \{0.1, 0.35, 1.0\}$, $\sigma \in \{0.001, 0.005, 0.02\}$, $f \in \{0.1, 0.25, 0.5, 0.75, 0.9\}$).

- **Quantitative equation-based margin (`1:2:2` minus `2:2:1`):**
  - Primary support-profiled Mahalanobis proxy (`M1`): **`+1.89 pp`** Macro (`78.82%` vs `76.93%`), **`+2.81 pp`** `accel`/`exp` pair (`71.01%` vs `68.20%`), **`+4.98 pp`** unbounded `accel`/`exp` pair (`69.99%` vs `65.01%`), **`2.65×`** higher mean `exp` cross-ratio SNR (`4.83` vs `1.82`).
  - Converged linearized 3-class Bayes (`M4-Known` / `M4-Pooled` hidden $\sigma, f$): **`+0.72 pp`** Known Macro (`82.42%` vs `81.70%`), **`+0.79 pp`** Pooled Macro (`80.10%` vs `79.31%`), and **`+1.04 pp`** Pooled `(accel + exp)/2` mean recall (`72.30%` vs `71.26%`).
- **Physical reason in one sentence:** At pure clock jitter ($f = 1$), `1:2:2` and `2:2:1` have **strictly identical** cross-ratio distributions by Möbius time-reversal symmetry; however, because $p'(t)$ decays along $[s, s+W]$ for both `accel` and `exp`, **any** non-zero readout noise ($f < 1$) breaks that symmetry sharply in favor of placing the short gap early (`1:2:2`, where slope is largest) rather than late (`2:2:1`, which starves the fading final gap and multiplies readout noise SD on $\log X$ by up to $4.10\times$).

---

## 2. Full Four-Schedule Ordering Prediction

**Prediction H2 (Overall 45-Cell Benchmark):**
$$\mathbf{1:2:2 \;>\; 1:1:1 \;>\; 2:1:2 \;>\; 2:2:1}$$

| Metric (45-cell average) | `1:2:2` | `1:1:1` | `2:1:2` | `2:2:1` | Ordering |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `M1` Profiled Mahalanobis Macro | **78.82%** | 78.10% | 77.23% | 76.93% | `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1` |
| `M1` Profiled Mahalanobis `accel`/`exp` pair | **71.01%** | 69.82% | 68.36% | 68.20% | `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1` |
| `M4-Known` Linearized Bayes Macro | **82.42%** | 82.29% | 82.12% | 81.70% | `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1` |
| `M4-Pooled` Hidden-$(\sigma, f)$ Bayes Macro | **80.10%** | 79.98% | 79.91% | 79.31% | `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1` |
| `M4-Pooled` `(accel + exp)/2` mean recall | **72.30%** | 72.01% | 71.79% | 71.26% | `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1` |

**Honest confidence tiers on pairwise gaps:**
- **`1:2:2 > 2:2:1` (High confidence):** Survives every metric (`M1`, `M2`, `M3`, `M4-Known`, `M4-Pooled`) and every $(\sigma, f)$ slice.
- **`1:2:2 > 2:1:2` on `accel`/`exp` separation (High confidence):** Survives every metric (`+2.65 pp` in `M1`, `+0.51 pp` in `M4-Pooled` `(A+E)/2`), driven by `2:1:2`'s $2.09\times$ homoscedastic third-derivative variance (`902.78` vs `431.86`).
- **`1:2:2` vs. `1:1:1` (Regime-conditional; narrow margin overall):** Clearly **`1:2:2 > 1:1:1`** at `h = 0.35` and `h = 1.0` (`+0.53 pp` and `+0.36 pp` in `M4-Pooled`; `+1.34 pp` and `+1.02 pp` in `M1`), while **`1:1:1 > 1:2:2` at `h = 0.1`** (`+0.56 pp` in `M4-Pooled`). Overall 45-cell margin is narrow (`+0.12 pp` in `M4-Pooled`, `+0.72 pp` in `M1`), so a narrow `1:2:2` win or statistical tie with `1:1:1` on overall Macro is fully consistent with the equations (see Reversal Condition R2).
- **`2:1:2` vs. `2:2:1` (Regime- and class-dependent; `2:1:2` favored overall on Macro):** `2:1:2` beats `2:2:1` clearly at `h = 1.0` (long tail gap `0.4W` avoids tail collapse) and at `h = 0.1` (`2:1:2` wins `coast` via optimal 2nd-derivative quadratic sagitta `Var(a2) = 17.36`). At `h = 0.35`, pure local curvature (`M1`) prefers `2:2:1` (`+0.87 pp`), whereas 3-class Bayes (`M4-Known`/`M4-Pooled`) slightly favors `2:1:2` (`+0.25`/`+0.27 pp`) via `accel` arc compression.

---

## 3. Predictions Broken Down by Motion Class, Time (`h`), and Noise (`sigma`, `f`)

### 3.1 By motion class
1. **`exp` recall:** **`1:2:2` is #1 overall** (`M4-Pooled`: `69.50%` vs `1:1:1` `68.35%`, `2:2:1` `67.16%`, `2:1:2` `66.95%`; `M1`: `72.28%` vs `70.88%` / `69.15%` / `69.00%`). `1:2:2` beats `2:2:1` by **`+1.1` to `+2.4 pp`** overall (largest at `h = 0.35`: `+4.37 pp` in `M4-Pooled`). `2:2:1` beats `2:1:2` on `exp` recall at `h = 0.35` and $\sigma = 0.001$, flipping to `2:1:2 > 2:2:1` at `h = 1.0`.
2. **`accel` recall:**
   - **Under known-$\sigma$ (`M1`, `M4-Known`):** `1:2:2` decisively beats `2:2:1` (`+2.50 pp` in `M1`, `+0.97 pp` overall / `+2.30 pp` at `h=0.35` / `+1.29 pp` at `h=1.0` in `M4-Known`).
   - **Under pooled-$\sigma$ (`M4-Pooled` / `predict.py`):** Watch for a **classifier-induced recall-balance trade-off**: `2:1:2` compresses `accel`'s arc length by $1.6\times$–$3.1\times$ relative to `exp` (giving `accel` higher prior density per unit length and a narrower KDE width), which can boost `2:1:2`'s raw `accel` recall (`76.62%` in `M4-Pooled` vs `1:1:1` `75.66%`, `2:2:1` `75.35%`, `1:2:2` `75.09%`) purely by stealing `exp` territory (`2:1:2` drops to #4 on `exp` recall!). Even under pooled-$\sigma$, **`1:2:2` beats `2:2:1` on `accel` recall at `h = 1.0` (`94.42%` vs `93.45%`) and at $\sigma = 0.001$ (`77.9%` vs `76.2%`)**, and beats all schedules on combined `(accel + exp)/2` recall!
3. **`coast` recall:**
   - At `h = 0.35` and `h = 1.0`: **near-100% ceiling tie** across all four schedules.
   - At `h = 0.1`: **`2:1:2 > 1:1:1 > 1:2:2 >= 2:2:1`** (`M4-Pooled`: `88.53% > 87.81% > 87.09% > 86.21%`), matching the exact rational 2nd-derivative OLS variance ordering (`17.36 < 20.25 < 23.16 = 23.16`).

### 3.2 By nominal interval `h` (`W = 4h`)
| `h` (`W`) | Predicted Macro Ordering | `1:2:2` vs `2:2:1` Prediction | Mechanism |
| :--- | :--- | :--- | :--- |
| **`0.1` (`0.4`)** | **`2:1:2 >= 1:1:1 > 1:2:2 ≈ 2:2:1`** | **Effective tie** (`+0.10 pp` Pooled Macro, `+0.15 pp` `M1` A/E) | `accel` vs `exp` is noise-swamped (`O(W^2)` gap); `coast` (2nd derivative) dominates macro score, favoring `2:1:2` then `1:1:1`. |
| **`0.35` (`1.4`)** | **`1:2:2 > 1:1:1 > 2:1:2 ≈ 2:2:1`** | **Strong `1:2:2` win** (`+1.41 pp` Pooled Macro, `+4.69 pp` `M1` A/E, `+3.3 pp` at $\sigma=0.001$) | Prime regime: `coast` at 100%, linearization clean (`RelGapSD <= 0.15` for `1:2:2` at $\sigma \le 0.005$), `1:2:2` equalizes signal increments `(32%, 43%, 25%)`. |
| **`1.0` (`4.0`)** | **`1:2:2 > 1:1:1 > 2:1:2 > 2:2:1`** | **Clear `1:2:2` win** (`+0.85 pp` Pooled Macro overall; **`+2.41 pp`** at $\sigma=0.005$; `+3.59 pp` `M1` A/E) | Severe tail decay crushes `2:2:1`'s `0.2W` final gap (`2.3%` signal share; `ExpRelSD = 0.80–4.28`); `1:2:2` and `2:1:2` protect gap 3 (`0.4W`), while `1:2:2` avoids `2:1:2`'s narrow middle pivot. |

### 3.3 By noise level `sigma`
- **`sigma = 0.001` (clean linear regime):** **`1:2:2 > 1:1:1 > 2:1:2 ≈ 2:2:1`** (`M4-Pooled`: `89.76% > 89.50% > 89.00% > 88.91%`; `M1`: `88.16% > 87.53% > 2:2:1 86.46% > 2:1:2 86.00%`). `h = 1.0` saturates near 100%, so `h = 0.35` drives the separation; `1:2:2` beats `2:2:1` by `+0.85 pp` Pooled Macro (`+1.70 pp` `M1`).
- **`sigma = 0.005` (sweet spot for `h = 0.35` and `h = 1.0`):** **`1:2:2 > 2:1:2 ≈ 1:1:1 > 2:2:1`** (`M4-Pooled`: `80.67% > 80.47% ≈ 80.45% > 79.67%`; `M1`: `79.37% > 78.51% > 77.64% > 76.93%`). Largest clean `1:2:2 > 2:2:1` advantage (`+1.00 pp` Pooled Macro, `+2.44 pp` `M1` Macro, `+3.62 pp` `M1` A/E).
- **`sigma = 0.02` (breakdown regime — low confidence on exact 1st/2nd/3rd ordering!):** Linearization breaks down severely at `h = 0.1` and `h = 1.0`. `M4-Pooled` compresses `2:1:2` (`70.27%`), `1:1:1` (`70.00%`), `1:2:2` (`69.85%`) within `0.42 pp` while still keeping **`2:2:1` dead last (`69.34%`)**; `M1` predicts `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1`. **Prediction:** `2:2:1` remains worst (or near-worst) at $\sigma = 0.02$, while `1:2:2`, `1:1:1`, and `2:1:2` bunch closely together.

### 3.4 By clock-noise fraction `f`
- **`1:2:2 > 2:2:1` holds across ALL five benchmark values $f \in \{0.1, 0.25, 0.5, 0.75, 0.9\}$**, with the margin **widest at readout-dominated $f = 0.1$** (`+0.92 pp` Pooled Macro, `+3.04 pp` `M1` A/E) and **narrowing monotonically toward $f = 0.9$** (`+0.66 pp` Pooled Macro, `+2.26 pp` `M1` A/E).
- **No reversal occurs within $f \le 0.9$:** At $h = 0.35$ and $h = 1.0$, the decaying slope keeps the late reading readout-dominated even at $f = 0.9$; exact $f$-sweeps show `1:1:1` only overtakes `1:2:2` on `accel`/`exp` at $f \gtrsim 0.99$ (for $h = 0.35$) and `2:2:1` only reaches parity with `1:2:2` at literal pure clock jitter $f \approx 0.999$–$1.000$. (On Pooled Macro averaged with `h = 0.1`, `1:1:1` and `2:1:2` pull virtually even with `1:2:2` by $f = 0.9$: `81.75% / 81.72% / 81.69%`, all clearly ahead of `2:2:1` at `81.03%`.)

---

## 4. Concrete Conditions That Could Reverse These Predictions

If Mira's blind run disagrees with any piece above, the equations identify five specific, diagnosable failure modes:

1. **R1 — Pure clock jitter ($f \to 1$, outside the mixed grid):** If a test evaluates $f \ge 0.99$, readout asymmetry disappears; `1:2:2` and `2:2:1` tie on the cross-ratio $X$, and **`1:1:1` takes #1** at $h = 0.1, 0.35$ (because `405 < 431.86`).
2. **R2 — `predict.py` global winsorized KDE kernel-width distortion (could flip `1:1:1` ahead of `1:2:2` overall!):** `predict.py` fits one global 5%–95% winsorized $2\times 2$ covariance per `(h, class)` pooling all $\sigma$. Because `1:1:1` maps `exp` onto an exact straight line (`sagitta = 0`) and has smaller total pooled minor-axis spread at `h = 1.0` (`0.0777` vs `1:2:2`'s `0.0997 rad`, `28%` wider KDE kernel for `1:2:2`), `predict.py` can penalize `1:2:2` relative to `1:1:1` more than exact Bayes does. Because `M4-Pooled` already gives `1:2:2` only a `+0.12 pp` Macro lead over `1:1:1` overall, **this could flip `1:1:1` slightly ahead of `1:2:2` on overall Macro** (especially if `h = 0.1` weighs heavily), while `1:2:2 > 2:2:1` should still hold comfortably.
3. **R3 — Nonlinear negative-gap rescue for `2:2:1` in the breakdown cell (`h = 1.0, sigma = 0.02`):** In `2:2:1` at `h = 1.0, sigma = 0.02`, `29%–35%` of `exp` traces suffer $w \le 0$ ($\phi_2 < 0$), leaving the linear approximation completely invalid. If negative $\phi_2$ acts as a non-Gaussian separator that the Student-$t$ KDE reliably maps to `exp`, `2:2:1` could outperform our linearized prediction specifically at `h = 1.0, sigma = 0.02` (not at `h = 0.35` or `h = 1.0, sigma = 0.005`, where $P_{\text{flip}}$ is small for `1:2:2` and `1:1:1`).
4. **R4 — Single-class `accel` recall vs. balanced `(accel + exp)/2` separation:** If ranked purely on raw `accel` recall under pooled-$\sigma$ `predict.py`, `2:1:2`'s narrow pooled `accel` covariance (`bw = 0.0108–0.0155 rad`, smallest of all four schedules) and $1.6\times$–$3.1\times$ arc compression can push `2:1:2` to #1 on raw `accel` recall solely by shifting the boundary into `exp` (at the cost of #4 `exp` recall). Any reversal of `1:2:2 > 2:1:2` on `accel` recall alone must be checked against `exp` recall!
5. **R5 — Finite-sample Monte Carlo variance on tight margins:** On `13,500` paired traces (`4,500` per $h$), paired McNemar SEs are `~0.15–0.30 pp` overall and `~0.4–0.8 pp` per $h$ slice, which can flip sub-`0.3 pp` margins (`1:2:2` vs `1:1:1` overall in `M4-Pooled`, or `2:1:2` vs `2:2:1` at `h = 0.35`), though not the `1:2:2 > 2:2:1` gap at `h = 0.35` and `h = 1.0, sigma = 0.005`.

---

## 5. Falsification Scorecard (Pre-Committed Checkpoints for Reveal)

Before opening Mira's blind placement scores, we freeze six concrete checkpoints to score honestly on reveal:
- **C1 (Core):** Overall 45-cell Macro accuracy: `1:2:2 > 2:2:1`.
- **C2 (Core):** Overall 45-cell combined `(accel + exp)/2` mean recall: `1:2:2 > 2:2:1` and `1:2:2 > 2:1:2`.
- **C3 (Prime linear regime):** At `h = 0.35` (`sigma = 0.001, 0.005`) and `h = 1.0` (`sigma = 0.005`): `1:2:2 > 1:1:1` and `1:2:2 > 2:2:1` on both Macro and `(accel + exp)/2`.
- **C4 (Tail collapse vs. middle pivot):** At `h = 1.0`, `2:1:2 > 2:2:1` on Macro and `(accel + exp)/2`.
- **C5 (Second-derivative `coast` flip):** At `h = 0.1`, `2:1:2 > 1:1:1 > 1:2:2` on `coast` recall (while `1:2:2` vs `2:2:1` is near-tied on `accel`/`exp`).
- **C6 (Monotonic $f$-dependence):** The `1:2:2 - 2:2:1` advantage is larger at low $f$ (`0.1, 0.25`) than at high $f$ (`0.9`), while remaining positive at `f = 0.9`.
