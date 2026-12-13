"""Executed fixed state-space template reuse through the persistent public API."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import time

import numpy as np

from .errors import FlexorError
from .inference import mechanisms, temporal
from .util import digest, dumps


def extend_process_reuse(t):
    """Extend a demonstrations.Trace without changing its regression example.

    This template has a declared point-mass parameter prior. Its transition and
    noise matrices are stipulated, not learned from the held-out trajectory.
    Reuse is a versioned model snapshot; it does not create a live parameter link.
    """
    source_model = {"initial_mean": [4.0], "initial_cov": [[0.09]], "A": [[1.0]], "Q": [[0.01]],
                    "H": [[1.0]], "R": [[0.04]], "start_time": 0, "step": 1.0, "unit": "m",
                    "timestep_unit": "s", "axes": ["source_position"], "measurement_axes": ["source_sensor"]}
    roles = {"source_position": {"type": "quantity", "unit": "m", "direction": "state"},
             "source_sensor": {"type": "quantity", "unit": "m", "direction": "output"}}
    targets = {"unfamiliar_displacement": copy.deepcopy(roles["source_position"]),
               "unfamiliar_gauge": copy.deepcopy(roles["source_sensor"])}
    mapping = {"source_position": "unfamiliar_displacement", "source_sensor": "unfamiliar_gauge"}
    template = {"id": "fixed_random_walk_template", "version": 3, "family": "linear_gaussian", "roles": roles,
                "model": source_model,
                "parameter_prior": {"kind": "point_mass", "parameters": {k: source_model[k] for k in ("A", "Q", "H", "R")},
                    "interpretation": "Fixed stipulated transition/measurement/noise parameters; no transition-parameter learning"},
                "state_prior": {"kind": "Gaussian", "mean": source_model["initial_mean"], "covariance": source_model["initial_cov"]},
                "predictive_interface": "temporal.replay followed by temporal.forecast"}
    started = time.perf_counter_ns()
    instance = mechanisms.instantiate(template, targets, mapping, share_parameters=True,
        assumption="The unfamiliar coordinate names denote a process with the same fixed A, Q, H and R matrices at template version 3")
    elapsed = time.perf_counter_ns() - started
    process_id = "reused_fixed_process"
    model = dict(instance["parameter_state"], kind="gaussian_model", id=process_id,
                 label="unfamiliar displacement process", axes=[mapping[source_model["axes"][0]]],
                 measurement_axes=[mapping[source_model["measurement_axes"][0]]])
    record = {"template": template, "instance": instance, "template_digest": digest(template),
              "role_map": mapping, "persistent_process_id": process_id,
              "cost": {"template_bytes": len(dumps(template).encode()), "mapping_bytes": len(dumps(mapping).encode()),
                       "instance_bytes": len(dumps(instance).encode()), "alignment_elapsed_ns": elapsed,
                       "alignment_candidates_checked": 1, "role_pairs_checked": len(mapping),
                       "cost_scope": "Explicit provided mapping validation; no global alignment search was performed"},
              "parameter_semantics": "Fixed point-mass parameter prior; uncertain state evolves and is updated by external observations",
              "revision_semantics": "Snapshot of template version 3; changing template parameters requires explicit model revision",
              "forecasts": []}
    t.data["state_space_template_reuse"] = record
    bad_targets = copy.deepcopy(targets)
    bad_targets["unfamiliar_gauge"]["direction"] = "state"
    try:
        mechanisms.instantiate(template, bad_targets, mapping, share_parameters=True, assumption="same fixed model")
        record["wrong_direction"] = {"status": "unexpectedly_accepted"}
        t.check("process template wrong-direction role rejected", False)
    except FlexorError as error:
        record["wrong_direction"] = {"status": error.status, "reason_code": error.reason_code, "message": str(error)}
        t.check("process template wrong-direction role rejected", error.reason_code, "role_mismatch")
    metadata = {"template_id": template["id"], "version": template["version"], "template_digest": digest(template),
                "role_map": mapping, "parameter_prior": template["parameter_prior"],
                "state_prior": template["state_prior"], "sharing_assumptions": instance["assumptions"],
                "revision_semantics": record["revision_semantics"]}
    provenance_id = "fixed_process_mapping_receipt"
    document = {"operations": [model,
        {"kind": "expression", "id": provenance_id, "mode": "definition", "text": "State-space compilation receipt: " + dumps(metadata)},
        {"kind": "relation", "id": "fixed_process_instantiation", "predicate": "instantiated_under_mapping",
         "arguments": {"instance": process_id, "compilation_receipt": provenance_id}}],
        "assumptions": instance["assumptions"] + ["Transition parameters have the recorded fixed point-mass prior; initial state uncertainty is separate",
            "Process reuse compiles a versioned snapshot, not a live link to future template edits"]}
    admitted = t.call("ingest", document, event_id="fixed-process-template-instance")
    t.check("renamed process template persistent admission", admitted["status"], "exact")
    if admitted["status"] != "exact":
        return record
    observations = [{"event_id": "process-heldout-1", "time": 1, "value": [4.05]},
                    {"event_id": "process-heldout-2", "time": 2, "value": [4.10]},
                    {"event_id": "process-heldout-3", "time": 3, "value": [4.00]}]
    retained = []
    for observation in observations:
        # Query before the new source arrives; the target value cannot affect
        # either forecast. Direct replay uses only the already retained sources.
        direct_state = temporal.replay(source_model, retained)
        direct = temporal.forecast(direct_state, source_model, steps=1, observation=True)
        query = {"operation": "forecast", "targets": [process_id], "arguments": {"steps": 1, "observation": True}}
        answer = t.call("ask", query)
        t.check(observation["event_id"] + " forecast status", answer["status"], "exact")
        if answer["status"] != "exact":
            return record
        predicted = answer["results"][0]["payload"]
        mean_residual = (np.asarray(predicted["mean"]) - np.asarray(direct["mean"])).tolist()
        covariance_residual = (np.asarray(predicted["cov"]) - np.asarray(direct["cov"])).tolist()
        outcome_residual = (np.asarray(observation["value"]) - np.asarray(predicted["mean"])).tolist()
        record["forecasts"].append({"heldout_source": observation, "conditioned_on": [o["event_id"] for o in retained],
            "direct": direct, "compiled": predicted, "mean_alignment_residual": mean_residual,
            "covariance_alignment_residual": covariance_residual, "heldout_outcome_residual": outcome_residual,
            "linguistic_answer": answer["text"]})
        t.check(observation["event_id"] + " mapped predictive mean matches direct", float(np.max(np.abs(mean_residual))), 0.0)
        t.check(observation["event_id"] + " mapped predictive covariance matches direct", float(np.max(np.abs(covariance_residual))), 0.0)
        t.check(observation["event_id"] + " forecast is held out", observation["event_id"] not in predicted.get("evidence_ids", []))
        source = {"operations": [{"kind": "gaussian_observation", "id": observation["event_id"], "model": process_id,
                                  "time": observation["time"], "value": observation["value"], "unit": "m", "dependence": "independent"}],
                  "assumptions": ["Measurement errors are conditionally independent given the declared process state"]}
        outcome = t.call("ingest", source, event_id=observation["event_id"])
        t.check(observation["event_id"] + " external reading admitted once", outcome["status"], "exact")
        if outcome["status"] != "exact":
            return record
        retained.append(observation)
    wrong_sign = dict(source_model, A=[[-1.0]])
    scores = mechanisms.score_temporal_candidates([
        {"id": "declared_fixed_template", "model": source_model},
        {"id": "similar_labels_wrong_sign", "model": wrong_sign}], observations)
    record["candidate_comparison"] = scores
    t.check("heldout process evidence exposes wrong-sign mismatch", scores["selected"], "declared_fixed_template")
    t.check("process reuse unknown alternative remains unresolved", scores["unresolved"]["probability"] is None)
    final_query = {"operation": "forecast", "targets": [process_id], "arguments": {"steps": 2, "observation": True}}
    final_answer = t.call("ask", final_query)
    direct_final = temporal.forecast(temporal.replay(source_model, retained), source_model, steps=2, observation=True)
    final_payload = final_answer["results"][0]["payload"]
    t.check("heldout process updated forecast equals direct", float(np.max(np.abs(np.asarray(final_payload["mean"])-np.asarray(direct_final["mean"])))), 0.0)
    command = [sys.executable, "-m", "flexor_v1", "ask", "--store", str(t.engine.store.root), "--query-json", json.dumps(final_query)]
    restart = subprocess.run(command, capture_output=True, text=True, timeout=60)
    record["restart"] = {"command": command, "returncode": restart.returncode, "stdout": restart.stdout, "stderr": restart.stderr}
    t.check("process template restart command", restart.returncode, 0)
    if restart.returncode == 0:
        restored = json.loads(restart.stdout)
        t.check("process template forecast survives restart", restored["results"][0]["payload"], final_payload)
    return record
