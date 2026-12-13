# Implemented equations, conventions, and source boundaries

This implementation follows the supplied mission and mathematical specification. The primary references below are the packet's source map, linked for attribution; this file does not claim a fresh full-text audit of every paper. No paper text, book PDF, or third-party research implementation is vendored. Kernel correctness, language interpretation, predictive validity and representation value are different assessments.

## Finite inference and evidence identity

For a declared connected component,

\[
q(z\mid E,M)=\frac{p_M(z)\prod_{e\in E_{\rm active}}L_e(z)}{Z}.
\]

`inference/finite.py` aligns tensors by axis IDs and explicit state order, checks cardinality before allocation, evaluates log weights and normalizes with log-sum-exp. The initial cap is 4096 joint assignments **per connected component**. Hard zeros are preserved; zero normalizer is an inconsistent update, not epsilon smoothing. A distribution factor is normalized; a potential/likelihood need not be. With arbitrary scaled potentials, a product normalizer is not automatically a calibrated evidence probability.

The store/coordinator licenses the product: a source event is admitted once, copied lineage is not new evidence, and repeated measurements need a declared conditional-independence assumption. Rebuilding a view or replaying an event does not reacquire it. An ephemeral hypothetical condition does not mutate the ledger. Observational conditioning is distinct from intervention; unsupported causal queries are not answered as correlations.

This is a small exact backend following factor-graph semantics, not a new universal probabilistic-programming language. See Kschischang, Frey and Loeliger (2001), [Factor Graphs and the Sum-Product Algorithm](https://doi.org/10.1109/18.910572); Jacobs (2019), [The Mathematics of Changing One's Mind](https://www.jair.org/index.php/jair/article/view/11349) for the difference between likelihood evidence and replacement-marginal evidence.

## Boolean interaction memory

Each binary domain has an explicit order. Domain position 0 maps to spin −1 and position 1 to +1, even when the human labels differ. Mask `1<<i` denotes `axes[i]`. The expansion is

\[
\chi_S(x)=\prod_{i\in S}x_i,\qquad m_S=E[\chi_S],\qquad
p(x)=2^{-d}\sum_Sm_S\chi_S(x),\quad m_\varnothing=1.
\]

`representations/moments.py` uses a fast Walsh–Hadamard transform in O(d·2^d) time for full encoding/decoding, with bit-order/sign conversion made explicit. It never allocates a dense 4096×4096 Boolean transform. Complete vectors are checked for reconstructed positivity; coefficients individually lying in [−1,1] do not establish a valid distribution. Sparse payloads store their presence through dictionary keys and retain a radius for each coefficient. A missing value is not zero.

For unary spin evidence fields, `t_i=tanh(eta_i)`,

\[
m'_Q=\frac{\sum_{S\subseteq A}m_{Q\triangle S}\prod_{i\in S}t_i}
{\sum_{S\subseteq A}m_S\prod_{i\in S}t_i}=N_Q/D.
\]

Symmetric difference is essential when query/evidence supports overlap. D is the cosh-scaled normalizer; the exponential-family normalizer is `D product(cosh eta_i)`. For original positive weights `(L0,L1)`, `eta=.5 log(L1/L0)` and `log_constant=.5(log L0+log L1)` restore the original likelihood scale. Hard zeros do not enter a finite logarithm; they route to finite inference or an explicitly labeled hard polynomial bound.

Parity fixtures with `t_A=.6,t_B=.8` give `E[C]=±.48`, hence probabilities .74/.26. The separate 0/1-coordinate log-9 response fixture gives .82/.18. These are different coordinate/input cases. Both signs and all eight parity queries are compared against the packet's independent rational-arithmetic oracle.

The Boolean identities are standard mathematics. See Ryan O'Donnell (2014), [Analysis of Boolean Functions](https://www.cs.cmu.edu/~odonnell/papers/Analysis-of-Boolean-Functions-by-Ryan-ODonnell.pdf), and the supplied `Binary_Response_Construction.md` for the elementary update derivation. No novelty claim follows from implementing them.

## Bounds, recovery, and numerical limits

Unknown moments get the enclosing interval [−1,1]. Stored coefficients use their radius. The numerator/denominator are evaluated with interval arithmetic, and the denominator is intersected with

\[
\prod_i(1-|t_i|)\le D\le\prod_i(1+|t_i|).
\]

Division requires a numerically positive lower denominator. Empty intersections, saturated finite fields, or inability to establish positivity remain explicit failure/refinement outcomes. Interval arithmetic uses outward `nextafter` operations; libm tanh receives an eight-ulp engineering envelope. This is a documented conservative numerical treatment, not a formally verified transcendental library. The intervals describe **structural ambiguity**, not 95% credible intervals.

A greedy policy selects missing coefficients by absolute influence divided by source bytes. It recomputes the bound after each admitted recovery. This is a transparent heuristic; it is neither an optimal controller nor guaranteed to select the most valuable interaction under a tiny budget.

Recovery uses an explicit `FactorMomentResolver` with source digest, axis/anchor checks and attempted/resolved byte/latency receipts. Its method is `model_recompute`, never `payload_decode`. With no resolver, a fresh worker receives only the serialized sparse view and query. Query-time file reads are denied/audited. Runtime code is imported before the audit; this is process/data separation, **not an operating-system security sandbox**.

Set-based loss semantics are inspired by Cousot and Cousot (1977), [Abstract Interpretation](https://www.di.ens.fr/~cousot/COUSOTpapers/POPL77.shtml). Flexor does not implement a general abstract-interpretation theorem prover. Its particular outer bounds are tested against finite enumerated worlds.

## Response derivatives and validity

For `q_eta(z) ∝ q(z) exp(etaᵀs(z))`,

\[
J_{ij}=\frac{\partial E[f_i]}{\partial\eta_j}=\operatorname{Cov}(f_i,s_j),
\qquad
H_{ijk}=E[(f_i-Ef_i)(s_j-Es_j)(s_k-Es_k)].
\]

`representations/response.py` currently uses the binary/spin features as its own readouts. Consequently J is symmetric PSD; this condition is not imposed on arbitrary causal Jacobians. H is a rank-three second-response tensor of mean readouts, distinct from the Hessian of the log normalizer. The first-order predictor retains its baseline and anchor. Its conservative bound is

\[
|\text{error}_i|\le\frac{R_{f_i}}2\bigl(\sum_jR_{s_j}|\Delta\eta_j|\bigr)^2.
\]

For binary features this is `.5||delta||_1^2`; spin widths make it `4||delta||_1^2`. The planner checks stored ranges, delta, tolerance and anchor before consulting any exact target. If out of contract, an explicitly charged full-factor fallback may answer. An expired anchor/model/basis is stale even if a Taylor point is in [0,1]. Second-order parity estimates near −.1035/1.1035 under strong evidence are exploratory; no higher-order remainder is claimed, and they are not clipped into success.

See Wainwright and Jordan (2008), [Graphical Models, Exponential Families, and Variational Inference](https://doi.org/10.1561/2200000001), §3.5. Derivative coordinates are evidence coordinates, not physical time, semantic frequency, or intervention effects.

## Recursive diffusion hierarchy and actual routing

The local graph is explicit, symmetric, nonnegative and weighted by declared incidence families. Factors/hyperedges remain nodes, so a three-way relation is not silently reduced to three truth claims. Norm/valuation families do not supply numerical inference edges. Isolated nodes get unit self-loops before degree normalization.

\[
T=(I+D^{-1/2}WD^{-1/2})/2,\quad B_0=I,\quad C_0=T,
\]
\[
B_{j+1}=B_jQ_j,\qquad C_{j+1}=Q_j^\top(C_jC_j)Q_j,\qquad D_j=B_jR_j.
\]

An eigendecomposition of the symmetric current operator selects its numerical range at declared thresholds. Q is retained and R its orthonormal complement. Arrays, ranks, powers, orthogonality/projection/operator residuals and graph/basis versions are stored. Matrix squaring is matrix multiplication. Coarse C matrices are reduced self-adjoint operators, not necessarily row-stochastic transitions. For symmetric normalization the stationary direction is proportional to the square root of degree, not generally uniform.

With all detail coefficients,

\[
f=B_JB_J^\top f+\sum_jD_jD_j^\top f.
\]

Keeping every basis/detail is an invertible coordinate change and incurs storage overhead. A coarse-only projection incurs measured error. The implementation declines a rank-reduction claim on identity/isolated graphs. Permutation tests compare projectors/decoded operators, not eigenvector signs. Basis transport is `B_new.T @ B_old @ a_old` with measured projection residual; it does not recover omitted detail.

`Engine._compute` invokes routing over typed definitions before generative/representation maintenance and consumes the full ranking for work order. Gaussian/regression jobs and finite moment/response construction follow this ordering; exact finite factor enumeration itself keeps a canonical factor/axis order for reproducibility. `executed_schedule` records the actual job order. Turning routing off retains all necessary work and the same numerical answers. Graph similarity never changes likelihoods or suppresses required invalidation.

See Coifman and Maggioni (2006), [Diffusion Wavelets](https://doi.org/10.1016/j.acha.2006.04.004). This dense, ≤256-node prototype is a diffusion-inspired dyadic projection hierarchy, not a reproduction of the localized algorithm or its complexity theorem.

## Temporal prediction and observation update

`inference/temporal.py` implements known linear-Gaussian transitions and observations:

\[
m^-=Am+Bu,\quad P^-=APA^\top+Q,
\quad S=HP^-H^\top+R,\quad K=P^-H^\top S^{-1},
\]
\[
m^+=m^-+K(y-Hm^-),\qquad
P^+=(I-KH)P^-(I-KH)^\top+KRK^\top.
\]

The gain uses a solve, not a matrix inverse. Covariance checks reject materially non-PSD inputs. Joseph covariance updates are symmetrized for numerical drift. The implemented time index is integer steps with a separately declared physical timestep/unit. No observation means prediction only; repeat queries do not advance world time. Earlier corrections replay retained observations in chronological order. Singular innovation covariance is explicitly unsupported.

The next measured-reading forecast includes R; the latent forecast omits it. Required fixture: posterior mean 5/4, variance 15/32; next latent variance 23/32 and next measured variance 47/32. Fixed calibration parameters are used for the exact cross-level demonstration; uncertain learned-parameter means are not silently plugged into a filter and called exact.

See Särkkä and Svensson (2023), [Bayesian Filtering and Smoothing, second edition](https://doi.org/10.1017/9781108917407), §§6.2–6.3. The packet links the author-hosted reading copy but prohibits redistributing the book; it is not included here.

## Parameter learning and reusable mechanisms

The required learner is the conjugate linear model

\[
y_i=\phi_i^\top\beta+\epsilon_i,\quad\epsilon_i\sim N(0,\sigma^2),
\quad\beta\mid\sigma^2\sim N(m_0,\sigma^2\Lambda_0^{-1}),
\quad\sigma^2\sim IG(a_0,b_0).
\]

The inverse-gamma density is proportional to `(sigma²)^(-a0-1) exp(-b0/sigma²)`. Source-indexed statistics retain `n`, `Sxx=Σxxᵀ`, `Sxy=Σxy`, and `Syy=Σy²`. Then

\[
\Lambda_n=\Lambda_0+S_{xx},\quad m_n=\Lambda_n^{-1}(\Lambda_0m_0+S_{xy}),\quad a_n=a_0+n/2,
\]
\[
b_n=b_0+\tfrac12(S_{yy}+m_0^\top\Lambda_0m_0-m_n^\top\Lambda_nm_n).
\]

The implementation uses solves and an algebraically equivalent residual-sum formulation for scale to avoid catastrophic cancellation. Retraction recomputes from surviving source contributions. A predictive **new observation** has Student-t degrees `2a_n`, location `x*ᵀm_n`, and squared scale

\[
s_*^2=(b_n/a_n)(1+x_*^\top\Lambda_n^{-1}x_*).
\]

Latent-mean prediction omits the leading 1. Squared scale is not variance: variance is `s² nu/(nu-2)` for `nu>2`, otherwise represented as unavailable/null. The inverse precision is intentional; the packet noted a documentation typo in one secondary formula. The intercept fixture `(y=1,3)` yields `Lambda=3,m=4/3,a=3,b=10/3`, predictive scale² `40/27`, variance `20/9`.

Reusable model forms and shared learned parameters are separate. Typed input/state/output mappings are total and injective; incompatible units/directions reject. Parameter sharing requires an explicit compatible scope. Held-out/prequential likelihood comparisons retain candidate priors and an unresolved/unknown branch. An unknown branch with no likelihood has no invented posterior mass. Predictions sharing uncertain learned parameters are dependent; candidate scoring uses joint/prequential evidence rather than multiplying their marginal predictions as independent.

See Christen, [Bayesian Linear Models: A Compact General Set of Results](https://arxiv.org/abs/2406.01819), and the packet's independently checked conjugate specification. Ellis et al. (2021), [DreamCoder](https://doi.org/10.1145/3453483.3454080), motivates the distinction between a reusable library, recognition proposals and evidence-based selection. Flexor's fixed registry plus learned parameters does not reproduce DreamCoder's abstraction discovery or establish universal schema induction.

## Provenance, language, and the empirical outcome

Append-only events, versioned dependencies, transactions and read-set checks are implementation choices for source revision, informed by de Kleer (1986), [An Assumption-Based TMS](https://www.dekleer.org/Publications/An%20Assumption-Based%20TMS.pdf), Green et al. (2007), [Provenance Semirings](https://web.cs.ucdavis.edu/~green/papers/pods07.pdf), and [W3C PROV-O](https://www.w3.org/TR/prov-o/). They are not a complete ATMS implementation or a method for inferring unknown source independence. LLM extraction confidence is never converted to a likelihood. Typed source spans, units, modality, model references and numerical checks mediate every proposed update. Language realizes the computed answer bundle; it does not supply hidden numerical state.

The frozen comparison in `runs/representation_comparison/20261201T085551Z` executed 640 rows across five mechanism families, four environments each, two recovery regimes and four representations. There were zero recorded interval/reference failures and 400 fresh payload-only workers. Source hashes stayed unchanged during the 117.70-second run. No advantage was forced: sparse views plus metadata/recovery storage were larger than these tiny exact tables. The higher-order family retained mean interval width about .9963 after one greedy retrieval, an unhelpful result despite sound containment.

The later **storage audit** preserves the original outcomes and corrects a cost omission: the initial array-equivalent total included archive numeric bytes but omitted its metadata and Python-object/container overhead. `STORAGE_AUDIT.md` and `storage_audit.json` report actual serialized views/archives and decoded Python heap separately. Mean full-table wire sizes range about 155–861 bytes; recoverable adaptive totals about 898–1836 bytes. Do not sum wire and array-equivalent sizes. Installed shared runtimes are separately identified; explicit diffusion basis/detail bytes are charged in hierarchy receipts, while these Boolean comparison variants use an implicit shared decoder with zero explicit basis arrays.

A correct kernel and truthful loss bound do not establish useful compression, broad natural-language understanding, original theory, or general intelligence. A next falsification experiment should use genuinely held-out mechanism families and compare adaptive retention against compact factorized models under the same source rights, total storage accounting and query/update distribution.
