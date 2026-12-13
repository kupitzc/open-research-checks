# Preregistered Protocol: Matched Four-Stamp vs. Five-Stamp Fixed-Window Comparison ($W = 4h$)

**Campaign Item:** `r36-fixed-window-four-v-five` (`R36·T4`)  
**Scope:** Private confirmatory study under `research/r36_schanuel/matched_four_vs_five/`  
**Date:** 2026-12-13 (UTC)

## 1. Objective and Primary Contrast

On fresh, shared latent trajectories at fixed observation window $W = 4h$ ($h \in \{0.1, 0.35, 1.0\}$), compare three schedules that share the **exact same latent parameters** $(T, \text{gain}, \text{offset}, \text{start}, \sigma, f)$ and the **exact same noisy first and last readings** $(t_0, a)$ and $(t_{\text{end}}, e)$:

1. **`equal_four`**: nominal times $s + \{0, \tfrac{1}{3}, \tfrac{2}{3}, 1\} W$ (2 interior readings, 2 gap ratios).
2. **`tuned_122_four`**: nominal times $s + \{0, \tfrac{1}{5}, \tfrac{3}{5}, 1\} W$ (2 interior readings, 2 gap ratios; frozen from Neon's prior training-CV round).
3. **`equal_five`**: nominal times $s + \{0, \tfrac{1}{4}, \tfrac{2}{4}, \tfrac{3}{4}, 1\} W$ (3 interior readings, 3 gap ratios).

- **Primary endpoint:** `tuned_122_four` minus `equal_five` on **paired all-class accuracy** across 13,500 fresh blind traces (4,500 per class across 45 mixed-jitter cells), with stratified 95% Monte Carlo confidence interval (within `h × sigma × f × label`). A tie within the 95% CI leaves the ranking between `tuned_122_four` and `equal_five` open.
- **Secondary endpoints:**
  - `tuned_122_four − equal_four` and `equal_five − equal_four` on paired all-class accuracy and acceleration recall.
  - Class-specific recalls (`accel`, `exp`, `coast`), confusion matrices, exact `equal_four → tuned_122_four` and `equal_five → tuned_122_four` transition counts (rescued acceleration misses and newly miscalled exponential traces).
  - Explicit high-noise ($\sigma = 0.02$) acceleration recall cell and per-$h$, per-$\sigma$, per-$f$ tables.

## 2. Generative & Classifier Rules (Identical Across All Three Arms)

- Priors: $T \sim \text{LogUniform}(0.7, 1.4)$, $\text{gain} \sim \text{LogUniform}(0.8, 1.25)$, $\text{offset} \sim \text{Uniform}(-2, 2)$, $\text{start} \sim \text{Uniform}(0.2, 1.2)$.
- Noise per reading: sampling jitter $s_t = \sigma\sqrt{f}$, readout jitter $s_y = \sigma\sqrt{1 - f}$, with $\sigma \in \{0.001, 0.005, 0.02\}$.
- Training set: 21,600 labeled traces (800 per `h × sigma × label`, $f \sim \text{Uniform}(0, 1)$).
- Blind set: 13,500 unlabeled traces (100 per `h × sigma × f × label`, $f \in \{0.1, 0.25, 0.5, 0.75, 0.9\}$), shuffled with fresh IDs.
- Chronological ordering: fixed endpoints $(t_0, t_{\text{end}})$ require $t_0 \ge 0$ and $t_{\text{end}} > t_0$; each arm draws fresh independent interior timestamps and redraws its own interior tuple if not strictly increasing inside $(t_0, t_{\text{end}})$. No trace is ever discarded based on readout values. Exact redraw counts are logged for all three arms.
- Classifier: Unmodified frozen `predict.py` Student-t KDE (`df = 5`, SHA-256 `0d040d541660cb2802c7907d8d87ece64ac4ece267ea7a78e14993c791366e00`), grouped only by `h`. Total noise $\sigma$ and split $f$ are hidden from training and prediction.

## 3. Blinding, Immutability, and Auditability

1. `protocol.md` and `commitment.json` are finalized and hashed *before* `custodian_generate.py` draws fresh cryptographic seeds. No script ever modifies `commitment.json` or overwrites existing `seeds.json`, `train.csv`, `blind.csv`, `key.csv`, or `predictions.csv`.
2. `predict_blind.py` reads **only** `shared/train.csv` and `shared/blind.csv` (it never opens `private/key.csv`), verifies their SHA-256 digests, and writes `shared/predictions.csv`.
3. `score_blind.py` joins `shared/predictions.csv` to `private/key.csv` only after verifying all SHA-256 receipts.
4. Any mechanism or oracle-Bayes ablations live in a separate script (`mechanism_ablation.py`) on separate data and are strictly labeled exploratory.
