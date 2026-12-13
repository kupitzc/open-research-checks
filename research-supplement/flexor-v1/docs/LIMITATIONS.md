# Measured and declared limits

This implementation is a bounded hybrid numerical architecture, not a foundation-model replacement, universal semantic parser, learned ontology inducer or claim of general intelligence.

## Numerical semantics

Finite inference enumerates at most 4096 joint assignments per connected component, checked before allocation. The exact backend has no silent approximate fallback. Overlapping normalized joint/marginal priors are rejected because multiplying them would count one stipulated model twice; explicit potential factorization remains available. Sources with unknown dependence are not automatically combined.

Gaussian dynamics use explicit integer event steps, known matrices, independent model noise and chronological replay. Arbitrary historical time/perspective queries are unsupported instead of ignored. Singular innovation covariance is unsupported. Unit conversion is from a small registered dimension table; state matrices are not automatically reinterpreted across heterogeneous unit systems. Fixed-parameter calibration examples avoid pretending a learned uncertain parameter mean is an exact Kalman model.

NIG regression assumes fixed known features, a proper prior and conditionally independent Gaussian errors. It learns parameter/noise uncertainty, not feature uncertainty, nonlinear structure or an unrestricted generative program. Cross-instance parameter reuse requires a declared same-parameter scope. Candidate probabilities apply only to the supplied finite family list; unknown mechanisms retain an unresolved branch without invented likelihood mass.

## Language fidelity

The exact supported grammar and frozen model/prompt versions are recorded separately. New process/regression definitions, advanced moment/response fields and recovery settings use structured input. A real local model compiles fresh supported prose and queries; factual answer clauses are assembled from the numeric bundle while the realizer chooses permitted organization. General factual paraphrase verification is not claimed.

Initial unseen evaluation under language 1.0.1: 10/12 cases passed, 6/8 supported numerical answers correct. One extraction multiplied redundant marginal priors with the joint model; another supplied insufficient source spans for the dependency model. These are material language failures, preserved in `runs/unseen_freeze2_first/`. Later repair/evaluation must be reported separately. Unresolved numerical clauses now appear in answer limitations with aggregate mixed status, rather than an unqualified exact answer.

Quotation/instruction guards, source spans and unit checks are bounded semantic checks, not authentication of real-world sensors or a complete entailment proof. All demonstrations use synthetic, nonprivate data.

## Representation and performance

Boolean moment completeness is exponential. Sparse moments are generally not closed under arbitrary updates. Missing coefficients are unknown; interval widths reflect structural ambiguity, not a 95% probability interval. Recovery reads an explicitly retained full source and records the cost. A first-order Taylor cache uses a conservative range bound; second-order parity predictions are diagnostic without a global remainder guarantee.

The payload-only worker is a fresh process in a clean temporary directory with access auditing and a restricted API. It is not an OS filesystem security sandbox. Full-state retrieval and payload decoding remain separate operations.

Diffusion is a small dense, self-adjoint, dyadic projection hierarchy, not a reproduction of the original localized diffusion-wavelet complexity guarantees. Node order, graph construction, retained/detail bases and costs are explicit. Some graphs do not compress. Spectral priority cannot remove required dependency work. The publication validator deliberately recomputes bounded derived state, adding CPU cost.

The 640-row exploratory representation comparison found no total-storage advantage on its small families. Adaptive memory plus retained archives and metadata was larger than exact tables; one greedy retrieval left higher-order cases nearly vacuous. Active numeric payload savings do not imply total system storage savings. The cost audit reports source code, metadata, Python object sizes and source archives separately. These are synthetic family-level measurements, not a broad benchmark.

## Operational scope

SQLite is one local writer with immutable event intake and versioned snapshots. Worker computation overlaps on immutable snapshots; this is bounded local concurrency, not a distributed consensus system. Model requests use one installed local model. Runtime weights/environments are excluded from source export. Full performance under a large, long-lived store has not been established.

## Final evaluated language version

Language freeze 4 (`language-1.0.3`) passed a newly authored, separate first-exposure set: 12/12 cases, 52/52 field checks, 8/8 supported numerical answers and a new Gaussian forecast question after restart. Six unsupported expressions among 26 operations were retained, with zero unsupported measurements. Evidence: `runs/unseen_freeze4_first/evaluation.json`. The final six-demo replay reproduced those cases; it adds no unseen sample count. The broader supported-language accuracy remains unmeasured.

The second failed version remains in `runs/unseen_freeze3_first/evaluation.interrupted.json` and `runs/unseen_freeze3_remainder/evaluation.json`: anaphoric reference, redundant source-span and Gaussian query-target errors. The interruption also exposed a core response-anchor mismatch after named-axis metadata was added; the corrected cache hashes the actual persisted state payload. No input family was removed to turn those failures green. Freeze4 repair replays are labeled regressions.

## Worker timing and process reuse audit

Initial thread timing began before a barrier, so it included synchronization and could overstate numerical overlap. Those receipts are preserved but are not the final concurrency evidence. `controller_workers.py` uses two spawned processes, immutable serialized jobs, validated typed messages and compute timestamps strictly after the barrier. A useful 4096-state likelihood/response pair overlaps; tiny jobs are not guaranteed to overlap. CPU time, process IDs and consumed payload digests are recorded. A real response message is published with a read version and idempotency key in the supplemental D4 trace. There is no measured speedup claim.

Fixed state-space reuse has an explicit point-mass prior on its A/Q/H/R parameters, a separate Gaussian state prior, versioned mapping, numerical prediction residuals and retained held-out outcome residuals. It compiles a new persistent model snapshot and does not create a live template link or learn transition parameters. Regression mechanisms separately preserve learned parameter uncertainty under explicit same-parameter scope.
