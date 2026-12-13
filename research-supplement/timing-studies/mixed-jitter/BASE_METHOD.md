# Frozen echo classifiers

The three methods classify a row as coast, accel or exp. **Cross** receives only the cross-ratio C=(c−a)(d−b)/[(c−b)(d−a)]. **First** receives only R₁=(c−b)/(b−a), computed directly from the first three timestamps. **Both** receives R₁ and R₂=(d−c)/(c−b). Each fits within the row's known (h, sigma) cell. Timestamp offsets, absolute gaps, amplitudes, row IDs and row order have no role in class scores. IDs carry predictions back to the custodian.

## Numerical treatment

Use arctangent coordinates to keep each ratio bounded, including signed infinite ratios. Compute the cross-ratio with a common gap normalization that cancels from its numerator and denominator. Each ratio uses its own denominator sign; an exact zero with nonzero numerator maps to signed π/2. A true 0/0 is missing. At prediction use the available coordinates and the corresponding marginal training data. With no coordinates, use the fixed first tie choice, coast.

For sigma=0, snap cross angles within 10⁻⁹ radians of atan(4/3) and single-ratio angles within that tolerance of π/4 to their exact landmarks. In the two-coordinate view only, replace angles within 10⁻⁹ of one another with their common mean. Round all noiseless angles to nine decimal places. Each transformation acts without labels and only within its allowed view. The known equal coast and accel cross-ratios therefore yield identical point masses in training. A fixed tie order coast, accel, exp makes the noiseless cross classifier call coast on the shared atom. The expected class-specific tradeoff is explicit. Tiny floating differences, random ordering, and ID-based tie-breaking convey no extra class information.

## Common classifier

Use equal class priors and a class-specific Student-t kernel density estimate with five degrees of freedom. Kernel centers are the observed training features in that class and cell. Estimate a bandwidth covariance by winsorizing each coordinate at its training class's 5th and 95th percentiles and computing the sample covariance. Along each eigenvector use the larger of its standard deviation times Scott's factor n^(−1/(d+4)) and 10⁻⁶ radians. Here n is the available class count and d the number of observed coordinates. Use all original centers, including tail observations. Return the label with the largest mean normalized kernel density. These rules are shared by all three classifiers. The fit for blind prediction uses all 21,600 labeled training rows. No blind input or answer was used in choosing the method.

## Development check

Training-only summaries were examined by class and regime. A deterministic PCG64 split (seed 73609) held back one fifth of each labeled cell for a development check. The split consists of 4,320 rows and uses no blind examples. The table reports accuracy, averaging equally over spacing and class within each noise level. The split is a development diagnostic.

| sigma | Cross | First | Both |
|---:|---:|---:|---:|
| 0 | 0.66667 | 0.77500 | 1.00000 |
| 0.001 | 0.68796 | 0.75463 | 0.86204 |
| 0.005 | 0.61296 | 0.66111 | 0.74537 |
| 0.02 | 0.54537 | 0.57963 | 0.65278 |
| All | 0.62824 | 0.69259 | 0.81505 |

Replay with Python and NumPy using `python -B predict.py develop`. After the freeze, `python -B predict.py predict` checks the two CSV hashes, fits on the full training file and creates `predictions.csv` beside the script. It refuses to overwrite existing predictions. The custodian alone supplies the blind scores.
