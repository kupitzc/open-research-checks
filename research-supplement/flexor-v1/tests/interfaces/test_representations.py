"""Meaningful representation boundaries with independently enumerated references.

Production modules never import this file or expected fixture answers. Check
receipts separate full-state evaluators from the deployed payload-only query.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path
import os

import numpy as np
import pytest
from scipy.linalg import expm

from flexor_v1.errors import FlexorError
from flexor_v1.representations import diffusion, moments, response

CHECKS = []
ROOT = Path(__file__).resolve().parents[2]


def _json(x):
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, np.generic):
        return x.item()
    return x


def equal(group, case, actual, expected, atol=1e-10):
    try:
        ok = bool(np.allclose(actual, expected, atol=atol, rtol=0))
    except (ValueError, TypeError):
        ok = actual == expected
    CHECKS.append({"group": group, "case": case, "actual": _json(actual), "expected": _json(expected), "absolute_tolerance": atol, "status": "passed" if ok else "failed"})
    assert ok, f"{case}: actual={actual}, expected={expected}"


def truth(group, case, actual):
    equal(group, case, bool(actual), True, 0)


@pytest.fixture(scope="session", autouse=True)
def receipt():
    yield
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = ROOT / "runs" / f"representations_checks_{stamp}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"time": stamp, "method": "independent_enumeration_and_algebra", "seed": 281123,
                               "checks": CHECKS, "passed": sum(c["status"] == "passed" for c in CHECKS),
                               "failed": sum(c["status"] == "failed" for c in CHECKS)}, indent=2, allow_nan=False))


def parity(sign):
    states = list(itertools.product((0, 1), repeat=3))
    probabilities = [.25 if math.prod(2 * b - 1 for b in s) == sign else 0.0 for s in states]
    return {"axes": ["a", "b", "c"], "domains": [[0, 1]] * 3, "probabilities": probabilities}


def direct(component, fields, query_mask, spin=True):
    states = list(itertools.product((0, 1), repeat=len(component["axes"])))
    p = np.asarray(component["probabilities"]).ravel().tolist()
    weights, values = [], []
    for state, prior in zip(states, p):
        chars = [2 * b - 1 for b in state] if spin else list(state)
        weights.append(prior * math.exp(sum(fields.get(a, 0) * chars[i] for i, a in enumerate(component["axes"]))))
        values.append(math.prod(chars[i] for i in range(len(state)) if query_mask & (1 << i)))
    return sum(w * x for w, x in zip(weights, values)) / sum(weights)


def test_i09_full_codec_seeded_and_invalid_positivity():
    rng = np.random.default_rng(281123)
    for dimension in range(1, 7):
        p = rng.dirichlet(np.ones(2 ** dimension))
        component = {"axes": [f"axis:{i}" for i in range(dimension)], "domains": [["no", "yes"]] * dimension, "probabilities": p.tolist()}
        encoded = moments.encode(component)
        actual = np.asarray(moments.decode(encoded)["probabilities"]).ravel()
        equal("I09", f"roundtrip_d{dimension}", actual, p, 2e-14)
        truth("I09", f"no_original_state_d{dimension}", "probabilities" not in encoded)
    invalid = moments.encode({"axes": ["a", "b"], "domains": [[0, 1]] * 2, "probabilities": [.25] * 4})
    invalid["moments"].update({"1": 1.0, "2": 1.0, "3": -1.0})
    with pytest.raises(FlexorError, match="probability distribution"):
        moments.decode(invalid)
    truth("I09", "infeasible_full_moments_rejected", True)


def test_i10_dependence_exact_and_marginal_only_bounds():
    for sign, p in [(1, [.45, .05, .05, .45]), (-1, [.05, .45, .45, .05])]:
        component = {"axes": ["a", "b"], "domains": [[0, 1]] * 2, "probabilities": p}
        expected = .82 if sign == 1 else .18
        exact = moments.query(moments.encode(component), ["a"], {"b": .8}, coordinates="tanh", probability=True)
        equal("I10", f"exact_dependence_{sign}", exact["payload"]["value"], expected)
        sparse = moments.encode(component, 1)
        bound = moments.query(sparse, ["a"], {"b": .8}, coordinates="tanh", probability=True)
        equal("I10", f"marginal_bounds_{sign}", bound["payload"]["interval"], [.1, .9])
        truth("I10", f"no_independence_point_{sign}", "value" not in bound["payload"] and bound["status"] == "bounded")
        hard = moments.query(sparse, ["a"], {"b": 1}, coordinates="tanh", probability=True)
        equal("I10", f"hard_bounds_{sign}", hard["payload"]["interval"], [0, 1])


def test_i11_exact_update_all_masks_and_likelihood_scale():
    for sign in (-1, 1):
        component = parity(sign)
        full = moments.encode(component)
        fields = {"a": math.atanh(.6), "b": math.atanh(.8)}
        for mask in range(8):
            actual = moments.query(full, mask, fields)
            equal("I11", f"symmetric_difference_sign{sign}_mask{mask}", actual["payload"]["value"], direct(component, fields, mask))
        c = moments.query(full, ["c"], {"a": .6, "b": .8}, coordinates="tanh", probability=True)
        equal("I11", f"parity_probability_{sign}", c["payload"]["value"], .74 if sign == 1 else .26)
    component = {"axes": ["b"], "domains": [[0, 1]], "probabilities": [.5, .5]}
    converted = moments.likelihood_to_field([.1, .9])
    q = moments.query(moments.encode(component), ["b"], {"b": converted["eta"]}, log_constant=converted["log_constant"])
    equal("I11", "original_likelihood_normalizer", q["payload"]["normalizer"], .5)
    equal("I11", "coordinate_half_log_ratio", converted["eta"], .5 * math.log(9))
    with pytest.raises(FlexorError):
        moments.likelihood_to_field([0, 1])
    truth("I11", "hard_zero_not_logged", True)


def test_i12_missing_moment_refinement_costs_and_no_source():
    for sign in (-1, 1):
        component = parity(sign)
        anchor = {"belief": 4, "basis": 1, "model": 2}
        first = moments.encode(component, 1, anchor)
        second = moments.encode(component, 2, anchor)
        fields = {"a": .6, "b": .8}
        f = moments.query(first, ["c"], fields, coordinates="tanh")
        equal("I12", f"first_order_bound_{sign}", f["payload"]["interval"], [-1, 1])
        without = moments.refine(second, ["c"], fields, coordinates="tanh", resolver=None, budget=10)
        equal("I12", f"archive_absent_bound_{sign}", without["result"]["payload"]["interval"], [-.48, .48])
        truth("I12", f"archive_absent_reads_{sign}", not without["recovery"]["access_log"])
        resolver = moments.FactorMomentResolver(component, f"source:parity{sign}", anchor)
        recovered = moments.refine(second, ["c"], fields, coordinates="tanh", resolver=resolver, budget=1)
        equal("I12", f"recovered_mean_{sign}", recovered["result"]["payload"]["value"], sign * .48)
        equal("I12", f"recovered_mask_{sign}", recovered["recovery"]["selected_masks"], [7])
        equal("I12", f"charged_bytes_{sign}", resolver.access_log[0]["bytes_read"], 64)
        truth("I12", f"recompute_not_decode_{sign}", resolver.access_log[0]["method"] == "model_recompute")
        truth("I12", f"source_original_view_unchanged_{sign}", "7" not in second["moments"])
        stale = moments.query(second, ["c"], fields, coordinates="tanh", current_anchor={"belief": 5})
        truth("I12", f"stale_anchor_{sign}", stale["status"] == "stale")
    with pytest.raises(FlexorError) as exc:
        moments.query(first, ["c"], {"a": 1000})
    truth("I12", "saturated_eta_needs_factor_fallback", exc.value.status == "needs_refinement")


def test_i12_random_interval_containment():
    rng = np.random.default_rng(627)
    for i in range(30):
        component = {"axes": ["a", "b", "c", "d"], "domains": [[0, 1]] * 4, "probabilities": rng.dirichlet(np.ones(16)).tolist()}
        fields = dict(zip(component["axes"][:3], rng.uniform(-1.5, 1.5, 3)))
        mask = int(rng.integers(1, 16))
        reference = direct(component, fields, mask)
        result = moments.query(moments.encode(component, int(rng.integers(1, 4))), mask, fields)
        lo, hi = result["payload"]["interval"]
        truth("I12", f"random_containment_{i}", lo <= reference + 1e-13 and hi >= reference - 1e-13)


def test_i13_response_derivatives_vs_finite_differences():
    h = 1e-4
    for sign in (-1, 1):
        component = parity(sign)
        view = response.build(component)
        equal("I13", f"baseline_{sign}", view["baseline"], [.5] * 3)
        equal("I13", f"first_response_{sign}", view["jacobian"], np.eye(3) / 4)
        equal("I13", f"second_response_{sign}", view["hessian"][2][0][1], sign / 8)
        j = np.asarray(view["jacobian"])
        truth("I13", f"conjugate_covariance_psd_{sign}", np.linalg.eigvalsh(j).min() >= -1e-12 and np.allclose(j, j.T))
        for i, axis in enumerate(component["axes"]):
            plus = direct(component, {axis: h}, 1 << i, spin=False)
            minus = direct(component, {axis: -h}, 1 << i, spin=False)
            equal("I13", f"first_difference_{sign}_{axis}", (plus - minus) / (2 * h), j[i, i], 1e-8)
        mixed = sum(sa * sb * direct(component, {"a": sa * h, "b": sb * h}, 4, spin=False) for sa, sb in itertools.product((-1, 1), repeat=2)) / (4 * h * h)
        equal("I13", f"mixed_second_difference_{sign}", mixed, sign / 8, 1e-8)


def test_i14_validity_before_exact_target_and_stale_versions(monkeypatch):
    for sign in (-1, 1):
        component = parity(sign)
        view = response.build(component, anchor={"belief": 1, "basis": 1})
        delta = {"a": math.log(9), "b": math.log(9)}
        q = response.evaluate(view, delta, order=2)
        truth("I14", f"quadratic_refused_{sign}", q["status"] == "needs_refinement" and "value" not in q["payload"])
        equal("I14", f"quadratic_exploratory_{sign}", q["payload"]["exploratory_value"][2], .5 + sign * math.log(9) ** 2 / 8)
        exact = response.exact_tilt(component, delta)
        equal("I14", f"exact_tilt_probability_{sign}", exact["means"][2], .82 if sign == 1 else .18)
        stale = response.evaluate(view, {"a": .001}, current_anchor={"belief": 2, "basis": 1})
        truth("I14", f"stale_rejected_{sign}", stale["status"] == "stale")
        # The deployed decision still works when exact-target access is impossible.
        monkeypatch.setattr(response, "exact_tilt", lambda *a, **k: (_ for _ in ()).throw(AssertionError("hidden oracle")))
        small = response.evaluate(view, {"a": .01, "b": -.01}, tolerance=.001, current_anchor=view["anchor"])
        truth("I14", f"small_without_oracle_{sign}", small["status"] == "approximate" and not small["diagnostics"]["exact_target_consulted"])
        for idx in range(3):
            truth("I14", f"remainder_contains_exact_{sign}_{idx}", abs(small["payload"]["value"][idx] - direct(component, {"a": .01, "b": -.01}, 1 << idx, spin=False)) <= small["payload"]["absolute_error_bound"][idx])
        monkeypatch.undo()
    spin_view = response.build(parity(1), coordinates="spin")
    spin = response.evaluate(spin_view, [.01, -.02, 0], tolerance=.01)
    equal("I14", "spin_range_bound", spin["payload"]["absolute_error_bound"], [4 * .03 ** 2] * 3)


def test_i15_view_rebuild_is_pure_computation():
    component = parity(1)
    before = json.dumps(component, sort_keys=True)
    a = moments.encode(component, 2)
    response.build(component)
    diffusion.route([{"id": "factor", "refs": ["a", "b", "c"], "family": "factor"}, {"id": "a"}, {"id": "b"}, {"id": "c"}], ["a"])
    b = moments.encode(component, 2)
    equal("I15", "view_moments_repeat", list(a["moments"].values()), list(b["moments"].values()))
    truth("I15", "component_unmodified", before == json.dumps(component, sort_keys=True))


def test_i16_graph_spectrum_full_inverse_heat_and_permutation():
    l = np.array([[1, -1], [-1, 1]])
    values, basis = np.linalg.eigh(l)
    f = np.array([1., 0.])
    equal("I16", "laplacian_eigenvalues", values, [0, 2])
    equal("I16", "full_transform_inverse", basis @ (basis.T @ f), f)
    coarse = basis[:, :1] @ basis[:, :1].T @ f
    equal("I16", "coarse_decode", coarse, [.5, .5])
    equal("I16", "coarse_error_squared", float(np.sum((f - coarse) ** 2)), .5)
    heat = expm(-math.log(2) / 2 * l) @ f
    equal("I16", "heat_propagation", heat, [.75, .25])
    w = np.array([[0, 1, .2, 0], [1, 0, .4, .5], [.2, .4, 0, 1], [0, .5, 1, 0]])
    h = diffusion.build(w, ["a", "b", "c", "d"], levels=3, rtol=.2)
    permutation = np.array([2, 0, 3, 1])
    hp = diffusion.build(w[permutation][:, permutation], [h["node_ids"][i] for i in permutation], levels=3, rtol=.2)
    for level, permuted in zip(h["levels"], hp["levels"]):
        b = np.asarray(level["B"])
        bp = np.asarray(permuted["B"])
        equal("I16", f"projector_permutation_level{level['level']}", bp @ bp.T, (b @ b.T)[permutation][:, permutation], 1e-9)
        equal("I16", f"operator_permutation_level{level['level']}", bp @ np.asarray(permuted["C"]) @ bp.T, (b @ np.asarray(level["C"]) @ b.T)[permutation][:, permutation], 1e-9)


def test_i17_hierarchy_actual_ranks_reconstruction_and_no_compression():
    # A four-leaf Haar basis is an independent positive control.
    haar = np.array([[.5, .5, 1 / math.sqrt(2), 0], [.5, .5, -1 / math.sqrt(2), 0], [.5, -.5, 0, 1 / math.sqrt(2)], [.5, -.5, 0, -1 / math.sqrt(2)]])
    f = np.array([1., 1., 0., 0.])
    coeff = haar.T @ f
    equal("I17", "haar_root_and_details", coeff, [1, 1, 0, 0])
    coarse = haar[:, :1] @ coeff[:1]
    equal("I17", "haar_coarse", coarse, [.5] * 4)
    equal("I17", "haar_error_squared", np.sum((coarse - f) ** 2), 1)
    equal("I17", "haar_block_recovery", haar[:, :2] @ coeff[:2], f)
    w = np.ones((4, 4)) - np.eye(4)
    hierarchy = diffusion.build(w, levels=3, rtol=.2)
    truth("I17", "actual_multi_level_arrays", len(hierarchy["levels"]) >= 2 and hierarchy["compression_occurred"])
    encoded = diffusion.encode_signal(hierarchy, f)
    reconstructed = diffusion.decode_signal(hierarchy, encoded)
    equal("I17", "hierarchy_full_reconstruction", reconstructed["signal"], f, 1e-9)
    for level in hierarchy["levels"]:
        equal("I17", f"orthogonality_{level['level']}", level["orthogonality_error"], 0, 1e-9)
        truth("I17", f"residual_recorded_{level['level']}", level["operator_residual_fro"] >= 0)
    no_compression = diffusion.build(np.zeros((3, 3)), levels=3)
    equal("I17", "isolated_identity_ranks", no_compression["ranks"], [3, 3, 3, 3])
    truth("I17", "no_false_compression_claim", not no_compression["compression_occurred"] and not no_compression["loss"]["full_view_is_compression"])
    transported = diffusion.transport(haar[:, :2], haar[:, :1], [1, 1])
    equal("I17", "transport_coefficient", transported["coefficients"], [1])
    equal("I17", "transport_projection_error", transported["projection_error_squared"], 1)
    stale = deepcopy(encoded)
    stale["basis_version"] = "changed"
    with pytest.raises(FlexorError):
        diffusion.decode_signal(hierarchy, stale)
    truth("I17", "stale_signal_rejected", True)
    for rho in [.9, -.9]:
        covariance = np.array([[1, rho], [rho, 1]])
        readout = np.array([1., -1.])
        equal("I17", f"cross_term_mse_{rho}", readout @ covariance @ readout, 2 - 2 * rho)


def test_i17_routing_incidence_and_ablation():
    records = [{"id": "parity", "refs": ["a", "b", "c"], "family": "factor"}, {"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "preference", "refs": ["a"], "family": "norm"}]
    enabled = diffusion.route(records, ["b"], enabled=True)
    disabled = diffusion.route(records, ["b"], enabled=False)
    truth("I17", "nary_node_retained", "parity" in enabled["graph"]["node_ids"] and len(enabled["graph"]["edges"]) == 3)
    truth("I17", "norm_not_evidence_affinity", enabled["graph"]["omitted_families"][0]["family"] == "norm")
    truth("I17", "routing_complete_ablation", set(enabled["ordered_ids"]) == set(disabled["ordered_ids"]))
    truth("I17", "routing_cost_charged", enabled["cost"]["numeric_payload_bytes"] > 0 and disabled["cost"]["numeric_payload_bytes"] == 0)
    truth("I17", "routing_changes_work_order", enabled["ordered_ids"] != disabled["ordered_ids"])


def test_i24_payload_only_fresh_worker_and_recovery_separation():
    a = moments.encode(parity(1), 2, {"belief": 1})
    b = moments.encode(parity(-1), 2, {"belief": 1})
    equal("I24", "indistinguishable_sparse_coefficients", list(a["moments"].values()), list(b["moments"].values()))
    for sign, view in [(1, a), (-1, b)]:
        result = moments.payload_query(view, ["c"], {"a": .6, "b": .8}, coordinates="tanh", probability=True)
        equal("I24", f"payload_only_probability_bounds_{sign}", result["payload"]["interval"], [.26, .74])
        truth("I24", f"fresh_process_{sign}", result["worker"]["pid"] != os.getpid())
        truth("I24", f"no_source_access_{sign}", result["worker"]["source_reads"] == 0 and not result["worker"]["query_time_access_log"])
        truth("I24", f"costs_included_{sign}", result["worker"]["input_bytes"] > 0 and view["cost"]["numeric_payload_bytes"] > 0 and view["cost"]["metadata_bytes"] > 0)
        truth("I24", f"sandbox_limit_disclosed_{sign}", "not_OS_sandbox" in result["worker"]["isolation"])
    malicious = deepcopy(a)
    malicious["probabilities"] = parity(1)["probabilities"]
    with pytest.raises(FlexorError):
        moments.payload_query(malicious, ["c"])
    truth("I24", "full_state_not_admitted_to_payload_worker", True)


def test_i11_against_supplied_independent_rational_fixtures():
    import runpy
    expected = json.loads((ROOT / "fixtures" / "expected_values.json").read_text())["fixtures"]
    # Import oracle definitions without invoking its file-writing main function.
    oracle = runpy.run_path(str(ROOT / "fixtures" / "verify_expected_values.py"), run_name="independent_fixture_oracle")
    truth("I11", "supplied_parity_oracle_reproduced_unchanged", oracle["parity_fixture"]() == expected["three_spin_parity"])
    truth("I10", "supplied_two_bit_oracle_reproduced_unchanged", oracle["two_bit_fixture"]() == expected["two_bit_dependence"])
    parity_fixture = expected["three_spin_parity"]
    fields = {axis: value["decimal"] for axis, value in parity_fixture["tanh_evidence_fields"].items()}
    for world in parity_fixture["worlds"]:
        component = {"axes": parity_fixture["variables"], "domains": [parity_fixture["domain"]] * 3, "probabilities": [value["decimal"] for value in world["prior_cells"]]}
        view = moments.encode(component)
        for q in world["all_queries"]:
            computed = moments.query(view, q["query_variables"], fields, coordinates="tanh")
            equal("I11", f"rational_fixture_sign{world['parity_sign']}_{q['query_variables']}", computed["payload"]["value"], q["updated_moment"]["decimal"])
