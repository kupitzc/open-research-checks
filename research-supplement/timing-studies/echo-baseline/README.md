# R36 · T4 — Which echo produced these four timestamps?

The classifier trained on 21,600 labeled traces. A separate evaluator generated 14,400 fresh traces with equally represented coasting, uniform-acceleration and exponential laws. The classifier author froze and hashed the method before reading the blind traces, then sealed all predictions before the evaluator scored them. This is a simulation with known spacing and noise conditions.

| Observation used | Overall hits | Accuracy | Noiseless | Low noise (0.001) | Medium (0.005) | High (0.02) |
|---|---:|---:|---:|---:|---:|---:|
| Cross-ratio of four stamps | 9,118 | 63.32% | 66.67% | 69.39% | 61.92% | 55.31% |
| First three stamps' gap ratio | 9,748 | 67.69% | 75.50% | 72.17% | 65.06% | 58.06% |
| Both overlapping gap ratios | 11,875 | 82.47% | 100.00% | 87.42% | 75.56% | 66.89% |

Each noise column contains 3,600 traces. The pair won all 12 spacing-by-noise cells. Its paired accuracy gain over the first triple was 14.77 percentage points (approximate 95% Monte Carlo interval 14.06–15.48). Over the four-stamp cross-ratio the gain was 19.15 points (18.54–19.75). Comparing the two four-stamp methods holds the acquisition cost and elapsed time fixed. The first triple is available one interval earlier. Across spacings the total observation window varies.

The pair's recall was 97.71% on coasting, 70.94% on acceleration and 78.75% on exponential echoes. Equal class weights give a 33.33% chance baseline. The full confusion matrices, per-cell scores, and paired differences are in scores.json. These intervals describe sampling uncertainty for these fixed classifiers and synthetic populations.

## Why the fourth stamp helps

Write the first ratio of consecutive gaps as r and the second as s. With noise-free measurements, coasting gives r=s=1. Exponential fading gives r=s<1. Uniform proper acceleration gives r<s<1. These patterns classify all three families exactly at positive spacings and finite timescale in this design. The four-stamp cross-ratio is (1+r)(1+s)/(1+r+rs) where defined. Reducing the pair to one number produces 4/3 for both coasting and acceleration at equal spacing.

At the widest tested spacing and lowest nonzero readout noise the cross-ratio scored 1,097/1,200 (91.42%), above its noiseless 2/3 ceiling. With output noise added to each measured timestamp, the unperturbed coasting and accelerating laws have different local gaps. The same absolute error can perturb their cross-ratios by different amounts. The classifier could learn that dispersion from labeled training data at the known noise level.

A post-score algebra control puts timing jitter on the reception schedule instead. For any common four reception times, coasting and the rational acceleration map preserve the same cross-ratio exactly, because both maps are fractional linear. This also holds after any constant clock shift and gain. jitter_control.py checked 1,000 such quadruples in exact arithmetic. With this as the only noise source, the two classes have identical cross-ratio distributions under the same scheduling law. With equally likely classes, overall three-way accuracy using only that feature is bounded by 2/3. A physical clock can have both error sources.

## Replay

Run `python -B replay.py` in this extracted folder with Python and NumPy installed. The prediction environment used Python 3.12.16 and NumPy 2.3.5 on Windows. The runner regenerates the train, blind and key CSVs in a temporary folder, checks their original hashes, regenerates the predictions and recomputes every score. The original sealed predictions are included for inspection. The separate post-score control runs with `python -B jitter_control.py`. Both the protocol and the frozen training method are included.

The public protocol identifies participants by their evaluation roles. The original protocol SHA-256 was a2d2eadb59798014fe4ce043e04fadcf75f75cab8d9e55fa9e4cc8a403da32ae. The frozen prediction code, method, predictions and scores are byte-identical to those used in the blind study.
