"""Diffusion-inspired dyadic projection hierarchy over a declared local graph.

This is a dense educational range decomposition, not the localized diffusion-
wavelet algorithm. The graph is routing structure; its values are never Bayesian
likelihoods. Keeping all complements is an invertible change of basis and its
storage is charged separately from a coarse-only projection.
"""
from __future__ import annotations

import math
from time import perf_counter
import numpy as np
from flexor_v1.errors import FlexorError
from ._common import digest, json_bytes


def _matrix(value, name):
    try:
        a = np.asarray(value, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise FlexorError("invalid_matrix", f"{name}: {exc}") from exc
    if a.ndim != 2 or not np.isfinite(a).all():
        raise FlexorError("invalid_matrix", f"{name} must be a finite matrix")
    return a


def build(adjacency, node_ids=None, *, levels=3, atol=1e-10, rtol=0.05, graph_version=1):
    start = perf_counter()
    w = _matrix(adjacency, "adjacency")
    n = len(w)
    if w.shape != (n, n) or n == 0 or n > 256:
        raise FlexorError("graph_budget", "A square local graph with 1..256 nodes is required", "unsupported")
    if np.min(w) < 0 or not np.allclose(w, w.T, rtol=0, atol=1e-12):
        raise FlexorError("invalid_graph", "Adjacency must be symmetric and nonnegative")
    if not isinstance(levels, int) or isinstance(levels, bool) or not 1 <= levels <= 10:
        raise FlexorError("invalid_levels", "Hierarchy requires 1..10 bounded levels")
    if not all(math.isfinite(x) and x >= 0 for x in (atol, rtol)) or rtol >= 1 or atol >= 1:
        raise FlexorError("invalid_tolerance", "Hierarchy thresholds must be nonnegative and below one")
    node_ids = list(node_ids) if node_ids is not None else [f"node:{i}" for i in range(n)]
    if len(node_ids) != n or len(set(node_ids)) != n or any(not isinstance(x, str) for x in node_ids):
        raise FlexorError("invalid_node_order", "Unique node IDs must match adjacency rows")
    effective = (w + w.T) / 2
    isolates = np.flatnonzero(effective.sum(axis=1) == 0)
    effective[isolates, isolates] = 1.0
    degrees = effective.sum(axis=1)
    invroot = 1 / np.sqrt(degrees)
    s = invroot[:, None] * effective * invroot[None, :]
    t = (np.eye(n) + s) / 2
    spectrum = np.linalg.eigvalsh(t)
    if spectrum.min() < -1e-10 or spectrum.max() > 1 + 1e-10:
        raise FlexorError("invalid_diffusion_spectrum", "Lazy normalized operator is not a contraction")
    b, c = np.eye(n), t.copy()
    stored = []
    numeric_bytes = w.nbytes + effective.nbytes + t.nbytes + degrees.nbytes
    for j in range(levels):
        eigs, eigvecs = np.linalg.eigh((c + c.T) / 2)
        order = np.argsort(eigs)[::-1]
        eigs, eigvecs = eigs[order], eigvecs[:, order]
        threshold = max(atol, rtol * float(np.max(np.abs(eigs))))
        kept = eigs > threshold
        q, r = eigvecs[:, kept], eigvecs[:, ~kept]
        if q.shape[1] == 0:
            raise FlexorError("stationary_mode_lost", "Threshold would remove the entire diffusion range")
        detail = b @ r
        next_b = b @ q
        next_c = q.T @ (c @ c) @ q
        next_c = (next_c + next_c.T) / 2
        power = 2 ** (j + 1)
        exact_operator = np.linalg.matrix_power(t, power)
        decoded_operator = next_b @ next_c @ next_b.T
        local_range_residual = float(np.linalg.norm(c - q @ q.T @ c, ord="fro"))
        operator_residual = float(np.linalg.norm(exact_operator - decoded_operator, ord="fro"))
        level = {"level": j, "input_rank": int(c.shape[0]), "rank": int(q.shape[1]), "detail_rank": int(r.shape[1]),
                 "operator_power": power, "threshold": threshold, "eigenvalues": eigs.tolist(),
                 "Q": q.tolist(), "R": r.tolist(), "B": next_b.tolist(), "C": next_c.tolist(),
                 "D": detail.tolist(), "range_residual_fro": local_range_residual,
                 "operator_residual_fro": operator_residual,
                 "orthogonality_error": float(np.linalg.norm(next_b.T @ next_b - np.eye(next_b.shape[1]), ord="fro"))}
        stored.append(level)
        numeric_bytes += sum(a.nbytes for a in (q, r, next_b, next_c, detail, eigs))
        b, c = next_b, next_c
    graph_digest = digest({"node_ids": node_ids, "adjacency": w.tolist(), "graph_version": graph_version})
    basis_version = digest({"graph": graph_digest, "levels": levels, "atol": atol, "rtol": rtol, "algorithm": "lazy-dyadic-eigh-v1"})
    result = {"kind": "diffusion_view", "schema_version": "1.0.0", "node_ids": node_ids,
              "adjacency": w.tolist(), "effective_adjacency": effective.tolist(), "degrees": degrees.tolist(), "T": t.tolist(),
              "operator": "T=(I+D^(-1/2)WD^(-1/2))/2; C_next=Q.T@(C@C)@Q",
              "isolated_nodes": [node_ids[i] for i in isolates], "isolate_convention": "unit_self_loop",
              "graph_version": graph_version, "graph_digest": graph_digest, "basis_version": basis_version,
              "levels": stored, "final_basis": b.tolist(), "final_operator": c.tolist(),
              "dtype": "float64", "ranks": [n] + [x["rank"] for x in stored],
              "compression_occurred": any(x["rank"] < x["input_rank"] for x in stored),
              "loss": {"all_details_retained": True, "full_view_is_compression": False,
                       "coarse_only_projection_rank": int(b.shape[1]), "truth_semantics": "none_routing_only",
                       "missing_if_details_discarded": "orthogonal_graph_signal_components", "recoverability_scope": "payload_only"},
              "cost": {"elapsed_ms": (perf_counter() - start) * 1000, "numeric_payload_bytes": int(numeric_bytes),
                       "coarse_decoder_bytes": int(b.nbytes + c.nbytes), "uncompressed_operator_bytes": int(t.nbytes),
                       "all_basis_and_detail_storage_charged": True}}
    result["cost"]["metadata_bytes"] = len(json_bytes({k: v for k, v in result.items() if k not in ("adjacency", "effective_adjacency", "degrees", "T", "levels", "final_basis", "final_operator")}))
    result["cost"]["serialized_bytes"] = len(json_bytes(result))
    return result


def _signal(hierarchy, signal):
    if hierarchy.get("kind") != "diffusion_view":
        raise FlexorError("wrong_view_kind", "A diffusion hierarchy is required")
    n = len(hierarchy["node_ids"])
    if isinstance(signal, dict):
        if set(signal) - set(hierarchy["node_ids"]):
            raise FlexorError("unknown_node", "Signal references an unknown graph node")
        signal = [signal.get(node, 0.0) for node in hierarchy["node_ids"]]
    signal = np.asarray(signal, dtype=float)
    if signal.shape != (n,) or not np.isfinite(signal).all():
        raise FlexorError("invalid_signal", "Finite signal must match the stored node order")
    return signal


def encode_signal(hierarchy, signal):
    start = perf_counter()
    f = _signal(hierarchy, signal)
    b = np.asarray(hierarchy["final_basis"])
    coarse = b.T @ f
    details = [np.asarray(level["D"]).T @ f for level in hierarchy["levels"]]
    coarse_decode = b @ coarse
    full_decode = coarse_decode.copy()
    for level, coeff in zip(hierarchy["levels"], details):
        full_decode += np.asarray(level["D"]) @ coeff
    return {"kind": "diffusion_signal", "basis_version": hierarchy["basis_version"], "node_ids": hierarchy["node_ids"],
            "coarse": coarse.tolist(), "details": [d.tolist() for d in details],
            "reconstruction_error_squared": float(np.sum((f - full_decode) ** 2)),
            "coarse_only_error_squared": float(np.sum((f - coarse_decode) ** 2)),
            "cost": {"elapsed_ms": (perf_counter() - start) * 1000, "all_coefficients_bytes": int(coarse.nbytes + sum(x.nbytes for x in details)),
                     "coarse_coefficients_bytes": int(coarse.nbytes), "decoder_bytes": hierarchy["cost"]["numeric_payload_bytes"]}}


def decode_signal(hierarchy, encoded, include_details=True):
    if encoded.get("basis_version") != hierarchy.get("basis_version") or encoded.get("node_ids") != hierarchy.get("node_ids"):
        raise FlexorError("stale_basis", "Signal coefficients do not match the graph/basis version", "stale")
    b = np.asarray(hierarchy["final_basis"], dtype=float)
    coarse = np.asarray(encoded["coarse"], dtype=float)
    if coarse.shape != (b.shape[1],) or not np.isfinite(coarse).all():
        raise FlexorError("invalid_coefficients", "Coarse coefficients do not match final basis")
    f = b @ coarse
    if include_details:
        if len(encoded.get("details", [])) != len(hierarchy["levels"]):
            raise FlexorError("missing_details", "Full reconstruction requires every detail level", "unsupported")
        for level, coeff in zip(hierarchy["levels"], encoded["details"]):
            d = np.asarray(level["D"], dtype=float)
            a = np.asarray(coeff, dtype=float)
            if a.shape != (d.shape[1],) or not np.isfinite(a).all():
                raise FlexorError("invalid_coefficients", "Detail coefficients do not match basis")
            f += d @ a
    return {"node_ids": hierarchy["node_ids"], "signal": f.tolist(), "method": "payload_decode", "include_details": bool(include_details)}


def transport(old_basis, new_basis, coefficients):
    old, new = _matrix(old_basis, "old_basis"), _matrix(new_basis, "new_basis")
    if old.shape[0] != new.shape[0]:
        raise FlexorError("basis_dimension_mismatch", "Transport requires the same ambient coordinates")
    if not np.allclose(old.T @ old, np.eye(old.shape[1]), atol=1e-10) or not np.allclose(new.T @ new, np.eye(new.shape[1]), atol=1e-10):
        raise FlexorError("nonorthonormal_basis", "Transport requires orthonormal retained bases")
    a = np.asarray(coefficients, dtype=float)
    if a.shape != (old.shape[1],) or not np.isfinite(a).all():
        raise FlexorError("invalid_coefficients", "Transport coefficients must match old basis")
    signal = old @ a
    projected = new.T @ signal
    residual = signal - new @ projected
    return {"coefficients": projected.tolist(), "projection_residual": residual.tolist(), "projection_error_squared": float(residual @ residual), "method": "basis_projection_not_source_recovery"}


def incidence_graph(records):
    """Keep each relation/factor as a node; edges encode incidence, not truth."""
    if isinstance(records, dict):
        records = list(records.values())
    records = list(records)
    ids = [r["id"] for r in records]
    if len(ids) != len(set(ids)) or any(not isinstance(x, str) for x in ids):
        raise FlexorError("duplicate_graph_node", "Incidence record IDs must be unique strings")
    families = {"factor": 1.0, "model": 1.0, "dependency": 1.0, "observation": 0.8, "relation": 0.5, "mechanism": 0.75, "reference": 0.25,
                "finite_observation": 0.8, "gaussian_observation": 0.8, "regression_observation": 0.8,
                "gaussian_model": 1.0, "regression_model": 1.0, "mechanism_instance": 0.75,
                "belief_component": 1.0, "gaussian_state": 1.0, "parameter_posterior": 1.0,
                "forecast": 1.0, "boolean_moments": 0.5, "response_cache": 0.5}
    omitted = []
    edges = []
    all_ids = set(ids)
    for record in records:
        family = record.get("family", "dependency")
        if family not in families:
            omitted.append({"id": record["id"], "family": family, "reason": "family_not_declared_for_diffusion"})
            continue
        refs = record.get("refs", record.get("axes", []))
        if not refs and "arguments" in record:
            refs = [x.get("ref", x.get("target")) for x in record["arguments"]]
        if any(not isinstance(x, str) or not x for x in refs):
            raise FlexorError("invalid_incidence_reference", "Incidence references must be nonempty IDs")
        for ref in sorted(set(refs)):
            all_ids.add(ref)
            if ref != record["id"]:
                edges.append({"from": record["id"], "to": ref, "family": family, "weight": families[family]})
    node_ids = sorted(all_ids)
    if len(node_ids) > 256:
        raise FlexorError("graph_budget", "Local incidence graph exceeds 256 nodes", "unsupported")
    index = {node: i for i, node in enumerate(node_ids)}
    w = np.zeros((len(node_ids),) * 2)
    for edge in edges:
        i, j = index[edge["from"]], index[edge["to"]]
        w[i, j] += edge["weight"]
        w[j, i] += edge["weight"]
    return {"adjacency": w.tolist(), "node_ids": node_ids, "edges": edges, "omitted_families": omitted,
            "semantics": "undirected_weighted_incidence_for_routing_only; hyperedge_nodes_retained", "family_weights": families}


def rank_nodes(hierarchy, seeds, *, steps=2):
    if not isinstance(steps, int) or steps < 0:
        raise FlexorError("invalid_diffusion_step", "Routing scale must be a nonnegative integer")
    if not isinstance(seeds, dict):
        seeds = {node: 1.0 for node in seeds}
    signal = _signal(hierarchy, seeds)
    if np.min(signal) < 0:
        raise FlexorError("negative_routing_seed", "Routing seeds must be nonnegative")
    if steps == 0:
        scores = signal
        power = 0
    else:
        level = hierarchy["levels"][min(steps, len(hierarchy["levels"])) - 1]
        b, c = np.asarray(level["B"]), np.asarray(level["C"])
        scores = b @ c @ b.T @ signal
        power = level["operator_power"]
    ranked = sorted(zip(hierarchy["node_ids"], scores.tolist()), key=lambda item: (-item[1], item[0]))
    return {"ordered_ids": [x[0] for x in ranked], "scores": [{"id": a, "score": b} for a, b in ranked],
            "operator_power": power, "candidate_coverage": "all_nodes; ranking_never_suppresses_required_dependencies",
            "score_semantics": "projected_diffusion_affinity_not_probability"}


def route(records, seeds, enabled=True, **kwargs):
    start = perf_counter()
    graph = incidence_graph(records)
    if not graph["node_ids"]:
        return {"ordered_ids": [], "hierarchy": None, "enabled": bool(enabled), "cost": {"elapsed_ms": (perf_counter() - start) * 1000}}
    if not enabled:
        return {"ordered_ids": graph["node_ids"], "hierarchy": None, "enabled": False,
                "candidate_coverage": "all_nodes", "cost": {"elapsed_ms": (perf_counter() - start) * 1000, "numeric_payload_bytes": 0}}
    hierarchy = build(graph["adjacency"], graph["node_ids"], **kwargs)
    ranked = rank_nodes(hierarchy, seeds)
    return {**ranked, "hierarchy": hierarchy, "graph": graph, "enabled": True,
            "cost": {"elapsed_ms": (perf_counter() - start) * 1000, "numeric_payload_bytes": hierarchy["cost"]["numeric_payload_bytes"], "metadata_bytes": hierarchy["cost"]["metadata_bytes"]}}
