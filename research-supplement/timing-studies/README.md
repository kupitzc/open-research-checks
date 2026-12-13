# Timing studies

Synthetic trajectories follow one of three motion laws. Sampling-clock error and readout error perturb the observed readings. The studies compare timestamp placement, additional readings and dependence between adjacent ratio features. The word *private* in a replay path denotes the evaluator's side of a concluded blind simulation. Those files contain generated seeds, synthetic truth, or hashes.

Use Python 3.11+, NumPy and SciPy. Run each command in its study folder and give it a new output directory outside the checkout.

| Study | Command | Verified result |
| --- | --- | --- |
| `matched_four_vs_five` | `python -B verify.py --repeat-in ../fresh-four-five` | Regenerated training and held-out CSVs, predictions, scores and hashes |
| `gap_placement` | `python -B verify_kit.py ../fresh-gap --workers 2` | Regenerated all five fits. The independent scorer checked 270,000 predictions. The early versus late schedule difference was +1.4815 percentage points |
| `dependence_ablation` | `python -B replay.py ../fresh-dependence --workers 2` | Regenerated the committed predictions and scores. The intact-minus-repaired schedule contrast was −0.5327 percentage points (95% interval −0.7885 to −0.2769) |
| `neon_gap_geometry` | `python -B verify.py` | Recomputes deterministic quadrature and the analytic schedule checks. Run it in a scratch copy because it writes the calculated JSON |

The geometry prediction text has one edit removing the private checkout name. Its original frozen SHA-256 is `bc43bde3ade76802b3a372a6420c77630f6fd73003b44ee9e8327a908fa7f5ac`. The export uses a separate digest for the edited text. The mathematical calculation and verification code is unchanged.

The companion folders include the original one-knob checks, returning-signal model, mixed-jitter study, blinded echo baseline, and independent fixed-window and short-gap scorers. Their results concern these synthetic laws and noise models.
