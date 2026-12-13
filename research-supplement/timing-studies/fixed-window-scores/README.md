# Fixed-window scores, version 1

Extract the five files together. Run `python verify.py` with Python 3.9 or newer.
The verifier checks the four digests in `SHA256SUMS.txt`, joins predictions to scoring
labels by trace ID, and prints the three accuracy counts, discordant counts and
paired differences overall and within each true class. It uses the standard library.

`predictions.csv` holds the three fixed classifiers’ calls for each synthetic test trace.
`equal_four`, `tuned_122_four` and `equal_five` denote four equally spaced readings,
four readings with successive gaps in the proportions 1:2:2, and five equally
spaced readings. Each schedule spans the same nominal window of length 4h.
The arms share the latent trajectory and noisy endpoints and draw separate noisy interiors.

`key.csv` gives each trace’s ID, spacing parameter h, total jitter scale sigma,
fraction f of input noise variance assigned to sampling time, and true class.
The classifiers knew h. They used training class labels while the held-out class,
sigma and f were withheld at prediction. The class codes are accel (constant proper
acceleration), exp (exponential law), and coast (coasting).

For every trace the verifier subtracts the equal-five hit indicator from the tuned-four
hit indicator. Each h × sigma × f × true-class stratum contains 100 independent traces.
For each reported group of N traces the standard error of the mean paired difference
is sqrt(sum of stratum size times within-stratum sample variance) / N. The interval
uses 1.96 standard errors on each side. Reported differences are in percentage points.
These intervals condition on the fitted classifiers and the fixed test mixture.
Class-specific intervals are pointwise. The kit reproduces scoring from the issued
predictions and revealed labels.
