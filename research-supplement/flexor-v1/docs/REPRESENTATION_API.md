# Representation module API — v1 integration contract

All functions return JSON-safe dictionaries, use `FlexorError`, and accept explicit version anchors (`dict`, e.g. `{model: 1, belief: 3, basis: 1}`). They do not read the evidence store or expected fixtures. Binary axes use their stored domain order: position 0 → spin −1, position 1 → spin +1. Arrays are float64; metadata and source storage costs are separate.

## `representations.moments`

- `encode(component, max_order=None, anchor=None)` accepts `{axes, domains, probabilities}` from the finite kernel. Returns a sparse `boolean_moments` payload: stringified bit-mask keys `moments`, `radii`, axes/domains, anchor, loss contract, measured bytes. No full component is retained in the payload.
- `decode(view)` accepts a complete zero-radius moment view and returns `{axes,domains,probabilities}` after normalization/positivity checks.
- `query(view, query_axes, fields=None, *, coordinates='spin_eta', probability=False, current_anchor=None, log_constant=0.0)` computes a parity expectation or its +1 probability under fields keyed by axis ID. `coordinates='tanh'` permits direct t values for fixture/equation checks. Returns `{status,payload:{value? ,interval,expectation_interval,normalizer...},missing,diagnostics,loss}`. Structural ambiguity intervals are not credible intervals. `exact` means model-conditional float64 calculation, not symbolic exactness. Boundary hard t fields omit exponential normalizer; hard likelihoods otherwise belong in finite inference.
- `likelihood_to_field(weights)` maps positive two-state likelihoods to `{eta,log_constant}`. Zero weights reject rather than entering finite logarithms.
- `FactorMomentResolver(component, source_ref, anchor)` is an explicit, instrumented recovery capability. `.recover(mask,axes,anchor)` returns a numeric moment; `.access_log` records attempted/resolved accesses, bytes and method `model_recompute`. The object is never attached to a view.
- `refine(view, query_axes, fields=None, *, resolver=None, budget=1, tolerance=1e-9, probability=False, coordinates='spin_eta', current_anchor=None, log_constant=0.0)` returns `{result,view,recovery}`. Select missing coefficients by coefficient influence/cost, recompute bounds after each access, and stop at budget/tolerance/no route. No resolver means no source access.
- `payload_query(view, query_axes, fields=None, **query_kwargs)` launches a fresh Python worker in a clean temporary working directory with only serialized allowlisted payload/query fields. It returns the numeric result plus audited file access and process/cost metadata. It is process separation with access instrumentation, **not an OS security sandbox**.

## `representations.response`

- `build(component, *, anchor=None, coordinates='binary', second=True)` returns baseline feature means, Jacobian covariance, optional third-central-moment Hessian, explicit ranges, anchor and validity contract. `coordinates` is `binary` ([0,1]) or `spin` ([-1,1]).
- `evaluate(view, delta, *, tolerance=0.01, current_anchor=None, order=1)` accepts dict axis→field increment or ordered vector. It uses only stored arrays and a conservative range-based remainder before deciding admissibility. Returns exact (zero perturbation), approximate (certified-model Taylor bound within tolerance), stale, or needs_refinement. Order 2 remains exploratory without a higher-order guarantee and never becomes an exact posterior.
- `exact_tilt(component, delta, coordinates='binary')` is an explicitly charged exact evaluator/fallback. It is not called by `evaluate`.

## `representations.diffusion`

- `build(adjacency, node_ids=None, *, levels=3, atol=1e-10, rtol=0.05, graph_version=1)` constructs lazy normalized symmetric T and recursive Q/R/B/C arrays, operator powers, residuals, ranks, basis/metadata bytes. Self-loops are added only for isolated nodes. Max 256 nodes. Full detail storage is labeled invertible basis overhead, not compression.
- `encode_signal(hierarchy, signal)` returns all detail coefficients/final coarse coefficients plus exact reconstruction and coarse-only errors. `decode_signal(hierarchy, encoded, include_details=True)` reconstructs.
- `transport(old_basis,new_basis,coefficients)` returns new coefficients and measured projection residual; it does not recover omitted details.
- `incidence_graph(records)` accepts `[{id, refs:[ids], family?}]` (or records with `axes`/`arguments` references). It returns `{adjacency,node_ids,edges,semantics}` retaining relation/factor nodes and typed edge provenance.
- `rank_nodes(hierarchy, seeds, *, steps=2)` ranks all node IDs by a declared dyadic propagation signal. Seeds are IDs or `{id:weight}`. It never excludes nodes from required invalidation. `route(records,seeds,enabled=True,...)` returns full ordered IDs, hierarchy and timing/cost; `enabled=False` returns deterministic complete IDs without spectral work for ablation.

The integrated engine owns persistence, source lineage and invalidation. Pass a changed `current_anchor` to prevent stale use. Source/model/graph changes rebuild views; regenerating a view never acquires evidence.
