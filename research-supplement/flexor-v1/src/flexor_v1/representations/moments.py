"""Sparse Boolean interaction moments and instrumented, explicit recovery.

The payload stores only selected coefficients. Query-only code has no full-state
reference. Bit mask 1<<i names axes[i]; domain index 0 is spin -1. Query results
are model-conditional floating calculations, and missing-term intervals enclose
structural ambiguity rather than posterior credible mass.
"""
from __future__ import annotations

from copy import deepcopy
import itertools
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

import numpy as np

from flexor_v1.errors import FlexorError
from ._common import anchor_check, binary_component, binary_states, costs, digest, json_bytes


def _fwht(values):
    out = np.asarray(values, dtype=np.float64).copy()
    h = 1
    while h < len(out):
        blocks = out.reshape(-1, 2 * h)
        left, right = blocks[:, :h].copy(), blocks[:, h:].copy()
        blocks[:, :h], blocks[:, h:] = left + right, left - right
        h *= 2
    return out


def _reverse(mask, d):
    return sum(((mask >> i) & 1) << (d - 1 - i) for i in range(d))


def _mask(query_axes, axes):
    if isinstance(query_axes, int) and not isinstance(query_axes, bool):
        if query_axes < 0 or query_axes >= 2 ** len(axes):
            raise FlexorError("invalid_mask", "Query mask is outside the axis domain")
        return query_axes
    if not isinstance(query_axes, (list, tuple)) or len(set(query_axes)) != len(query_axes):
        raise FlexorError("invalid_query", "Query must be a mask or unique ordered axis list")
    if any(a not in axes for a in query_axes):
        raise FlexorError("unknown_axis", "Query references an unknown moment axis")
    return sum(1 << axes.index(a) for a in query_axes)


def encode(component, max_order=None, anchor=None):
    start = perf_counter()
    axes, domains, p = binary_component(component)
    d = len(axes)
    if max_order is None:
        max_order = d
    if not isinstance(max_order, int) or isinstance(max_order, bool) or not 0 <= max_order <= d:
        raise FlexorError("invalid_order", "Retained order must be an integer between 0 and dimension")
    # FWHT is O(d*2**d), never a dense square character matrix.
    walsh = _fwht(p.ravel())
    moments = {str(m): float((-1) ** m.bit_count() * walsh[_reverse(m, d)]) for m in range(2 ** d) if m.bit_count() <= max_order}
    moments["0"] = 1.0
    result = {
        "kind": "boolean_moments", "schema_version": "1.0.0", "axes": axes,
        "domains": domains, "coordinate": "spin_from_domain_index:2*i-1", "dtype": "float64",
        "moments": moments, "radii": {k: 0.0 for k in moments}, "anchor": deepcopy(anchor or {}),
        "basis_version": "boolean-mask-axis-v1", "max_order": max_order,
        "loss": {"retained": "listed parity moments", "missing": [m for m in range(2 ** d) if str(m) not in moments],
                 "recoverability_scope": "payload_only", "recovery_used": False,
                 "supported_queries": ["parity_expectation_under_unary_spin_tilts"],
                 "recovery_route": "explicit_external_factor_resolver_only"},
    }
    metadata = {k: v for k, v in result.items() if k not in ("moments", "radii")}
    result["cost"] = costs(start, 16 * len(moments), metadata)
    result["cost"]["index_bytes"] = 8 * len(moments)
    result["cost"]["serialized_payload_bytes"] = len(json_bytes(result))
    return result


def _validate(view):
    if view.get("kind") != "boolean_moments":
        raise FlexorError("wrong_view_kind", "A boolean_moments view is required")
    axes = list(view.get("axes", []))
    if not axes or len(set(axes)) != len(axes) or len(axes) > 12:
        raise FlexorError("invalid_axes", "Unique binary axes within the state budget are required")
    if view.get("coordinate") != "spin_from_domain_index:2*i-1":
        raise FlexorError("coordinate_mismatch", "Moment coordinate convention is missing or incompatible")
    domains = view.get("domains", [])
    if len(domains) != len(axes) or any(len(d) != 2 or d[0] == d[1] for d in domains):
        raise FlexorError("invalid_domains", "Explicit ordered binary domains are required")
    moments, radii = view.get("moments", {}), view.get("radii", {})
    if not isinstance(moments, dict) or moments.get("0") != 1 or radii.get("0", 0) != 0:
        raise FlexorError("invalid_constant", "The constant moment must be exactly one with zero radius")
    for key, value in moments.items():
        try:
            mask = int(key)
            radius = radii.get(key, 0.0)
            valid = str(mask) == key and 0 <= mask < 2 ** len(axes) and math.isfinite(value) and abs(value) <= 1 + 1e-12 and math.isfinite(radius) and radius >= 0
        except (ValueError, TypeError):
            valid = False
        if not valid:
            raise FlexorError("invalid_moment", "Moment IDs, coefficients and radii must be valid finite numbers")
    if any(k not in moments for k in radii):
        raise FlexorError("orphan_radius", "Every stored radius must refer to a stored moment")
    return axes, moments, radii


def decode(view):
    axes, moments, radii = _validate(view)
    d = len(axes)
    if len(moments) != 2 ** d or any(r != 0 for r in radii.values()):
        raise FlexorError("missing_moments", "Exact decoding requires all moments with zero radius", "unsupported")
    walsh = np.empty(2 ** d)
    for mask in range(2 ** d):
        walsh[_reverse(mask, d)] = (-1) ** mask.bit_count() * moments[str(mask)]
    p = _fwht(walsh) / (2 ** d)
    if not np.isfinite(p).all() or p.min() < -1e-12 or abs(float(p.sum()) - 1) > 1e-10:
        raise FlexorError("infeasible_moments", "The complete moment vector does not decode to a probability distribution")
    roundoff_removed = float(-np.minimum(p, 0).sum())
    p = np.maximum(p, 0)
    p /= p.sum()
    return {"axes": axes, "domains": view["domains"], "probabilities": p.reshape((2,) * d).tolist(),
            "method": "payload_decode", "numerical_negative_mass_removed": roundoff_removed}


def _outlo(x):
    return float(np.nextafter(float(x), -math.inf))


def _outhi(x):
    return float(np.nextafter(float(x), math.inf))


def _plus(a, b):
    return (_outlo(a[0] + b[0]), _outhi(a[1] + b[1]))


def _times(a, b):
    vals = [a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1]]
    return (_outlo(min(vals)), _outhi(max(vals)))


def _field_terms(axes, fields, coordinates):
    if not isinstance(fields, dict):
        raise FlexorError("invalid_fields", "Evidence fields must map axis IDs to finite numbers")
    vals, etas, boundaries = {}, {}, False
    for name, value in fields.items():
        if name not in axes:
            raise FlexorError("unknown_axis", f"Unknown evidence axis {name}")
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            raise FlexorError("nonfinite_field", "Evidence fields must be finite numbers")
        if coordinates == "spin_eta":
            eta, t = float(value), math.tanh(value)
            if abs(t) == 1:
                raise FlexorError("saturated_tilt", "Finite field rounded to a hard boundary; use the exact factor backend", "needs_refinement")
        elif coordinates == "tanh":
            t = float(value)
            if abs(t) > 1:
                raise FlexorError("invalid_tanh_field", "Tanh fields lie in [-1,1]")
            eta = None if abs(t) == 1 else math.atanh(t)
            boundaries = boundaries or eta is None
        else:
            raise FlexorError("unknown_coordinates", "Fields use spin_eta or tanh coordinates")
        if t != 0:
            vals[axes.index(name)] = t
            etas[axes.index(name)] = eta
    ordered = sorted(vals)
    terms = []
    # Every rounded arithmetic step encloses its floating operands. For eta,
    # libm tanh gets an explicit engineering envelope, not a formal libm proof.
    for selectors in itertools.product((False, True), repeat=len(ordered)):
        mask, coefficient, interval = 0, 1.0, (1.0, 1.0)
        for take, i in zip(selectors, ordered):
            if take:
                t = vals[i]
                mask |= 1 << i
                coefficient *= t
                if coordinates == "spin_eta":
                    padding = 8 * np.spacing(abs(t) if t else 1.0)
                    ti = (max(-1.0, _outlo(t - padding)), min(1.0, _outhi(t + padding)))
                else:
                    ti = (t, t)
                interval = _times(interval, ti)
        terms.append((mask, coefficient, interval))
    return terms, vals, etas, boundaries


def _term_interval(key, moments, radii):
    if str(key) not in moments:
        return (-1.0, 1.0)
    m, r = moments[str(key)], radii.get(str(key), 0.0)
    if r == 0:
        return (m, m)
    return (max(-1.0, _outlo(m - r)), min(1.0, _outhi(m + r)))


def _finite_exp(log_value):
    if log_value > math.log(sys.float_info.max) or log_value < math.log(sys.float_info.min * sys.float_info.epsilon):
        return None
    return math.exp(log_value)


def query(view, query_axes, fields=None, *, coordinates="spin_eta", probability=False,
          current_anchor=None, log_constant=0.0):
    start = perf_counter()
    axes, moments, radii = _validate(view)
    stale = anchor_check(view, current_anchor)
    if stale:
        return stale
    q = _mask(query_axes, axes)
    if not math.isfinite(log_constant):
        raise FlexorError("invalid_likelihood_scale", "The likelihood log-scale constant must be finite")
    terms, tvals, etas, boundaries = _field_terms(axes, fields or {}, coordinates)
    required = sorted({mask for mask, _, _ in terms} | {q ^ mask for mask, _, _ in terms})
    missing = [m for m in required if str(m) not in moments]
    exact = not missing and not any(radii.get(str(m), 0.0) != 0 for m in required)
    dcenter = math.fsum(moments.get(str(s), 0) * t for s, t, _ in terms)
    ncenter = math.fsum(moments.get(str(q ^ s), 0) * t for s, t, _ in terms)
    dint, nint = (0.0, 0.0), (0.0, 0.0)
    for s, _, ti in terms:
        dint = _plus(dint, _times(_term_interval(s, moments, radii), ti))
        nint = _plus(nint, _times(_term_interval(q ^ s, moments, radii), ti))
    universal = (1.0, 1.0)
    for t in tvals.values():
        universal = _times(universal, (max(0.0, _outlo(1 - abs(t))), _outhi(1 + abs(t))))
    # Universal bound's arithmetic is outward; include tanh rounding allowance.
    eta_padding = 64 * sys.float_info.epsilon * max(1, len(tvals)) if coordinates == "spin_eta" else 0.0
    lo = max(0.0, dint[0], universal[0] - eta_padding)
    hi = min(dint[1], universal[1] + eta_padding)
    common = {"missing": missing, "required_masks": required,
              "loss": {"kind": "structural_ambiguity", "recoverability_scope": "payload_only", "recovery_used": False},
              "diagnostics": {"cost": {"elapsed_ms": (perf_counter() - start) * 1000, "moment_terms": len(terms)},
                              "numerics": "nextafter outward arithmetic; eta tanh padded 8 ulp; no formal libm certification",
                              "normalizer_kind": "cosh_scaled"}}
    if lo > hi or hi <= 0:
        return {**common, "status": "inconsistent", "payload": {}, "diagnostics": {**common["diagnostics"], "reason_code": "empty_normalizer_interval"}}
    if lo <= 0:
        return {**common, "status": "needs_refinement", "payload": {"denominator_interval": [lo, hi]}, "diagnostics": {**common["diagnostics"], "reason_code": "positive_normalizer_not_established"}}
    endpoints = [a / b for a in nint for b in (lo, hi)]
    interval = [max(-1.0, _outlo(min(endpoints))), min(1.0, _outhi(max(endpoints)))]
    if interval[0] > interval[1]:
        return {**common, "status": "inconsistent", "payload": {}, "diagnostics": {**common["diagnostics"], "reason_code": "incompatible_moment_bounds"}}
    value = None
    if exact:
        if dcenter <= 0 or not math.isfinite(ncenter / dcenter):
            return {**common, "status": "inconsistent", "payload": {}, "diagnostics": {**common["diagnostics"], "reason_code": "zero_normalizer"}}
        value = ncenter / dcenter
        if not -1 - 1e-10 <= value <= 1 + 1e-10:
            raise FlexorError("infeasible_moments", "Moments imply an expectation outside [-1,1]")
    if q == 0:
        value, interval, exact = 1.0, [1.0, 1.0], True
    answer_interval = [max(0.0, _outlo((interval[0] + 1) / 2)), min(1.0, _outhi((interval[1] + 1) / 2))] if probability else interval.copy()
    payload = {"kind": "probability" if probability else "parity_expectation", "query_mask": q,
               "interval": answer_interval, "expectation_interval": interval,
               "denominator_interval": [lo, hi], "denominator_center": dcenter}
    if value is not None:
        payload["value"] = (value + 1) / 2 if probability else value
        payload["expectation"] = value
    if not boundaries:
        log_cosh = math.fsum(abs(e) + math.log1p(math.exp(-2 * abs(e))) - math.log(2) for e in etas.values())
        payload["log_normalizer_interval"] = [math.log(lo) + log_cosh + log_constant, math.log(hi) + log_cosh + log_constant]
        if exact:
            payload["log_normalizer"] = math.log(dcenter) + log_cosh + log_constant
            payload["normalizer"] = _finite_exp(payload["log_normalizer"])
        payload["normalizer_scale"] = "original_likelihood_when_log_constant_supplied"
    else:
        payload["normalizer_scale"] = "hard_tilt_polynomial_only_no_finite_exponential_normalizer"
    return {**common, "status": "exact" if exact else "bounded", "payload": payload}


def likelihood_to_field(weights):
    if len(weights) != 2 or any(isinstance(w, bool) or not math.isfinite(w) or w <= 0 for w in weights):
        raise FlexorError("hard_or_invalid_likelihood", "Finite spin fields require two strictly positive likelihood weights; use finite inference for zeros", "unsupported")
    l0, l1 = map(math.log, weights)
    return {"eta": 0.5 * (l1 - l0), "log_constant": 0.5 * (l0 + l1), "coordinate": "spin"}


class FactorMomentResolver:
    """Explicit recovery capability; never serialized or enclosed in a view."""
    def __init__(self, component, source_ref, anchor):
        self.axes, self.domains, self.probabilities = binary_component(component)
        self.source_ref, self.anchor = source_ref, deepcopy(anchor)
        self.access_log = []
        self.source_digest = digest({"axes": self.axes, "domains": self.domains, "probabilities": self.probabilities.tolist()})

    def recover(self, mask, axes, anchor):
        start = perf_counter()
        item = {"source_ref": self.source_ref, "source_digest": self.source_digest, "mask": mask,
                "method": "model_recompute", "attempted": True, "resolved": False, "bytes_read": 0}
        self.access_log.append(item)
        if axes != self.axes or anchor != self.anchor:
            item["reason_code"] = "stale_recovery_source"
            raise FlexorError("stale_recovery_source", "Recovery axes/anchor do not match the retained factor", "stale")
        _mask(mask, axes)
        states = 2 * binary_states(len(axes)) - 1
        selected = [i for i in range(len(axes)) if mask & (1 << i)]
        feature = np.prod(states[:, selected], axis=1) if selected else np.ones(len(states))
        value = float(np.dot(self.probabilities.ravel(), feature))
        item.update(resolved=True, bytes_read=int(self.probabilities.nbytes), elapsed_ms=(perf_counter() - start) * 1000, value=value)
        return value


def refine(view, query_axes, fields=None, *, resolver=None, budget=1, tolerance=1e-9,
           probability=False, coordinates="spin_eta", current_anchor=None, log_constant=0.0):
    if not isinstance(budget, int) or budget < 0 or not math.isfinite(tolerance) or tolerance < 0:
        raise FlexorError("invalid_refinement_budget", "Recovery budget and tolerance must be nonnegative")
    updated = deepcopy(view)
    axes, _, _ = _validate(updated)
    q = _mask(query_axes, axes)
    terms, _, _, _ = _field_terms(axes, fields or {}, coordinates)
    opts = dict(coordinates=coordinates, probability=probability, current_anchor=current_anchor, log_constant=log_constant)
    result = query(updated, query_axes, fields, **opts)
    trace_start = len(resolver.access_log) if resolver is not None else 0
    recovered = []
    while resolver is not None and len(recovered) < budget and result["status"] in ("bounded", "needs_refinement"):
        interval = result["payload"].get("interval")
        if interval is not None and interval[1] - interval[0] <= tolerance:
            break
        missing = result.get("missing", [])
        if not missing:
            break
        # A transparent coefficient-influence baseline, not an optimal policy.
        scores = {m: sum(abs(t) for s, t, _ in terms if s == m or (q ^ s) == m) / max(1, resolver.probabilities.nbytes) for m in missing}
        chosen = sorted(missing, key=lambda m: (-scores[m], m))[0]
        value = resolver.recover(chosen, axes, updated.get("anchor", {}))
        updated["moments"][str(chosen)], updated["radii"][str(chosen)] = value, 0.0
        recovered.append(chosen)
        result = query(updated, query_axes, fields, **opts)
    log = deepcopy(resolver.access_log[trace_start:]) if resolver is not None else []
    result["loss"]["recovery_used"] = bool(recovered)
    result["loss"]["recovery_method"] = "model_recompute" if recovered else None
    result["diagnostics"]["recovery"] = {"attempts": len(log), "resolved": sum(x["resolved"] for x in log), "bytes_read": sum(x["bytes_read"] for x in log), "budget": budget}
    updated["loss"]["missing"] = [m for m in range(2 ** len(axes)) if str(m) not in updated["moments"]]
    updated["loss"]["recovery_used"] = bool(recovered)
    updated.setdefault("cost", {})["numeric_payload_bytes"] = 16 * len(updated["moments"])
    updated["cost"]["index_bytes"] = 8 * len(updated["moments"])
    updated["cost"]["recovered_numeric_and_index_bytes"] = 24 * len(recovered)
    updated["cost"]["serialized_payload_bytes"] = len(json_bytes({k:v for k,v in updated.items() if k != "cost"}))
    return {"result": result, "view": updated, "recovery": {"route_available": resolver is not None, "selected_masks": recovered, "access_log": log, "policy": "absolute_coefficient_influence_per_source_byte"}}


def payload_query(view, query_axes, fields=None, **query_kwargs):
    """Fresh subprocess with only the sparse payload and allowlisted query fields.

    Python import/runtime reads are allowed before installing the worker audit
    hook. Query-time file opening is denied and audited. This is not an OS sandbox.
    Temporary files/directories are retained: mission forbids destructive deletes.
    """
    allowed = {"coordinates", "probability", "current_anchor", "log_constant"}
    if set(query_kwargs) - allowed:
        raise FlexorError("unsupported_payload_argument", "Payload worker accepts only declared query arguments")
    forbidden = {"probabilities", "component", "archive", "source_path", "resolver", "raw_text", "oracle"}
    if forbidden & set(view):
        raise FlexorError("hidden_source_payload", "Payload-only view contains a forbidden source field")
    message = {"view": view, "query_axes": query_axes, "fields": fields or {}, "options": query_kwargs}
    working = tempfile.mkdtemp(prefix="flexor_payload_")
    env = {"PATH": os.defpath, "PYTHONPATH": str(Path(__file__).resolve().parents[2]), "PYTHONHASHSEED": "0", "OPENBLAS_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    start = perf_counter()
    process = subprocess.run([sys.executable, "-m", "flexor_v1.representations.payload_worker"], input=json_bytes(message), stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=working, env=env, timeout=30, check=False)
    if process.returncode != 0:
        raise FlexorError("payload_worker_failed", process.stderr.decode("utf-8", errors="replace")[-2000:], "failed")
    import json
    result = json.loads(process.stdout)
    result["worker"]["elapsed_ms"] = (perf_counter() - start) * 1000
    result["worker"]["input_bytes"] = len(json_bytes(message))
    result["worker"]["working_directory"] = working
    return result
