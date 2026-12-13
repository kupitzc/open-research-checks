"""Anchored evidence-response caches; planning never reads the exact target."""
from __future__ import annotations
from copy import deepcopy
import math
from time import perf_counter
import numpy as np
from scipy.special import logsumexp
from flexor_v1.errors import FlexorError
from ._common import anchor_check, binary_component, binary_states, costs


def build(component, *, anchor=None, coordinates="binary", second=True):
    start = perf_counter()
    axes, domains, p = binary_component(component)
    if coordinates not in ("binary", "spin"):
        raise FlexorError("coordinate_mismatch", "Response features use binary or spin coordinates")
    features = binary_states(len(axes))
    if coordinates == "spin":
        features = 2 * features - 1
    weights = p.ravel()
    baseline = weights @ features
    centered = features - baseline
    jacobian = (centered * weights[:, None]).T @ centered
    hessian = np.einsum("n,ni,nj,nk->ijk", weights, centered, centered, centered, optimize=True) if second else None
    width = 1.0 if coordinates == "binary" else 2.0
    view = {"kind": "response_cache", "schema_version": "1.0.0", "axes": axes, "domains": domains,
            "coordinates": coordinates, "dtype": "float64", "baseline": baseline.tolist(),
            "jacobian": jacobian.tolist(), "hessian": hessian.tolist() if hessian is not None else None,
            "anchor": deepcopy(anchor or {}), "basis_version": "domain-index-features-v1",
            "array_shapes": {"baseline": [len(axes)], "jacobian": [len(axes), len(axes)], "hessian": [len(axes)] * 3 if second else None},
            "feature_widths": [width] * len(axes), "readout_widths": [width] * len(axes),
            "value_range": [0.0, 1.0] if coordinates == "binary" else [-1.0, 1.0],
            "validity": {"first_order_bound": "(R_f/2)*(sum_j R_sj*abs(delta_j))**2",
                         "bound_semantics": "model_conditional_absolute_Taylor_remainder_not_credible_interval",
                         "second_order_bound": None, "requires_anchor_match": True},
            "derivatives": {"jacobian": "Cov(features,features)", "hessian": "third_central_moment_of_features", "differentiated_quantity": "mean_readout", "derivative_order": [1, 2] if second else [1]},
            "loss": {"retained": ["baseline", "first_response"] + (["second_response"] if second else []), "missing": ["global_nonlinear_tilt"], "recoverability_scope": "payload_only", "recovery_used": False}}
    nbytes = baseline.nbytes + jacobian.nbytes + (hessian.nbytes if hessian is not None else 0)
    metadata = {k: v for k, v in view.items() if k not in ("baseline", "jacobian", "hessian")}
    view["cost"] = costs(start, nbytes, metadata)
    return view


def _validate(view):
    if view.get("kind") != "response_cache":
        raise FlexorError("wrong_view_kind", "A response_cache view is required")
    axes = view.get("axes", [])
    if not axes or len(set(axes)) != len(axes):
        raise FlexorError("invalid_axes", "Response axes must be nonempty and unique")
    d = len(axes)
    arrays = {k: np.asarray(view.get(k), dtype=float) for k in ("baseline", "jacobian", "feature_widths", "readout_widths")}
    if arrays["baseline"].shape != (d,) or arrays["jacobian"].shape != (d, d) or any(arrays[k].shape != (d,) for k in ("feature_widths", "readout_widths")):
        raise FlexorError("shape_mismatch", "Response arrays disagree with ordered axes")
    if any(not np.isfinite(a).all() for a in arrays.values()) or any(np.min(arrays[k]) <= 0 for k in ("feature_widths", "readout_widths")):
        raise FlexorError("invalid_response", "Response arrays/ranges must be finite with positive range widths")
    expected = 1.0 if view.get("coordinates") == "binary" else 2.0 if view.get("coordinates") == "spin" else None
    if expected is None or not np.all(arrays["feature_widths"] == expected) or not np.all(arrays["readout_widths"] == expected):
        raise FlexorError("invalid_response_ranges", "Range widths must match the declared binary/spin features")
    return axes, arrays


def _delta(axes, delta):
    if isinstance(delta, dict):
        if set(delta) - set(axes):
            raise FlexorError("unknown_axis", "Response perturbation references an unknown feature")
        delta = [delta.get(a, 0.0) for a in axes]
    a = np.asarray(delta, dtype=np.float64)
    if a.shape != (len(axes),) or not np.isfinite(a).all():
        raise FlexorError("invalid_perturbation", "Response perturbation must be finite and match axes")
    return a


def evaluate(view, delta, *, tolerance=0.01, current_anchor=None, order=1):
    start = perf_counter()
    axes, arr = _validate(view)
    stale = anchor_check(view, current_anchor)
    if stale:
        return stale
    if not math.isfinite(tolerance) or tolerance < 0 or order not in (1, 2):
        raise FlexorError("invalid_response_request", "Tolerance must be nonnegative and order 1 or 2")
    delta = _delta(axes, delta)
    if float(np.max(np.abs(delta))) > 1e150:
        return {"status": "needs_refinement", "payload": {}, "diagnostics": {"reason_code": "perturbation_overflow_guard", "exact_target_consulted": False}, "loss": {"recovery_used": False}}
    predicted = arr["baseline"] + arr["jacobian"] @ delta
    remainder = arr["readout_widths"] / 2 * float(arr["feature_widths"] @ np.abs(delta)) ** 2
    if order == 2:
        if view.get("hessian") is None:
            raise FlexorError("missing_second_response", "This cache has no second-response tensor", "unsupported")
        hessian = np.asarray(view["hessian"], dtype=float)
        if hessian.shape != (len(axes),) * 3 or not np.isfinite(hessian).all():
            raise FlexorError("invalid_second_response", "Second response must be a finite rank-three array")
        predicted += 0.5 * np.einsum("ijk,j,k->i", hessian, delta, delta)
    zero = not np.any(delta)
    ranges = np.asarray(view["value_range"], dtype=float)
    invalid_value = bool(np.any(predicted < ranges[0]) or np.any(predicted > ranges[1]))
    acceptable = zero or (order == 1 and not invalid_value and float(remainder.max()) <= tolerance)
    reason = None if acceptable else "second_order_remainder_unavailable" if order == 2 else "out_of_contract"
    payload = {"kind": "mean_response", "axes": axes, "coordinates": view["coordinates"], "order": order,
               "absolute_error_bound": remainder.tolist() if order == 1 else None}
    if acceptable:
        payload["value"] = predicted.tolist()
        payload["interval"] = [[max(ranges[0], float(x - e)), min(ranges[1], float(x + e))] for x, e in zip(predicted, remainder)]
    else:
        payload["exploratory_value"] = predicted.tolist()
    return {"status": "exact" if zero else "approximate" if acceptable else "needs_refinement", "payload": payload,
            "loss": {"recovery_used": False, "missing": [] if zero else ["nonlinear_response_terms"]},
            "diagnostics": {"reason_code": reason, "exact_target_consulted": False, "decision_inputs": ["anchor", "retained_ranges", "delta", "tolerance"],
                            "cost": {"elapsed_ms": (perf_counter() - start) * 1000, "source_reads": 0},
                            "bound_semantics": "model_conditional_absolute_remainder"}}


def exact_tilt(component, delta, coordinates="binary"):
    start = perf_counter()
    axes, domains, p = binary_component(component)
    delta = _delta(axes, delta)
    if coordinates not in ("binary", "spin"):
        raise FlexorError("coordinate_mismatch", "Tilt coordinates must be binary or spin")
    features = binary_states(len(axes))
    if coordinates == "spin":
        features = 2 * features - 1
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        logs = np.log(p.ravel()) + features @ delta
    if np.isnan(logs).any() or np.isposinf(logs).any():
        raise FlexorError("tilt_overflow", "Tilt exceeds finite floating arithmetic", "unsupported")
    logz = float(logsumexp(logs))
    posterior = np.exp(logs - logz)
    return {"axes": axes, "domains": domains, "probabilities": posterior.reshape(p.shape).tolist(),
            "means": (posterior @ features).tolist(), "log_normalizer": logz,
            "method": "exact_factor_recompute", "cost": {"elapsed_ms": (perf_counter() - start) * 1000, "bytes_read": int(p.nbytes), "source_reads": 1}}
