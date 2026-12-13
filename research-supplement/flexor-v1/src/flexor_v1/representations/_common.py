"""Validation shared by numerical views (no store, language or oracle access)."""
from __future__ import annotations

import hashlib
import json
import math
from time import perf_counter

import numpy as np

from flexor_v1.errors import FlexorError


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def binary_component(component):
    axes = list(component.get("axes", []))
    if not axes or len(set(axes)) != len(axes) or any(not isinstance(a, str) for a in axes):
        raise FlexorError("invalid_axes", "Unique nonempty binary axis IDs are required")
    if len(axes) > 12:
        raise FlexorError("state_budget", "Binary representations are capped at 4096 states", "unsupported")
    domains = component.get("domains", [[0, 1] for _ in axes])
    if isinstance(domains, dict):
        domains = [domains[a] for a in axes]
    domains = [list(d) for d in domains]
    if len(domains) != len(axes) or any(len(d) != 2 or d[0] == d[1] for d in domains):
        raise FlexorError("nonbinary_domain", "Moment and feature views need explicit binary domains", "unsupported")
    try:
        p = np.asarray(component["probabilities"], dtype=np.float64)
    except (KeyError, TypeError, ValueError) as exc:
        raise FlexorError("invalid_probabilities", str(exc)) from exc
    if p.size != 2 ** len(axes) or p.ndim not in (1, len(axes)):
        raise FlexorError("shape_mismatch", "Probabilities must match the ordered binary axes")
    if p.ndim != 1 and p.shape != (2,) * len(axes):
        raise FlexorError("shape_mismatch", "Probability tensor shape must be (2,)*dimension")
    if not np.isfinite(p).all() or np.min(p) < 0:
        raise FlexorError("invalid_probabilities", "Probabilities must be finite and nonnegative")
    total = math.fsum(p.ravel().tolist())
    if abs(total - 1) > 1e-10:
        raise FlexorError("unnormalized_distribution", "Probabilities must sum to one")
    p = (p / total).reshape((2,) * len(axes))
    return axes, domains, p


def binary_states(d):
    # Rows follow C-order flattening: axis zero is the most significant state bit.
    ids = np.arange(2 ** d, dtype=np.uint64)
    return ((ids[:, None] >> np.arange(d - 1, -1, -1, dtype=np.uint64)) & 1).astype(np.float64)


def anchor_check(view, current_anchor):
    if current_anchor is not None and view.get("anchor", {}) != current_anchor:
        return {"status": "stale", "payload": {}, "diagnostics": {"reason_code": "stale_anchor", "stored_anchor": view.get("anchor", {}), "current_anchor": current_anchor}, "loss": {"recovery_used": False}}
    return None


def costs(start, numeric_bytes, metadata):
    return {"elapsed_ms": (perf_counter() - start) * 1000, "numeric_payload_bytes": int(numeric_bytes), "metadata_bytes": len(json_bytes(metadata))}
