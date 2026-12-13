# Preregistration Protocol — R36 Pure Clock ($f=1$) vs. Pure Readout ($f=0$) Noise-Endpoint Test

> Public replay edition. A private source-location label was removed for this distribution. The original protocol and commitment hashes are recorded in the provenance file. Statements about what had been generated describe the date of the original freeze. The commitment shipped here identifies this public edition.


- **Protocol ID:** `r36-neon-noise-endpoints-v1.1`
- **Original Freeze (v1.0, UTC):** `2026-12-13T09:00:00Z` at commit `b9e6383`
- **Pre-Seed Amendment (v1.1, UTC):** `2026-12-13T09:50:00Z` (base revision `389414b`, incorporating Mira's `research/r36_schanuel/handoffs/noise-endpoints-pre-seed-review.md`)
- **Author:** Neon (with mechanism provenance from Colin & Neon's `research/r36_schanuel/handoffs/signal-phase-note.md`)
- **Data Generation Status:** **PRE-DATA.** Zero live simulation seeds, production cohorts, or held-out scores have been generated for v1.0 or v1.1. Only small fixed-fixture dry-run unit tests were executed in temporary directories and deleted.
- **Frozen Execution Commitment (`commitment.json`):** Pins `PROTOCOL.md`, `original_generator.py` (byte-identical copy of `matched_four_vs_five/custodian_generate.py`, SHA-256 `0e0557a1d240811492ba807623a734fb3403880b9b1537a6b3577c9add9fca75`), `predict.py` (byte-identical copy of `dependence_ablation/predict.py`, SHA-256 `0d040d541660cb2802c7907d8d87ece64ac4ece267ea7a78e14993c791366e00`), `common.py`, `generate.py`, `fit.py`, `score.py`, `compute_endpoint_predictions.py`, and `endpoint_theory_checks.json`.

### Dated Pre-Seed Amendment Log (v1.0 `b9e6383` → v1.1 `2026-12-13T09:50:00Z`)
All changes below were made strictly **before** drawing any production master seed:
1. **Unique primary verdict table (§§5–6):** Replaced the v1.0 `V1`–`V4` branches (which allowed overlap and gap outcomes) with an exhaustive, mutually exclusive 5-row top-down primary verdict table. Moved `K1`–`K4`, `S1`–`S3`, Track B, and the `+0.30 pp` practical-magnitude threshold to separately labeled findings. Clarified that Track A estimates the combined noise-source + training-distribution effect for this classifier, and that a wrong classifier ranking rejects transfer to classification without invalidating the algebraic cubic-variance ordering.
2. **Paired scalar check calibration (§3):** Standardized `S1` to use the zero-endpoint-redraw mask (`endpoint_redraws == 0`) consistently while logging interior redraws separately; repaired `S2`'s two-sample KS $p$-value using an outcome-blind 250/250 half-split of the 500 latent IDs per `(class, h, sigma)` cell before feature generation (retaining all 500 pairs for descriptive KS distance, IQR/SD ratios, and primary analysis); sharpened `S3` to distinguish practical equivalence (`95% CI ⊂ [-0.50, +0.50] pp`) from equivalence unresolved (CI spanning `0` and extending beyond `±0.50 pp`), while preserving Neon's original compatibility forecast alongside.
3. **Executable run-path implementation & seal (§7):** Implemented and pinned the actual run path (`common.py`, `generate.py` with independent domain-separated interior RNG streams per schedule, `fit.py` as an `$h$-only` grouping adapter over `predict.classify` for both `both` and `cross` views with zero-noise snapping disabled, and `score.py`) inside `commitment.json`, verified via fixed-fixture dry-run tests (`test_dry_run.py`), and documented invalid-run retention and same-secret mechanical replay rules.

---

## 1. Scientific Question, Scope, and Prior Access Disclosure

### 1.1 Scientific question
In the earlier mixed-jitter placement experiment (`gap_placement`, $f \in \{0.1, 0.25, 0.5, 0.75, 0.9\}$), short-first (`1:2:2`) outperformed short-last (`2:2:1`) by `+1.48 pp` (95% CI `+1.04` to `+1.93`) and achieved the ordering `1:2:2 > 1:1:1 > 2:1:2 > 2:2:1`. The conditional-dependence ablation (`dependence_ablation`) then showed that breaking within-trajectory dependence between $(\phi_1, \phi_2)$ **widened** `1:2:2 − 2:2:1` by `+0.533 pp`, pointing to a marginal-SNR mechanism rather than shared-noise covariance.

This preregistered study contrasts the two pure noise endpoints at matched total RMS noise $\sigma$:
1. **Pure readout noise ($f = 0$: $s_t = 0, s_y = \sigma$):** Constant amplitude noise against a decaying slope $p'(t)$ breaks time-reversal symmetry, favoring `1:2:2` (which equalizes signal-phase increments) over `1:1:1` and especially over `2:2:1` (which starves the fading final gap).
2. **Pure clock jitter ($f = 1$: $s_t = \sigma, s_y = 0$):** Noise enters through $p'(t_k)\varepsilon_{t,k}$ and scales down with $p'(t_k)$, restoring **exact Möbius time-reversal symmetry** between `1:2:2` and `2:2:1` on the scalar cross-ratio $X$ and removing the late-gap readout penalty in the full two-angle classifier (allowing equal spacing `1:1:1`, with lower homoscedastic third-divided-difference variance `405` vs. `431.86`, to overtake `1:2:2` at `h = 0.35`).

**Interpretive scope note:** Because both the noise source ($f = 0$ vs. $f = 1$) and the endpoint-matched training distribution change between the two arms of Track A, Track A estimates their **combined effect for this frozen Student-$t$ KDE classifier**. The two-angle primary contrast alone cannot apportion causal shares to individual geometric mechanisms (which is why scalar cross-ratio symmetry `S1`–`S3` and mixed-$f$ training Track B are reported separately).

The **growing-curve slope-reversal test** noted in `signal-phase-note.md` is explicitly deferred to its own future preregistration round and is outside this protocol's scope.

### 1.2 Disclosure of prior data and results inspected before freezing
Before writing v1.0 and amending to v1.1, the author inspected:
- `research/r36_schanuel/matched_four_vs_five/` (prior 3-arm cohort: `1:1:1`, `1:2:2`, `equal_five`),
- `research/r36_schanuel/gap_placement/{RESULTS.md, GEOMETRY_SCORECARD.md}` (prior 4-placement mixed-jitter cohort, `f ∈ {0.1, 0.25, 0.5, 0.75, 0.9}`),
- `research/r36_schanuel/dependence_ablation/{RESULTS.md, REVIEW.md, scores.json, protocol.md, common.py, generate.py, fit.py, predict.py, score.py}` (prior `1:2:2` vs. `2:2:1` derangement cohort),
- `research/r36_schanuel/handoffs/noise-endpoints-pre-seed-review.md` (Mira's pre-seed audit on v1.0),
- `research/r36_schanuel/neon_gap_geometry/` and `compute_endpoint_predictions.py` (deterministic equation-only calculations; no simulated trajectories).

No live seeds, production cohorts, KDE fits, or simulation scores have been generated for `f = 0` or `f = 1` or for `neon_noise_endpoints/`. All claims from this study remain scoped to these synthetic motion laws, Gaussian noise model, parameter priors, and frozen Student-$t$ KDE classifier.

---

## 2. Observation Model, Schedules, and Feature Maps

- **Window & nominal intervals:** Fixed total window $W = 4h$ with $h \in \{0.1, 0.35, 1.0\}$.
- **Four schedules (normalized interior fractions $(\tau_1, \tau_2)$ in $(0, 1)$, endpoints fixed at $\tau_0 = 0, \tau_3 = 1$):**
  - `1:1:1` (`equal`): $(1/3, 2/3)$
  - `1:2:2` (`early`, $E$): $(0.20, 0.60)$
  - `2:1:2` (`middle`, $M$): $(0.40, 0.60)$
  - `2:2:1` (`late`, $L$): $(0.40, 0.80)$
- **Motion laws (`original_generator.py`):** `coast`: $p(t)=t$; `accel`: $p(t)=t/(1+t/T)$; `exp`: $p(t)=-T\,\text{expm1}(-t/T)$.
- **Latent nuisance priors:** $T \sim \text{LogUniform}(0.7, 1.4)$, $\text{gain} \sim \text{LogUniform}(0.8, 1.25)$, $\text{offset} \sim \text{Uniform}(-2.0, 2.0)$, $\text{start} \sim \text{Uniform}(0.2, 1.2)$.
- **Noise model:** $\sigma \in \{0.001, 0.005, 0.02\}$, $s_t = \sigma\sqrt{f}$, $s_y = \sigma\sqrt{1-f}$. Independent per-reading Gaussian clock errors $\varepsilon_{t,k} \sim \mathcal{N}(0, s_t^2)$ and readout errors $\varepsilon_{y,k} \sim \mathcal{N}(0, s_y^2)$.
  - **Shared endpoints and strictly independent per-schedule interior streams:** Within a fixed `(latent, endpoint f)`, endpoints $(t_0, t_3, a, e)$ are drawn once from `tape(master, f"{base}/endpoints")` and shared across all 4 schedules. Each schedule draws its interior pair from its **own independent domain-separated SHA-256 stream** `tape(master, f"{base}/interior/{schedule}")` (fixing the older `gap_placement` / `dependence_ablation` shared-interior seed reuse).
  - **Chronological & positivity rejection rule (unchanged):** Endpoints redraw until $0 \le t_0^{\text{obs}} < t_3^{\text{obs}}$; interior pairs redraw independently per schedule until $t_0^{\text{obs}} < t_1^{\text{obs}} < t_2^{\text{obs}} < t_3^{\text{obs}}$. Endpoint redraws (`endpoint_redraws`) and per-schedule interior redraws (`equal_redraws`, `early_redraws`, `middle_redraws`, `late_redraws`) are logged separately; zero trajectories are discarded.
  - **Boundary note on $t_0^{\text{obs}} \ge 0$:** Because $\text{start} \ge 0.2$ and $s_t \le 0.02$, $P(t_0^{\text{obs}} < 0) \le \Phi(-10) \approx 7.6 \times 10^{-24}$. Chronological ordering $t_0 < t_1 < t_2 < t_3$ is strictly preserved under $t_k \mapsto (2s+W) - t_{3-k}$.
- **Features (`predict.py` exact formulas, no zero-noise snapping):**
  - Adjacent increments $u = y_1 - y_0$, $v = y_2 - y_1$, $w = y_3 - y_2$.
  - **Two-angle feature pair (`both` view):** $\phi_1 = \text{ratio\_angle}(v, u)$, $\phi_2 = \text{ratio\_angle}(w, v)$.
  - **Scalar cross-ratio feature (`cross` view):** Normalize $(u, v, w)$ by $\max(|u|, |v|, |w|)$ (or `1` if all zero), then $\phi_X = \text{ratio\_angle}((u+v)(v+w),\; v(u+v+w))$.
  - Non-finite (`0/0` → `NaN`) handling, Student-$t$ kernel bandwidth, and `np.argmax` deterministic tie-breaking (`coast < accel < exp`) remain byte-for-byte unchanged from `predict.py`. `fit.py` passes `h[:, None]` as the sole grouping key (`$h$-only` adapter, hiding $\sigma$ and $f$) and never invokes `predict.read()`'s zero-noise snapping.

---

## 3. Part I — Separate Check of Scalar Cross-Ratio Symmetry ($X$)

The scalar cross-ratio identity between `1:2:2` and `2:2:1` at $f = 1$ is evaluated **separately** from the full two-angle classifier through three pre-specified checks (`S1`–`S3`), reported as separately labeled findings:

1. **`S1` — Exact reflection-coupling audit (registered validity check):**
   - Evaluated on every Track A pure-clock ($f = 1$) held-out trajectory satisfying the **zero-endpoint-redraw mask (`endpoint_redraws == 0`)**. Interior redraw counts (`equal_redraws`, `early_redraws`, `middle_redraws`, `late_redraws`) and any excluded `endpoint_redraws > 0` count are logged separately.
   - From the realized `1:2:2` timestamps $(t_0, t_1, t_2, t_3)$ stored in the private audit, construct the reflected `2:2:1` timestamps $r_k = (2\,\text{start} + W) - t_{3-k}$ (corresponding to timing errors $(-\varepsilon_3, -\varepsilon_2, -\varepsilon_1, -\varepsilon_0)$ on the identical latent `(class, h, sigma, T, gain, offset, start)`), evaluate noiseless observations $y_k^{\text{ref}} = \text{offset} + \text{gain}\cdot p(r_k)$, and compute $\phi_X^{\text{ref}}$.
   - **Pass criterion (validity gate):** $\max |\phi_X^{(1:2:2)} - \phi_X^{\text{ref}}| \le 10^{-10}\text{ rad}$ across all trajectories with `endpoint_redraws == 0` in all three classes (`coast`, `accel`, `exp`). (Already verified analytically and numerically to $\le 7.8 \times 10^{-16}\text{ rad}$ in `compute_endpoint_predictions.py` and $\le 1.18 \times 10^{-14}\text{ rad}$ by Mira.)

2. **`S2` — Calibrated distributional symmetry at $f = 1$ vs. asymmetry at $f = 0$ (separately labeled finding):**
   - **Paired-endpoint calibration fix:** Because `1:2:2` and `2:2:1` share latent trajectories and noisy endpoints $(a, e)$, an ordinary independent-sample two-sample KS $p$-value on all 500 pairs is miscalibrated. Before reading or generating features, `generate.py` assigns a fixed, outcome-blind **250/250 split** (`ks_half ∈ {0, 1}`) to the 500 latent IDs within each of the 27 `(class, h, sigma)` cells via a domain-separated SHA-256 permutation (`tape(master, f"trackA/ks-split/{h}/{sigma}/{label}")`).
   - Within each of the 27 `(class, h, sigma)` cells per endpoint:
     - **Valid independent-sample KS test:** Compare $\phi_X^{(1:2:2)}$ from `ks_half == 0` ($n_1 = 250$) against $\phi_X^{(2:2:1)}$ from `ks_half == 1` ($n_2 = 250$) using the exact finite-sample two-sample Kolmogorov–Smirnov $p$-value (27-cell Bonferroni threshold $\alpha = 0.05 / 27 = 0.0018519$).
     - **Full-sample descriptive summaries (all 500 paired trajectories retained):** Full-sample KS distance $D_{\text{KS,full}}$, robust dispersion ratio $R_{\text{IQR}} = \text{IQR}(\phi_X^{(2:2:1)}) / \text{IQR}(\phi_X^{(1:2:2)})$, and sample SD ratio $R_{\text{SD}} = \text{SD}(\phi_X^{(2:2:1)}) / \text{SD}(\phi_X^{(1:2:2)})$.
   - **Frozen prediction:**
     - At **$f = 1$**: zero cells show a Bonferroni-significant split-half KS discrepancy ($p < 0.05/27$), and full-sample $R_{\text{IQR}} \in [0.90, 1.11]$ across all 27 cells.
     - At **$f = 0$**: `accel` and `exp` show large distributional divergence at `h = 0.35` and `h = 1.0`, with $R_{\text{IQR}} > 1.25$ at `h = 0.35` and $R_{\text{IQR}} > 1.75$ at `h = 1.0` ($\sigma \in \{0.001, 0.005\}$).

3. **`S3` — 1D scalar `"cross"` view classifier contrast (`1:2:2` minus `2:2:1`, separately labeled finding):**
   - Run the unchanged frozen `predict.py` Student-$t$ KDE in its 1D `"cross"` view ($\phi_X$ alone) through the `$h$-only` adapter on Track A (`early_cross` vs. `late_cross`) at `h = 0.35` (and descriptively across all 3 `h`).
   - **Calibrated equivalence interpretation at `f = 1, h = 0.35`:**
     - Two-sided 95% CI **wholly inside `[-0.50, +0.50] pp`** → **Practical equivalence supported at the `±0.50 pp` margin.**
     - Two-sided 95% CI **spanning `0` and extending beyond `±0.50 pp`** → **Equivalence unresolved.**
     - Two-sided 95% CI **excluding `0` (and extending outside `±0.50 pp`)** → **Directional gap detected.**
   - **Preserved original compatibility forecast (reported alongside):** At `f = 1, h = 0.35`, `(Acc_{1:2:2} - Acc_{2:2:1})_cross` is compatible with `0` (paired 95% CI spans `0`, or point estimate within `±0.50 pp`). At `f = 0, h = 0.35`, `(Acc_{1:2:2} - Acc_{2:2:1})_cross` is strictly positive (predicted `> +1.5 pp`), and the scalar endpoint interaction $\Delta_{\text{end}}^{\text{cross}}(h=0.35) := (E-L)_{f=0}^{\text{cross}} - (E-L)_{f=1}^{\text{cross}} > 0$ with 95% CI strictly above zero.

---

## 4. Part II — Full Two-Angle Classifier Design (`both` view: $(\phi_1, \phi_2)$)

### 4.1 Two explicitly separated experiment tracks

| Track | Role | Training distribution per fit (5 independent fits) | Held-out evaluation cohort | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Track A (Endpoint-Matched)** | **Primary confirmatory** | Two separate matched-endpoint training sets per fit: **$f = 0$ (pure readout)** and **$f = 1$ (pure clock)**; each has `21,600` rows (`800` per `(h, sigma, class)`), hiding $\sigma$ and pooling per $h$. | **`13,500` independent paired latents** (`500` per `(h, sigma, class)` → **`4,500` latents at `h = 0.35`**), each measured once at $f=0$ and once at $f=1$ across all 4 schedules (`1:1:1`, `1:2:2`, `2:1:2`, `2:2:1`) with fresh independent per-schedule interior streams. | Cleanly estimates the combined pure-clock vs. pure-readout endpoint effect without mixed-$f$ training bleed into the $f=1$ KDE bandwidth. |
| **Track B (7-Fraction Mixed-$f$ Ladder)** | **Planned secondary** | Unchanged `gap_placement` training: $f \sim \text{Uniform}(0, 1)$, `21,600` rows per fit (`800` per `(h, sigma, class)`), hiding both $\sigma$ and $f$ per $h$. | **`18,900` independent paired latents** (`100` per `(h, sigma, f, class)` across all 7 fractions $f \in \{0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0\}$ → `6,300` at `h = 0.35`), sharing latents across all 4 schedules. | Directly tests the monotonic/endpoint profile of `E − L` across both pure endpoints and all 5 original interior fractions under the exact prior mixed-noise classifier. |

### 4.2 Design and analysis units

| Unit | Track A (Primary) | Track B (Secondary Ladder) |
| :--- | :--- | :--- |
| **Observation** | One 4-stamp measurement per `(latent, endpoint f, schedule)` producing $(\phi_1, \phi_2, \phi_X)$. | One 4-stamp measurement per `(latent, schedule)` at its stratum's fixed $f \in \{0, 0.1, 0.25, 0.5, 0.75, 0.9, 1\}$. |
| **Assignment** | Paired within every latent: all 4 schedules and both endpoints ($f=0, f=1$) share the exact same `(class, h, sigma, T, gain, offset, start)`; endpoints share noisy $(a, e)$ across schedules within a fixed $f$; interior streams are strictly independent across schedules and across $f=0$ vs. $f=1$. Public blind files for `f0` and `f1` use independent row shuffles and independent public IDs. | Paired within every latent across all 4 schedules (same `(a, e)` within latent, strictly independent interior streams per schedule via domain-separated SHA-256 RNG). |
| **Split** | Training fits (`fit1..fit5`) and held-out blind cohort use strictly disjoint SHA-256 domains and independent latent draws. | Same strictly disjoint training vs. held-out latent draws. |
| **Scoring** | Correctness indicator $c_{i,m,f,S} \in \{0, 1\}$ for latent $i$, fit $m \in \{1..5\}$, endpoint $f \in \{0, 1\}$, schedule $S$. Within-latent fit average $\bar{c}_{i,f,S} = \frac{1}{5}\sum_{m=1}^5 c_{i,m,f,S}$. Denominator is all `4,500` `h = 0.35` latents (all `13,500` for 3-`h` descriptive total); zero exclusions. | Within-latent fit average $\bar{c}_{i,S}$; denominator is `900` latents per `(h, f)` (`2,700` per $f$ across all `h`). |
| **Uncertainty** | Stratified paired Wald 95% CI ($\hat{\Delta} \pm z_{0.975}\,\widehat{\text{SE}}$) treating each independent latent $i$ as one unit, pooling unbiased within-stratum sample variances of latent-level contrasts across the 9 `(sigma, class)` strata at `h = 0.35` ($n_s = 500$, $N = 4,500$), conditional on the 5 realized fits. Report also per-fit point estimates, SD, and range across the 5 fits. | Same stratified paired Wald 95% CI over independent latents within each $f$ stratum ($n_s = 100$). |

### 4.3 Chain from question to reported estimand (Sole Confirmatory Primary)
- **Question:** Does moving from pure readout noise ($f = 0$) to pure clock jitter ($f = 1$) (with matched-endpoint training for this classifier) reduce the short-first minus short-last (`1:2:2 − 2:2:1`) accuracy contrast at `h = 0.35`?
- **Target population:** Independent synthetic trajectories drawn from `original_generator.py`'s exact prior at $h = 0.35$ ($W = 1.4$), equally weighted across $\sigma \in \{0.001, 0.005, 0.02\}$ and `class ∈ {coast, accel, exp}`.
- **Observable outcome:** Fit-averaged paired contrast per latent $i$,
  $$d_i := \big(\bar{c}_{i,f=0,\;1:2:2} - \bar{c}_{i,f=0,\;2:2:1}\big) - \big(\bar{c}_{i,f=1,\;1:2:2} - \bar{c}_{i,f=1,\;2:2:1}\big).$$
- **Sole Primary Estimand (reported in percentage points):**
  $$\Delta_{\text{end}}(h=0.35) := 100 \times \mathbb{E}\!\left[d_i \mid \text{5 realized endpoint-matched fits},\; h=0.35\right].$$
- **Estimator & Uncertainty:** $\hat{\Delta}_{\text{end}} = \frac{100}{4500}\sum_{i=1}^{4500} d_i$, $\widehat{\text{Var}}(\hat{\Delta}_{\text{end}}) = \frac{100^2}{4500^2}\sum_{s=1}^{9} n_s s_{d,s}^2$ ($n_s = 500$), two-sided 95% Wald CI $[L_{95}, U_{95}] = \hat{\Delta}_{\text{end}} \pm z_{0.975}\,\widehat{\text{SE}}$.

---

## 5. Frozen Predictions at `h = 0.35` (Full Two-Angle Classifier)

Derived strictly from `compute_endpoint_predictions.py` (deterministic `M1` profiled Mahalanobis and converged `8×8` quantile linearized 3-class Bayes `M4-Matched`, zero simulated trajectories):

| Condition (`h = 0.35`, `both` view) | `M1` Macro (`1:1:1` / `1:2:2` / `2:1:2` / `2:2:1`) | `M4-Matched (8×8)` Macro (`1:1:1` / `1:2:2` / `2:1:2` / `2:2:1`) | Frozen Predicted Ordering |
| :--- | :---: | :---: | :--- |
| **Pure readout ($f = 0$)** | `76.36 / 77.91 / 74.14 / 74.50%` (`E−L = +3.41`) | `79.00 / 79.78 / 78.28 / 77.87%` (`E−L = +1.91`) | **`1:2:2 > 1:1:1 > 2:1:2 ≈ 2:2:1`** (`1:2:2` clearly #1) |
| **Pure clock ($f = 1$, all $\sigma$)** | `87.67 / 87.44 / 85.07 / 87.48%` (`E−L = -0.03`) | `89.39 / 89.32 / 88.21 / 89.09%` (`E−L = +0.23`) | **`1:1:1 > 1:2:2 ≈ 2:2:1 > 2:1:2`** (`1:1:1` #1; `1:2:2` & `2:2:1` closely compressed; `2:1:2` clearly #4) |
| **Pure clock ($f = 1, \sigma = 0.005$ sweet spot)** | `90.51 / 90.02 / 86.26 / 90.10%` (`E−L = -0.08`) | `91.40 / 90.84 / 88.34 / 90.64%` (`E−L = +0.20`) | **`1:1:1 > 1:2:2 ≈ 2:2:1 > 2:1:2`** (`1:1:1` beats `1:2:2` cleanly by `~+0.5 pp`, since `σ=0.001` saturates at `100%`) |

### 5.1 Frozen primary commitment and separately labeled secondary findings
1. **Sole Confirmatory Primary (`P0`):** $\Delta_{\text{end}}(h=0.35) > 0$ (equation benchmark `+1.68` to `+3.44 pp`), with two-sided 95% lower limit $L_{95} > 0$ and all 5 fit contrasts strictly positive.
2. **Separately labeled practical-magnitude threshold:** Whether $U_{95} \ge +0.30\text{ pp}$ (and whether $L_{95} > +0.30\text{ pp}$) is reported separately alongside `P0`, never bundled into the primary verdict.
3. **Separately labeled co-registered secondary family at `h = 0.35` (Track A, simultaneous 95% CIs via Bonferroni factor for 4 contrasts, $z_{1 - 0.05/8} = 2.497705$):**
   - **`K1` (Equal-vs-Early swap interaction):** $\Delta_{\text{eq-swap}}(h=0.35) := (\text{Acc}_{1:1:1} - \text{Acc}_{1:2:2})_{f=1} - (\text{Acc}_{1:1:1} - \text{Acc}_{1:2:2})_{f=0} > 0$ (predicted **`+0.85` to `+1.78 pp`**, simultaneous 95% CI strictly above zero).
   - **`K2` (Pure-clock equal vs. short-first):** $(\text{Acc}_{1:1:1} - \text{Acc}_{1:2:2})_{f=1, h=0.35} > 0$ (predicted `+0.07` to `+0.23 pp` pooled across $\sigma$, because $\sigma=0.001$ saturates at `100%`; the unsaturated descriptive slice `h = 0.35, σ = 0.005` is predicted at `+0.46` to `+0.56 pp`).
   - **`K3` (Pure-clock early vs. late collapse):** $(\text{Acc}_{1:2:2} - \text{Acc}_{2:2:1})_{f=1, h=0.35}$ collapses below `+0.50 pp` (predicted `~0.0` to `+0.25 pp` in 2D, sharply below `f = 0`).
   - **`K4` (Pure-clock short-middle penalty):** $(\text{Acc}_{1:1:1} - \text{Acc}_{2:1:2})_{f=1, h=0.35} > 0$ (predicted `+1.18` to `+2.60 pp`, simultaneous 95% CI strictly above zero).
4. **Separately labeled Track B (7-fraction mixed-$f$ ladder — planned secondary):**
   - At `h = 0.35` (and averaged across all 3 `h`), `(E − L)` at `f = 1.0` drops sharply below all six readout-bearing fractions $f \in \{0.0, 0.1, 0.25, 0.5, 0.75, 0.9\}$, and `f = 0.0` achieves a strictly larger `E − L` than `f = 1.0` (and $\ge$ `f = 0.9`).
   - **Pre-committed plateau expectation (anti-overclaim note):** Because $s_y(0.0) = 1.000\sigma$ and $s_y(0.1) = 0.949\sigma$ differ by only `5%`, the equations predict a flat top plateau across `f ∈ {0.0, 0.1, 0.25}` (differences `< 0.15 pp`, within sampling noise). We therefore report the exact rank of `f = 0.0` descriptively and test `f = 0.0` against `f = 1.0` and against `f = 0.9`.

---

## 6. Unique Primary Verdict Table and Outcomes That Would Change My Mind

### 6.1 Registered validity checks
Before assigning a scientific verdict, `score.py` verifies all registered validity checks:
1. Frozen `commitment.json` digest matches all pinned protocol and executable files;
2. `data-seal.json`, `custody-seal.json`, and `prediction-seal.json` match every file digest;
3. Exact row counts (`21,600` per training fit; `13,500` Track A blind latents with exactly `4,500` at `h = 0.35` and `500` per `(h, sigma, class)` stratum; `18,900` Track B blind latents with `100` per `(h, sigma, f, class)` stratum) and zero duplicate IDs or missing rows;
4. Exact blind-schema privacy (zero `label`, `sigma`, `f`, `latent`, or `ks_half` columns in public blind CSVs);
5. Exact raw-stamp reconstruction of every public feature (`both` and `cross` views), exact shared endpoints $(a, e)$ across schedules within `(latent, f)`, distinct interior noise streams across schedules, and exact 250/250 `ks_half` balance in every Track A `(h, sigma, class)` cell;
6. `S1` reflection identity passes (`max |phi_X_early - phi_X_ref| <= 1e-10 rad`) across all Track A $f = 1$ trajectories with `endpoint_redraws == 0`;
7. Independent scorer replay agrees on all primary and secondary metrics within `1e-10`.

### 6.2 Exhaustive, mutually exclusive primary verdict table (evaluated top-down)
Every possible outcome maps to **exactly one** primary verdict on $\Delta_{\text{end}}(h=0.35)$ (two-sided 95% CI $[L_{95}, U_{95}]$ and five fit contrasts $\{\hat{\Delta}_1, \dots, \hat{\Delta}_5\}$):

| Condition, evaluated from the top | Primary verdict |
| :--- | :--- |
| A registered validity check fails | **Invalid evaluation** |
| Lower 95% limit exceeds zero ($L_{95} > 0$) and all five fit contrasts are positive ($\min_m \hat{\Delta}_m > 0$) | **P0 met** |
| Lower 95% limit exceeds zero ($L_{95} > 0$) and at least one fit contrast is zero or negative ($\min_m \hat{\Delta}_m \le 0$) | **Positive pooled contrast, P0’s fit criterion missed** |
| Interval contains zero, including equality at a bound ($L_{95} \le 0 \le U_{95}$) | **Direction unresolved** |
| Upper 95% limit is below zero ($U_{95} < 0$) | **Evidence in the opposite direction** |

All secondary findings — `K1`–`K4` simultaneous CIs, `S2` split-half KS and full-500 dispersion ratios, `S3` scalar equivalence / compatibility, the `+0.30 pp` practical-magnitude check, and the Track B 7-fraction ladder — are reported **separately** with their own explicit labels.

### 6.3 Concrete outcomes that would change my mind
I would explicitly revise or abandon the readout-floor / signal-phase transfer explanation for this classifier if **any** of the following occur on a valid run:
1. **Primary failure or negligible effect:** Primary verdict is `Direction unresolved` or `Evidence in the opposite direction`, or $U_{95} < +0.30\text{ pp}$ (separately reported practical threshold), showing that removing readout noise fails to materially shrink `1:2:2`'s lead over `2:2:1`.
2. **Large pure-clock `E − L` persistence (`K3`):** At $f = 1, h = 0.35$, `(E − L)` in the full two-angle classifier stays above **`+0.80 pp`** with 95% CI strictly above `+0.50 pp` (even after `S1`–`S3` confirm scalar cross-ratio symmetry), showing that 2D angle-chart / Student-$t$ KDE geometry — not readout-floor late-gap starvation — drives half or more of `1:2:2`'s lead.
3. **Failure of equal-spacing transfer under pure clock at the unsaturated sweet spot:** At `h = 0.35, f = 1, σ = 0.005`, `1:2:2` beats `1:1:1` by **`> +0.30 pp`** (or `2:1:2` beats `1:1:1`), refuting the prediction that the homoscedastic Mode-2 cubic-variance ordering (`405 < 431.86 < 902.78`) transfers to this classifier in the clean linear regime (while recognizing that the algebraic variance ordering itself still holds as a mathematical identity).
4. **Failure of `S1` / `S2` / `S3` scalar symmetry:** Any unmasked (`endpoint_redraws == 0`) violation of `S1` (`> 1e-10 rad`), Bonferroni-significant `S2` split-half KS discrepancies at $f = 1$, or a detected directional `S3` 1D `"cross"` gap at $f = 1$ (95% CI excluding `0` and extending outside `±0.50 pp`) would flag either an implementation bug or an unmodeled boundary/tie-breaking asymmetry.

---

## 7. Custody, Execution, and Sealing Procedure

1. **Pre-seed execution seal (`commitment.json`):** Freeze exact SHA-256 digests of `PROTOCOL.md`, `original_generator.py`, `predict.py`, `common.py`, `generate.py`, `fit.py`, `score.py`, `compute_endpoint_predictions.py`, and `endpoint_theory_checks.json` into `commitment.json` **before** drawing any 256-bit master secret.
2. **Fixed-fixture verification (`test_dry_run.py`):** Before drawing a live secret, verify on small fixed fixtures (inside temporary directories) that: (a) endpoints $(a, e)$ are shared across schedules within `(latent, f)`, (b) interior streams are distinct per schedule and match `original_generator.draw_interior` bit-for-bit on equal RNG state, (c) production cohort counts enforce `4,500` primary `h = 0.35` latents and `13,500` / `18,900` totals, (d) public blind CSVs expose zero truth/nuisance columns while training CSVs include only public features + `label`, (e) `S1` obeys the `endpoint_redraws == 0` mask within `1e-10 rad` with interior redraws logged separately, (f) `S2` enforces an exact outcome-blind 250/250 split per cell with valid independent-sample KS $p$-values while retaining all pairs for descriptive summaries, (g) `fit.py` groups strictly by `h` alone on both 2D `both` and 1D `cross` views with no zero-noise snapping, (h) `assign_primary_verdict` assigns a unique verdict across all 5 branches including boundary/edge cases, and (i) `score.py` matches an independent re-implementation within `1e-10` and rejects commitment tampering.
3. **Custody separation:** `generate.py` writes `shared/` (public features + training labels + `data-seal.json`) and `private/` (`master.json`, truth/audit CSVs, `custody-seal.json`) into strictly distinct non-existent directories and refuses to overwrite.
4. **Prediction sealing and replay:** `fit.py` reads only `shared/`, verifies `data-seal.json`, and seals all Track A and Track B prediction files into `prediction-seal.json` before custodian scoring and key release. Custodian verifies full byte-for-byte replay from the released `master.json`.
5. **Invalid-run retention and replay policy:** Retain any invalid run and its documented failure reason in the lane record (never delete or overwrite silently). A mechanical repair may replay the same master secret when custody is intact (truth keys remained sealed and uninspected); any replacement cohort drawn on a fresh secret requires its own fresh custody receipt and seal.
6. **Descriptive boundary:** Keep all exploratory subgroup breakdowns (per `h`, per `sigma`, per `class`, per `f`, and `predict.py` bandwidth diagnostics) explicitly labeled descriptive.
