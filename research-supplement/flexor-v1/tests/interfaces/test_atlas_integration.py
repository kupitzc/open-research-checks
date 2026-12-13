"""Public Engine boundaries: atlas use, source recovery, revision and restart."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import itertools
import json
import os
import subprocess
import sys
import uuid
import numpy as np
import pytest
from flexor_v1.engine import Engine

ROOT = Path(__file__).resolve().parents[2]
CHECKS = []


def record(name, actual, expected):
    try:
        ok = bool(np.allclose(actual, expected, rtol=0, atol=1e-10)) if isinstance(expected, (float, int, list)) else actual == expected
    except (TypeError, ValueError):
        ok = actual == expected
    CHECKS.append({"case": name, "actual": actual, "expected": expected, "status": "passed" if ok else "failed"})
    assert ok, f"{name}: {actual} != {expected}"


@pytest.fixture(scope="session", autouse=True)
def receipt():
    yield
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    (ROOT / "runs" / f"representations_atlas_checks_{stamp}.json").write_text(json.dumps({"checks": CHECKS, "passed": sum(c["status"] == "passed" for c in CHECKS), "failed": sum(c["status"] == "failed" for c in CHECKS)}, indent=2))


@pytest.fixture
def run_root():
    # Preserve run directories instead of test teardown deletion.
    p = ROOT / "runs" / "atlas_integration_sessions" / uuid.uuid4().hex
    p.mkdir(parents=True)
    return p


def model(sign=1):
    states = list(itertools.product((0, 1), repeat=3))
    p = [.25 if np.prod([2 * b - 1 for b in s]) == sign else 0 for s in states]
    return {"operations": [{"kind": "variable", "id": a, "domain": [0, 1]} for a in ["a", "b", "c"]] + [{"kind": "factor", "id": "parity", "axes": ["a", "b", "c"], "values": np.asarray(p).reshape(2, 2, 2).tolist(), "role": "distribution"}], "assumptions": ["synthetic stipulated joint parity mechanism"]}


def unrelated():
    return {"operations": [{"kind": "variable", "id": "other", "domain": [0, 1]}, {"kind": "factor", "id": "other_prior", "axes": ["other"], "values": [.3, .7], "role": "distribution"}], "assumptions": ["disconnected component factorization"]}


def moment_query(recovery=0, payload_process=False):
    return {"operation": "moments", "targets": ["c"], "recovery_budget": recovery, "arguments": {"fields": {"a": .6, "b": .8}, "coordinates": "tanh", "probability": True, "payload_process": payload_process}}


def result(answer):
    return answer["results"][0]


def require_ingest(out):
    assert out["status"] == "exact", json.dumps(out)


def test_atlas_payload_recovery_is_integrated_and_charged(run_root):
    engine = Engine(run_root)
    require_ingest(engine.ingest(model(1), "atlas", "parity_source"))
    before = engine.inspect("atlas")
    bounded = result(engine.ask(moment_query(payload_process=True), "atlas"))
    record("integrated_payload_status", bounded["status"], "bounded")
    record("integrated_payload_interval", bounded["payload"]["interval"], [.26, .74])
    # Worker audit must survive the Engine boundary, not only low-level tests.
    assert "payload_worker" in bounded["diagnostics"], "Engine dropped fresh-worker access instrumentation"
    record("integrated_worker_source_reads", bounded["diagnostics"]["payload_worker"]["source_reads"], 0)
    recovered = result(engine.ask(moment_query(recovery=1), "atlas"))
    record("integrated_recovery_value", recovered["payload"]["value"], .74)
    record("integrated_recovery_flag", recovered["loss"]["recovery_used"], True)
    record("integrated_recovery_bytes", recovered["diagnostics"]["recovery"]["bytes_read"], 64)
    after = engine.inspect("atlas")
    record("queries_do_not_reacquire_evidence", after["active_events"], before["active_events"])
    record("queries_do_not_commit_revision", after["revision"], before["revision"])


def test_atlas_response_fallback_and_unrelated_noninterference(run_root):
    engine = Engine(run_root)
    require_ingest(engine.ingest(model(1), "atlas", "parity_source"))
    before = engine.inspect("atlas")
    ids = [i for i in before["records"] if i.startswith(("belief:", "moments:", "response:"))]
    out = result(engine.ask({"operation": "response", "targets": ["c"], "arguments": {"delta": {"a": float(np.log(9)), "b": float(np.log(9))}, "order": 2, "exact_fallback": False}}, "atlas"))
    record("integrated_strong_cache_refusal", out["status"], "needs_refinement")
    out2 = result(engine.ask({"operation": "response", "targets": ["c"], "arguments": {"delta": {"a": float(np.log(9)), "b": float(np.log(9))}, "order": 2}}, "atlas"))
    record("integrated_exact_fallback", out2["status"], "exact")
    record("integrated_exact_fallback_probability", out2["payload"]["means"][2], .82)
    require_ingest(engine.ingest(unrelated(), "atlas", "other_source"))
    after = engine.inspect("atlas")
    for rid in ids:
        record("unrelated_preserves_version:" + rid, after["records"][rid]["version"], before["records"][rid]["version"])
        record("unrelated_preserves_digest:" + rid, after["records"][rid]["digest"], before["records"][rid]["digest"])


def test_atlas_revision_rebuilds_cache_and_changes_answers_after_restart(run_root):
    engine = Engine(run_root)
    require_ingest(engine.ingest(model(1), "atlas", "parity_source"))
    require_ingest(engine.ingest(unrelated(), "atlas", "other_source"))
    before = engine.inspect("atlas")
    positive = result(engine.ask(moment_query(recovery=1), "atlas"))
    out = engine.revise("parity_source", model(-1), replacement_event_id="parity_correction")
    require_ingest(out)
    negative = result(engine.ask(moment_query(recovery=1), "atlas"))
    record("revision_positive", positive["payload"]["value"], .74)
    record("revision_negative", negative["payload"]["value"], .26)
    after = engine.inspect("atlas")
    for rid in before["records"]:
        if rid.startswith("response:") and "parity_source" in before["records"][rid]["provenance"]["sources"]:
            record("revised_cache_version:" + rid, after["records"][rid]["version"], before["records"][rid]["version"] + 1)
            assert after["records"][rid]["payload"]["anchor"] != before["records"][rid]["payload"]["anchor"]
        if "other_source" in before["records"][rid]["provenance"]["sources"]:
            record("revision_unrelated_digest:" + rid, after["records"][rid]["digest"], before["records"][rid]["digest"])
    code = 'import json,sys;from flexor_v1.engine import Engine;print(json.dumps(Engine(sys.argv[1]).ask(json.loads(sys.argv[2]),"atlas")))'
    fresh = subprocess.run([sys.executable, "-c", code, str(run_root), json.dumps(moment_query(recovery=1))], capture_output=True, text=True, timeout=30, check=True)
    restarted = result(json.loads(fresh.stdout))
    record("fresh_process_recovery_prediction", restarted["payload"]["value"], .26)
    assert "parity_correction" in restarted["evidence_ids"] and "parity_source" not in restarted["evidence_ids"]


def test_atlas_spectral_ablation_has_numerical_equivalence(run_root):
    outcomes, schedules = [], []
    for enabled in (False, True):
        engine = Engine(run_root / str(enabled), spectral=enabled)
        require_ingest(engine.ingest(model(1), "atlas", "parity_source"))
        require_ingest(engine.ingest(unrelated(), "atlas", "other_source"))
        out = engine.ask({"operation": "marginal", "targets": ["c"], "arguments": {"state": 1}}, "atlas")
        outcomes.append(result(out)["payload"]["value"])
        state = engine.inspect("atlas")
        schedules.append(state["routing"])
    record("spectral_ablation_same_numeric_answer", outcomes, [.5, .5])
    record("spectral_ablation_off", schedules[0]["enabled"], False)
    record("spectral_ablation_on", schedules[1]["enabled"], True)
    assert set(schedules[0]["ordered_ids"]) == set(schedules[1]["ordered_ids"])
    assert schedules[1]["cost"]["numeric_payload_bytes"] > 0
    # Runtime must consume the ranking, not just decorate an inspector.
    assert schedules[1].get("executed_schedule"), "No receipt that diffusion ranking governed actual work"
