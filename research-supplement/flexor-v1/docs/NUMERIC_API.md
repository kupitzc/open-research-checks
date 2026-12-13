# Numerical implementation API

The shared signatures in DATA_CONTRACTS are implemented. All public outputs are JSON-safe. Numerical failures use `FlexorError` with reason/status. Labels, prose, fixture oracles and persistence are outside these kernels.

## Finite factors

`finite.infer(variables,factors,max_states=4096)` returns connected components in declared variable order. Factors align by axis ID; optional factor domains must equal the declared order. Values must have the exact nested shape. Distribution factors normalize over all axes; potential/likelihood factors need not. Every active component requires at least a prior distribution/potential. An isolated typed variable can exist in ontology, but is not a modeled component until supplied a prior. Zero likelihood for all states produces `inconsistent/zero_normalizer`. Cardinality is checked before allocating joint arrays. `marginal(component,targets)` preserves requested order. `condition(component,{axis:state})` returns a pure ephemeral hard-conditioned component.

Factor-product normalizers are not automatically calibrated evidence probabilities when arbitrary potentials are admitted. The caller owns factorization and source independence.

## Learned mechanism

`learning.posterior(prior,observations)` uses mean/precision/shape/scale, source-indexed x/y rows and float64 solves. Scale uses an algebraically equivalent sum of squared residuals plus prior displacement to avoid subtractive cancellation. A duplicate event counts once; conflicting repeated IDs reject. Equal bytes with different IDs count as distinct observations only after the coordinator admits their independence. Return retains sufficient stats and per-source contributions.

`predict(state,x,observation=True)` returns Student-t df/location/scale_squared/variance/interval95. Latent-mean prediction omits new observation noise. Infinite variance is represented by null, never JSON Infinity. A zero feature vector in latent-mean mode is marked degenerate at zero. `prequential(prior,observations)` retains predictions and log scores before each update and compares their sum with joint batch evidence.

## Temporal process

`temporal.replay(model,observations)` uses arrays `initial_mean,initial_cov,A,Q,H,R`, integer `start_time`, physical `step`, and explicit `unit`. Chronological replay sorts by event time and event ID. Optional `through_time` allows a no-observation prediction; optional `max_steps` defaults 10000 and bounds both horizon and admitted observations. `B` and a `controls` map keyed by target step are optional. Repeated queries never change a state. `forecast(state,model,steps=1,observation=False)` includes R only for measured-reading queries. Trace includes innovation, gain, Mahalanobis residual and predictive log density. Singular innovation covariance is rejected; the v1 kernel does not claim degenerate-Gaussian likelihood support.

## Registry and reuse

- `mechanisms.validate_mapping(source_roles,target_roles,role_mapping)` requires total injective mapping. Role specs require type, unit and direction (`input`, `output`, `state`). Units must already be normalized; the kernel does not silently transform coefficients.
- `instantiate(template,target_roles,role_mapping,share_parameters=False,assumption=None)` accepts registered `normal_inverse_gamma`, `linear_gaussian`, `binary_sensor`, `noisy_parity` families. Template has id/version/roles and prior/posterior/model/parameters as appropriate. Learned parameter sharing requires an explicit same-parameter assumption; form-only regression starts from the declared fresh prior. It returns unresolved and mismatch alternatives, mapping and storage bytes.
- `score_regression_candidates([{id,posterior,log_prior?}],observations)` computes joint held-out predictive evidence using prequential conditioning. It never multiplies dependent marginal predictions as if independent and rejects reused training IDs.
- `score_temporal_candidates([{id,model,log_prior?}],observations)` compares fixed model innovations. Candidate probabilities are conditional on the finite supplied list; the unknown branch has null probability because it has no defined likelihood/prior.
- `binary_sensor(prior_positive,sensitivity,false_positive,target='state',signal='signal')` compiles a complete two-variable joint; missing reliability components are not inferred.
- `noisy_parity(axes,sign=1,reliability=1,max_states=4096)` returns a declared spin parity joint using Boolean state domains [0,1].

No operation mutates an input object or acquires evidence. The store/controller own source admission, units, versions and transactions. Tests cover external numerical identities and adversarial boundaries rather than schema declarations alone.
