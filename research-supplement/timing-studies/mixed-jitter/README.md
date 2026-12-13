# R36 · T4 mixed-jitter echo test

Can four nominally equally spaced echo readings distinguish coasting, constant acceleration and exponential fading when both the sampling clock and the readout jitter? We froze the previous classifier, refit it on 21,600 newly simulated labeled traces, and held back the jitter split even during training. The answer key and each trace’s jitter split stayed with the evaluator until all 47,250 sets of forecasts were sealed. All scoring uses the same traces across methods.

## Results

The first three method columns use the nominal total noise budget and spacing. The last three use only the nominal spacing in addition to the relevant ratios. The first-gap method finishes one interval earlier. The pair and the cross-ratio see identical four-stamp windows.

| Sampling share of noise variance | Traces | Cross, total known | First, total known | Pair, total known | Cross, total hidden | First, total hidden | Pair, total hidden |
|---|---:|---:|---:|---:|---:|---:|---:|
| All mixed conditions | 33,750 | 60.60% | 66.24% | 76.53% | 52.26% | 63.86% | 73.33% |
| 0% (pure readout control) | 6,750 | 63.36% | 65.87% | 75.99% | 54.24% | 63.30% | 72.13% |
| 10% | 6,750 | 62.56% | 66.67% | 76.46% | 52.96% | 63.35% | 72.43% |
| 25% | 6,750 | 63.13% | 66.37% | 76.01% | 53.32% | 63.81% | 72.59% |
| 50% | 6,750 | 62.24% | 66.07% | 77.01% | 52.90% | 63.05% | 73.76% |
| 75% | 6,750 | 58.95% | 66.12% | 76.27% | 50.43% | 64.21% | 73.42% |
| 90% | 6,750 | 56.13% | 65.99% | 76.89% | 51.67% | 64.89% | 74.43% |
| 100% (pure sampling control) | 6,750 | 48.30% | 64.70% | 75.84% | 47.38% | 63.99% | 74.68% |

### Total budget given

- Pair minus cross: 15.93 percentage points (paired 95% Monte Carlo interval 15.47 to 16.38). Across 45 mixed conditions the pair won 45, tied 0 and lost 0.
- Pair minus first: 10.28 percentage points (paired 95% Monte Carlo interval 9.81 to 10.76). Across 45 mixed conditions the pair won 45, tied 0 and lost 0.
- Pair recall by law: coast 97.11%, accel 60.44%, exp 72.04%.

### Total budget hidden

- Pair minus cross: 21.07 percentage points (paired 95% Monte Carlo interval 20.60 to 21.54). Across 45 mixed conditions the pair won 45, tied 0 and lost 0.
- Pair minus first: 9.47 percentage points (paired 95% Monte Carlo interval 8.98 to 9.95). Across 45 mixed conditions the pair won 45, tied 0 and lost 0.
- Pair recall by law: coast 92.17%, accel 55.77%, exp 72.04%.

## Interpretation and scope

Success means identifying which of the three timing laws produced a trace. The benchmark did not score estimation of the jitter split. That split is the share of injected variance assigned to the scheduling clock. The local slope of the timing law also influences how much of that error appears in the final readout. Training used a continuous uniform mixture of splits. The main score weights the five interior test splits equally across the three spacings, three total noise scales and three laws. The pure-source controls are held out of the main score. We used independent Gaussian perturbations at each tick and stage. A common drift over time would be a different error model.

The exact cross-ratio of four stamps is a function of the two adjacent-gap ratios. The pair therefore retains all of that cross-ratio information, along with how the rate of gap shrinkage changes. A finite trained classifier may still lose in particular conditions. These are synthetic results for specified training and test distributions. The intervals quantify Monte Carlo uncertainty conditional on the frozen classifiers.

## Replay

Unzip the kit and run `python -B verify.py` to verify all bytes and rescore the sealed predictions with the standard library. For a complete regeneration, use `python -B verify.py --repeat-in fresh-replay` with Python 3.12 and NumPy 2.3.5. Allow temporary file creation in the new folder. The original CSVs are included for direct replay where numeric libraries differ. See protocol.md for the prospective design, METHOD.md for the frozen wrapper and scores.json for every stratum and confusion matrix.

Prediction SHA-256: `922c63ca3699e725b0cad92fdfc5b668ce2f3d8690aaa468a075c16d9d9b764c`.
