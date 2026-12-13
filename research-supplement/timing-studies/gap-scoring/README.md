# Four placements at a fixed observation window

Run `python -B verify.py .` from the extracted directory (Python 3.9 or later).
The checker verifies the registered primary comparison, all 41 secondary or diagnostic comparisons, and the four confusion matrices directly from paired predictions and simulated labels.

Each of the 13,500 simulated trajectories has four readings over a window of four nominal intervals. The early, middle, late and equal schedules have successive gaps in the proportions 1:2:2, 2:1:2, 2:2:1 and 1:1:1. Each schedule has five independently trained fits. The fits share one held-out cohort. The frozen classifier used adjacent reading-difference ratios and nominal interval length. It received neither the total noise nor its split between sample timing and readout. The generator paired trajectories, noisy endpoints and interior noise draws across schedules.

`truth/key.csv.gz` contains the trace ID, nominal step h, total noise scale sigma, fraction f of noise variance allocated to sample timing, and motion class. `predictions/` contains the five sealed tables of classifications. `scores.json` records the aggregate scores, confidence intervals, per-fit counts and class confusions. There are 135 balanced strata of 100 traces. The primary paired interval conditions on the five fitted models. Secondary comparisons use simultaneous intervals as documented on the companion page. The dataset is synthetic.

Protocol and source commitment SHA-256: 21345600ec5682e459fb94976c709b5d6b80edfe89cd6bdda11d78478366d06f
Prediction-set seal SHA-256: 554d7149c661cdf1b22156280b19808d6e694c67d19d57ba7c43da1dc8c13262
