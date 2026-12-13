# From an evaluation log to a release decision

A trial stopped by its budget and a trial that finished exactly at that budget carry different information. A release dossier adds another distinction. A candidate can clear an acceptable-loss margin while the evidence for an actual gain remains weak. This technical edition walks through both with invented numbers that can be checked offline.

Run `python -I -B check_examples.py` from this directory with Python 3.10 or later. The program uses the standard library. It prints the censoring calculation and four decisions.

## What a stopped trial tells us

Suppose three trials complete after 2, 4 and 6 units of work. A fourth reaches a cap of 8 and stops. The mean for the three completed trials is 4. Across all four trials, 5 is a lower bound on the mean work required to reach completion, assuming eventual completion. If the last trial would have required 12 units, the mean would be 6. The observations alone do not specify that missing value.

For a log-normal model of required work with log-location μ and log-scale σ, a trial still running at cap c contributes the survival probability P(T ≥ c) to the likelihood. When μ = log(8) and c = 8, that probability is one half for any positive σ. A completed trial contributes a density evaluated at its observed work. This treatment requires a defensible account of the stopping mechanism. Failure for an unrelated reason may require a different model. [Public MIDAS compute model](https://github.com/kupitzc/midas-eval/blob/e8a08dee4a1df588d922dbf26352fbd34589c12f/src/midas_eval/models/agent_midas.py)

Before pooling across configurations, inspect which systems attempted which tasks or used which scaffolds. If every observation of system A uses one scaffold and every observation of B uses another, a raw difference mixes both changes. Overlap makes relevant comparisons possible; it does not remove selection effects. In sparse evaluations, also record whether held-out tasks or families appeared during fitting. Prediction on a familiar task family answers a different question from transfer to a new family. [Design audit](https://github.com/kupitzc/midas-eval/blob/e8a08dee4a1df588d922dbf26352fbd34589c12f/src/midas_eval/design.py) · [Public measurement study](https://github.com/kupitzc/midas-eval/tree/e8a08dee4a1df588d922dbf26352fbd34589c12f)

## What a release threshold tells us

Define Δ as the candidate success rate minus the baseline rate. In this exercise an acceptable loss is 2 percentage points, and the decision threshold is 95%. Each row uses an invented set of 20 equally weighted possible differences. The weights are specified for teaching; no data were fitted. A gain here means strictly more than 1 percentage point.

| Synthetic case | Mass at Δ ≥ −2 pp | Mass at Δ > 1 pp | Outcome under the example rule |
| --- | ---: | ---: | --- |
| Clears the loss margin | 19/20 | 0/20 | PASS |
| Evidence divided at the budget cap | 12/20 | 12/20 | INCONCLUSIVE |
| Regression exceeds the margin | 1/20 | 0/20 | BLOCK |
| Records fail the integrity check | Unavailable | Unavailable | BLOCKED_INTEGRITY |

The first row illustrates why passing noninferiority and establishing superiority deserve separate fields. The final row records no probability because the evidence needed to interpret one failed its check. In a real dossier, prespecify critical strata and any fresh-evidence requirement, show the budget and stage, and report which rule determined the outcome. The simplified exercise assumes the budget cap is reached, has one primary comparison and omits the production rules for strata, fresh evidence and continued sampling. Repeated looks require their own operating-characteristic evaluation.

The [public release decision toolkit](https://github.com/kupitzc/midas-decision-tools/tree/60bda4f06c16b3c2fd972feff9e92910450b53c8) implements the fuller rule. The [published sample dossier](https://kupitzc.github.io/sample-dossier.html) presents four historical comparisons using real public SWE-bench logs. Those results are presented by their original authors. This exercise uses none of those logs, reproduces none of their fitted probabilities and makes no recommendation about the named models.

## Provenance

This is an edited teaching application of the owner-authored MIDAS technical monograph and sample release dossier. Their source Markdown SHA-256 values at revision `1824dab99443f59e8ccd0546ae2177467bfb3990` were `c59099d0d47a3e4e771aa27e450cd29cd529e2da1b25091ac2b8771c58f85173` and `740ff85950fabe46fdbe9d73c1fe9590397e6ecc1ae5230e5af78a8d7ca31693`, respectively. The worked examples and checker are newly written. The existing public dossier text is pinned in the [site source](https://github.com/kupitzc/kupitzc.github.io/blob/b10e00b7e35efa3f084c2df564cfbf89a066a47c/sample-dossier.html).

The original text and code in this directory use the repository's [Apache-2.0 license](../../LICENSE). Upstream evaluation data retain their respective terms. [MIDAS data provenance](https://github.com/kupitzc/midas-eval/blob/e8a08dee4a1df588d922dbf26352fbd34589c12f/DATA_PROVENANCE.md)
