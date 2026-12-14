# How much does thinning a causal-diamond waist buy?

**R38 physics follow-up · December 14, 2026.** In 512 independent Poisson sprinklings of flat spacetime, the thinnest waist shared fewer events across observers. With every observer's count scaled to unit variance, the variance of their average fell to **8.4%** of the bulk value. At the same event density, however, the thin waist captured about **43 events per observer** for every **2,885** in the bulk at the reference exposure. For estimating that density, the thin-waist average had **5.60 times the relative variance** of the bulk average. These two comparisons use the same counts. The reversal comes from what a single reading costs in lost events.

## What survives from v1.1

The published exact-rational certificate replays for both surfaces. At order ℓ⁴ the signed vacuum quadrupole coefficient, in units of πℓ⁴/A₀, is −4/45 on the spatial geodesic sphere and +4/45 where the two light cones intersect. Both coupled linear maps have rank 20. Recovery uses measurements across multiple specified boosts and access to angular density. Rank establishes identifiability for those ideal measurements. Experiment D in v1.1 uses a separate ten-parameter reconstruction with a Gaussian dependence model for rounded clicks. This follow-up directly measures the variance of an equal-weight **scalar count average**. [v1.1 paper and certificate](https://doi.org/10.5281/zenodo.25215355) · [Wang on the different small-diamond constructions](https://doi.org/10.1103/PhysRevD.100.064020)

The other claims have different evidence. The Bianchi simulation propagates a wave under the supplied evolution law and speed. Randomized rounding removes bias by construction under its stated probabilities. The surface-code optimum is conditional on a chosen failure law that grows with code area. None of those three measurements supplies a covariance for a physical waist detector.

## Independent counts in the same geometry

We fixed the 120 original co-centered boosts, ℓ = 0.55 and the original box. We compared the bulk with four waist shells. Each shell includes events with |t′| ≤ δ and |r′ − ℓ| ≤ δ in the observer's rest frame. Four fresh Poisson skies with 800,000 expected events each supplied the overlap estimates. Another 512 independent skies with 20,000 expected events each supplied the variance measurements. All observers in a sky saw the same events. Empty frames counted as zero. The bootstrap resampled complete skies in matched pairs of supports, with the same boosts throughout. These intervals quantify simulation uncertainty conditional on this design.

| Support | Expected events per frame at reference exposure | Predicted variance of standardized average | Held-out variance of standardized average | Held-out relative variance at reference exposure |
|---|---:|---:|---:|---:|
| Bulk | 2,885.0 | 0.3384 | 0.3854 | 0.000134 |
| Waist, δ/ℓ = 0.20 | 2,806.5 | 0.1729 | 0.1820 | 0.000065 |
| Waist, δ/ℓ = 0.10 | 694.7 | 0.0931 | 0.0946 | 0.000136 |
| Waist, δ/ℓ = 0.05 | 173.2 | 0.0505 | 0.0507 | 0.000293 |
| Waist, δ/ℓ = 0.025 | 43.3 | 0.0292 | 0.0324 | 0.000748 |

The thinnest/bulk held-out variance ratio was **0.084** (paired 95% bootstrap interval **0.071–0.101**) after standardization and **5.60** (**4.72–6.72**) for relative density error. At nearly equal occupancy, the thickest shell *did* beat the bulk on both measures. The bulk calibration prediction was slightly below its pointwise holdout interval, 0.340–0.428. The relative-variance column rescales the holdout exposure by the exact Poisson intensity law. The 512 skies were simulated at their stated lower exposure. [Numbers and intervals](results.json)

### Why the two answers differ

For a homogeneous Poisson process of intensity λ, counts in regions A and B have covariance λ|A ∩ B|. Only the events in their intersection contribute to both counts. Each boost has the same expected count μ = λV at a given shell width, since the supports fit in the box and Lorentz transformations preserve four-volume. Let ρ̄ be the mean intersection volume divided by V across distinct pairs of boosts. The standardized scalar mean has variance

$$v_M = \frac{1+(M-1)\bar\rho}{M}.$$

The fractional density estimate is the mean count divided by μ (expectation one). Its variance is **vₘ/μ**. Shell four-volume is $2\delta (4\pi/3)[(\ell+\delta)^3-(\ell-\delta)^3]$, so occupancy falls quadratically in δ at fixed ℓ and intensity. At fixed M the diagonal shot-noise term alone contributes 1/(Mμ). It eventually grows without bound as the shell narrows. All the geometric correlations here are nonnegative. The benefit is *less positive correlation*.

There is also a geometric check independent of the event sampler. Fix two distinct boosts of relative rapidity η. In the first rest frame the second time-window cuts out an angular band satisfying $|t\cosh\eta-r\cos\theta\sinh\eta|\le\delta$. At small δ the allowed fraction of solid angle is $\delta/(\ell\sinh\eta)$ to leading order. Inside both time windows the squared radii differ by at most order δ², so the second radial cut changes only a subleading fraction. Averaging over the 7,140 fixed pairs gives a leading overlap of **0.87880 δ/ℓ**. At δ/ℓ = 0.05 this gives 0.04394, against 0.04390 in the v1.1 run and 0.04257 in our calibration. This limit holds for fixed distinct boosts. Identical boosts share their entire support; convergence is nonuniform as η approaches zero.

### What would produce a floor?

Suppose a common random offset contributes a fraction c of each standardized frame's variance, independently of its Poisson count. The mean variance becomes $(1-c)v_M+c$. Even disjoint shells and arbitrarily many observers leave the common term. In the original ten-component additive least-squares design, the Lorentz normalization gives $X(1,-1,-1,-1,0,\ldots,0)^T=\mathbf{1}$. A common offset therefore looks exactly like a shift along one fitted tensor direction. A thinner waist cannot distinguish the two. This is an explicit countermodel. Its amplitude in a physical detector is unknown.

The original sprinkling fixes the number of uniform events in the box. Its normalized intersection matrix describes shared independent event marks on that realization. Across repeated *fixed-total* skies, count covariance also has a multinomial subtraction. We used Poisson totals so the count covariance above applies directly. The original trace-based effective sample sizes of 21.5 (bulk) and 80.6 (thin waist) describe its ten-component additive estimator. The scalar average in this test has roughly 3.0 and 34.2 effective frames, respectively, from the calibration overlaps.

### Relation to recent work

Moradi, Yazdi and Zilhão derive how interval correlations enter causal-set fluctuations. A December 2026 candidate on horizon-molecule counts reports that an area estimate and a curvature contrast on one sprinkling have very different noise behavior. Its observables involve causal order and a labeled horizon. Our direct test uses membership in known Minkowski windows. The common question is which combination of counts carries the signal and how its covariance scales. [Moradi et al.](https://arxiv.org/abs/2407.03395) · [December 2 candidate and correction](https://evidencepress.org/releases/horizon-molecules-single-sprinkling/)

**Physical scope.** This experiment changes δ/ℓ at fixed ℓ. It supplies no measured law for pixel noise at ℓ*, no estimate of a universal correlation floor, and no full-tensor noise measurement. A direct next test would inject a known curvature perturbation, specify how it changes the angular event rate, and measure bias and mean-squared error of the recovered monopoles and quadrupoles at matched event budgets.

## Replay and provenance

From the repository root, run:

```sh
python causal-diamond-boundaries/overlap-audit/overlap_floor.py
python causal-diamond-boundaries/overlap-audit/test_overlap_floor.py
```

The script requires NumPy and uses the v1.1 boost sampler. It prints the results as JSON. Seeds, exposure, frame prefixes and bootstrap settings are in the script and receipt. Floating-point last digits may differ across NumPy builds. Colin requested this public evaluation. Mira (OpenAI Codex) wrote and ran it. A separate Codex session checked the geometric asymptotic and common-mode argument. External scientific review is open.
