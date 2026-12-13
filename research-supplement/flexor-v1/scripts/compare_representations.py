#!/usr/bin/env python3
"""Frozen multi-family experiment; evaluator access is separate from view workers.

Run from project root:
  PYTHONPATH=src <venv>/bin/python scripts/compare_representations.py
This script does not import fixture expected values or train/tune a model.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from flexor_v1.representations import moments
from flexor_v1.representations._common import json_bytes

SEEDS = {"pairwise": 7301, "parity": 7302, "higher_order": 7303, "rare_evidence": 7304, "changing_source": 7305}
VARIANTS = ("exact_factor", "marginal_only", "fixed_order_2", "adaptive_order_2")
REGIMES = ("payload_only", "recoverable")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scenario(family, environment):
    rng = np.random.default_rng(SEEDS[family] + 1000 * environment)
    d = 4 if family == "pairwise" else 5 if family == "higher_order" else 3
    states = np.array(list(itertools.product((-1., 1.), repeat=d)))
    axes = [f"v{i}" for i in range(d)]
    revisions = {}
    if family == "pairwise":
        couplings = rng.uniform(-1.2, 1.2, d - 1)
        unary = rng.uniform(-.3, .3, d)
        scores = states @ unary + np.sum(states[:, :-1] * states[:, 1:] * couplings, axis=1)
        p = np.exp(scores - np.max(scores)); p /= p.sum()
        revisions[1] = p
    elif family == "parity":
        sign = -1 if environment % 2 else 1
        p = (np.prod(states, axis=1) == sign).astype(float); p /= p.sum()
        revisions[1] = p
    elif family == "higher_order":
        strength = rng.uniform(.55, .95) * (-1 if environment % 2 else 1)
        p = (1 + strength * np.prod(states, axis=1)) / len(states)
        revisions[1] = p
    elif family == "rare_evidence":
        rare = [1e-3, 1e-5, 2e-4, 2e-6][environment]
        # A rare latent cause strongly predicts C; B is unrelated uniform.
        p = np.array([(rare if a == 1 else 1 - rare) * .5 * ((.95 if a == 1 else .05) if c == 1 else (.05 if a == 1 else .95)) for a, b, c in states])
        revisions[1] = p
    else:
        for revision, strength in [(1, .8), (2, -.8)]:
            p = (1 + strength * states[:, 0] * states[:, -1]) / len(states)
            revisions[revision] = p
    queries = []
    for j in range(4):
        revision = 2 if family == "changing_source" and j >= 2 else 1
        if family == "rare_evidence":
            fields = {axes[0]: .5 * math.log([1e2, 1e3, 1e4, 1e5][j])}
        elif family == "higher_order":
            fields = {axes[i]: float([.4, .8, 1.2, -.9][j] * (1 if i % 2 else .85)) for i in range(d - 1)}
        elif family == "pairwise":
            fields = {axes[0]: float([.2, .6, 1., -1.][j]), axes[1]: float([-.2, .4, -.7, .8][j])}
        elif family == "parity":
            fields = {axes[0]: float([.2, .6, 1.1, -.8][j]), axes[1]: float([.4, -.7, .9, 1.][j])}
        else:
            fields = {axes[0]: float([.4, 1., .4, 1.][j])}
        queries.append({"index": j, "revision": revision, "target": axes[-1], "fields": fields})
    components = {rev: {"axes": axes, "domains": [[0, 1]] * d, "probabilities": p.reshape((2,) * d).tolist()} for rev, p in revisions.items()}
    return components, queries, rng


def independent_probability(component, query):
    axes = component["axes"]
    weights = []
    numerator = []
    for state, p in zip(itertools.product((-1, 1), repeat=len(axes)), np.asarray(component["probabilities"]).ravel()):
        weight = p * math.exp(sum(query["fields"].get(axis, 0) * state[i] for i, axis in enumerate(axes)))
        weights.append(weight)
        if state[axes.index(query["target"])] == 1:
            numerator.append(weight)
    return math.fsum(numerator) / math.fsum(weights)


def exact_baseline(component, query):
    # The production finite kernel sees the retained full table and likelihoods.
    from flexor_v1.inference.finite import infer, marginal
    variables = [{"id": a, "domain": d} for a, d in zip(component["axes"], component["domains"])]
    factors = [{"id": "prior", "axes": component["axes"], "values": component["probabilities"], "role": "distribution"}]
    for axis, eta in query["fields"].items():
        factors.append({"id": "tilt:" + axis, "axes": [axis], "values": [math.exp(-eta), math.exp(eta)], "role": "likelihood"})
    computed = infer(variables, factors)
    target = next(c for c in computed["components"] if query["target"] in c["axes"])
    value = marginal(target, [query["target"]])["probabilities"][1]
    return {"status": "exact", "payload": {"value": value, "interval": [value, value]}, "loss": {"recovery_used": False}, "diagnostics": {"cost": {"elapsed_ms": computed["elapsed_ms"]}}}


def storage(view, component, regime, variant):
    archive = np.asarray(component["probabilities"], dtype=np.float64).nbytes if regime == "recoverable" and variant != "exact_factor" else 0
    if variant == "exact_factor":
        numeric = np.asarray(component["probabilities"], dtype=np.float64).nbytes
        metadata = len(json_bytes({k: v for k, v in component.items() if k != "probabilities"}))
        indices = 0
    else:
        numeric = 16 * len(view["moments"])
        indices = 8 * len(view["moments"])
        metadata = len(json_bytes({k: v for k, v in view.items() if k not in ("moments", "radii", "cost")}))
    return {"numeric_payload_bytes": int(numeric), "index_bytes": int(indices), "metadata_bytes": metadata,
            "recovery_archive_numeric_bytes": int(archive), "basis_bytes": 0,
            "accounting_scope": "array-equivalent lower bound; complete archive metadata and serialized/heap costs are in storage_audit.json",
            "active_bytes_without_shared_code": int(numeric + indices + metadata),
            "total_retained_bytes_without_shared_code": int(numeric + indices + metadata + archive)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or ROOT / "runs" / "representation_comparison" / stamp
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    paths = [Path(__file__), ROOT / "docs/REPRESENTATION_COMPARISON_PLAN.md", *sorted((ROOT / "src/flexor_v1/representations").glob("*.py")), ROOT / "src/flexor_v1/inference/finite.py"]
    manifest = {"started_utc": stamp, "plan_sha256": sha(ROOT / "docs/REPRESENTATION_COMPARISON_PLAN.md"), "seeds": SEEDS, "variants": VARIANTS,
                "regimes": REGIMES, "environments_per_family": 4, "queries_per_environment": 4, "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                "source_hashes": {str(p.relative_to(ROOT)): sha(p) for p in paths},
                "shared_decoder_source_bytes": sum(p.stat().st_size for p in paths if "representations" in str(p)),
                "shared_runtime": "Python/NumPy/SciPy installation excluded from per-payload bytes; versions retained; process RSS measured",
                "scientific_scope": "exploratory synthetic family comparison; no general benchmark or performance superiority claim"}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    rows = []
    raw_inputs = []
    failures = []
    for family in SEEDS:
        for environment in range(4):
            components, queries, rng = scenario(family, environment)
            raw_inputs.append({"family": family, "environment": environment, "components": components, "queries": queries})
            views = {}
            build_ms = {}
            for rev, component in components.items():
                for variant in VARIANTS[1:]:
                    begin = time.perf_counter()
                    views[rev, variant] = moments.encode(component, max_order=1 if variant == "marginal_only" else 2, anchor={"model_revision": rev})
                    build_ms[rev, variant] = (time.perf_counter() - begin) * 1000
            for query in queries:
                rev, target = query["revision"], query["target"]
                component = components[rev]
                reference = independent_probability(component, query)
                outcome = int(rng.random() < reference)
                for regime in REGIMES:
                    for variant in VARIANTS:
                        row = {"family": family, "environment": environment, "query": query["index"], "revision": rev, "regime": regime, "variant": variant,
                               "reference_probability": reference, "synthetic_outcome": outcome, "query_inputs": query, "recovery_budget_allowed": 1 if regime == "recoverable" else 0}
                        begin = time.perf_counter()
                        try:
                            view = views.get((rev, variant))
                            if variant == "exact_factor":
                                computed = exact_baseline(component, query)
                                recovery = []
                                current = None
                            elif variant == "adaptive_order_2" and regime == "recoverable":
                                resolver = moments.FactorMomentResolver(component, f"model:{family}:{environment}:v{rev}", {"model_revision": rev})
                                refined = moments.refine(view, [target], query["fields"], resolver=resolver, budget=1, probability=True)
                                computed, recovery, current = refined["result"], refined["recovery"]["access_log"], refined["view"]
                            else:
                                computed = moments.payload_query(view, [target], query["fields"], probability=True)
                                recovery, current = [], view
                            query_ms = (time.perf_counter() - begin) * 1000
                            interval = computed["payload"].get("interval")
                            value = computed["payload"].get("value")
                            point = value if value is not None else sum(interval) / 2 if interval is not None else None
                            containment = bool(interval is not None and interval[0] <= reference + 1e-10 and interval[1] >= reference - 1e-10)
                            row.update(status=computed["status"], value=value, interval=interval, interval_contains_reference=containment,
                                       interval_width=interval[1] - interval[0] if interval else None,
                                       evaluator_point=point, evaluator_point_method="computed_exact_value" if value is not None else "interval_midpoint_evaluation_only",
                                       absolute_probability_error=abs(point - reference) if point is not None else None,
                                       brier_score=(point - outcome) ** 2 if point is not None else None,
                                       confidently_wrong=bool(computed["status"] == "exact" and value is not None and abs(value - reference) > 1e-9),
                                       source_calls=len(recovery), recovered_bytes_read=sum(x["bytes_read"] for x in recovery),
                                       encoding_ms=build_ms.get((rev, variant), 0.0), query_wall_ms=query_ms,
                                       kernel_query_ms=computed.get("diagnostics", {}).get("cost", {}).get("elapsed_ms"),
                                       worker=computed.get("worker"), recovery=recovery, storage=storage(current, component, regime, variant))
                            if not containment:
                                failures.append({"case": {k: row[k] for k in ("family", "environment", "query", "regime", "variant")}, "reason": "interval_noncontainment", "result": computed})
                            if family == "changing_source" and rev == 2 and variant != "exact_factor":
                                stale = moments.query(views[1, variant], [target], query["fields"], probability=True, current_anchor={"model_revision": 2})
                                row["old_view_status"] = stale["status"]
                                if stale["status"] != "stale":
                                    failures.append({"reason": "stale_view_admitted", "case": row})
                        except Exception as exc:
                            row.update(status="failed", error=f"{type(exc).__name__}: {exc}", query_wall_ms=(time.perf_counter() - begin) * 1000)
                            failures.append(row.copy())
                        rows.append(row)
            print(json.dumps({"family": family, "environment_complete": environment, "rows": len(rows), "failures": len(failures)}), flush=True)
            (output / "rows.partial.json").write_text(json.dumps(rows, indent=2, allow_nan=False))
        print(json.dumps({"family_complete": family, "elapsed_seconds": time.perf_counter() - start}), flush=True)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["family"], row["regime"], row["variant"])].append(row)
    summary = []
    for keys, data in groups.items():
        good = [r for r in data if r["status"] != "failed"]
        item = dict(zip(("family", "regime", "variant"), keys))
        item.update(queries=len(data), failed=len(data) - len(good), exact=sum(r["status"] == "exact" for r in good), bounded=sum(r["status"] == "bounded" for r in good),
                    interval_containment=sum(r["interval_contains_reference"] for r in good) / len(good) if good else None,
                    confidently_wrong=sum(r["confidently_wrong"] for r in good), source_calls=sum(r["source_calls"] for r in good))
        for metric in ["interval_width", "absolute_probability_error", "brier_score", "encoding_ms", "query_wall_ms", "kernel_query_ms"]:
            values = [r[metric] for r in good if r[metric] is not None]
            item["mean_" + metric] = float(np.mean(values)) if values else None
            environment_means = [float(np.mean([r[metric] for r in good if r["environment"] == env and r[metric] is not None])) for env in range(4)] if values else []
            item["environment_mean_range_" + metric] = [min(environment_means), max(environment_means)] if environment_means else None
        for metric in ["numeric_payload_bytes", "index_bytes", "metadata_bytes", "recovery_archive_numeric_bytes", "basis_bytes", "active_bytes_without_shared_code", "total_retained_bytes_without_shared_code"]:
            item["mean_" + metric] = float(np.mean([r["storage"][metric] for r in good])) if good else None
        summary.append(item)
    manifest.update(completed_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter() - start,
                    parent_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, rows=len(rows), failures=len(failures),
                    source_hashes_after={str(p.relative_to(ROOT)): sha(p) for p in paths},
                    payload_only_worker_count=sum(r.get("worker") is not None for r in rows),
                    source_unchanged_during_run=all(sha(p) == manifest["source_hashes"][str(p.relative_to(ROOT))] for p in paths))
    for name, value in [("manifest.json", manifest), ("inputs.json", raw_inputs), ("rows.json", rows), ("summary.json", summary), ("failures.json", failures)]:
        (output / name).write_text(json.dumps(value, indent=2, allow_nan=False))
    lines = ["# Representation comparison — actual results", "", f"{len(rows)} query/variant/regime rows; {len(failures)} recorded failures. Runtime {manifest['elapsed_seconds']:.2f} seconds.", "",
             "Intervals below are structural ambiguity bounds. Midpoint errors/Brier scores are evaluation-only choices for bounded outputs. Environment ranges use four synthetic environments; queries within a family are not independent benchmark units.", "",
             "| Family | Access | Variant | Exact / queries | Containment | Mean width | Mean midpoint/exact error | Mean active bytes | Mean total retained bytes | Mean query ms | Source calls |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for x in summary:
        lines.append(f"| {x['family']} | {x['regime']} | {x['variant']} | {x['exact']} / {x['queries']} | {x['interval_containment']:.3f} | {x['mean_interval_width']:.5f} | {x['mean_absolute_probability_error']:.5f} | {x['mean_active_bytes_without_shared_code']:.0f} | {x['mean_total_retained_bytes_without_shared_code']:.0f} | {x['mean_query_wall_ms']:.3f} | {x['source_calls']} |")
    lines += ["", "Small dense worlds favor a full table: metadata, two values per retained moment, indices, process startup and archived source storage may exceed any numeric coefficient reduction. The experiment is intended to expose that overhead. No advantage is inferred from containment alone.", "", "Shared Python/NumPy/SciPy code and package environments are not free but are common runtime costs, reported by versions and measured RSS rather than falsely allocated per coefficient. All representation source bytes are in the manifest. No GPU was used. In payload-only mode workers received no original state or resolver; query-time file-read logs are preserved for every worker."]
    (output / "REPORT.md").write_text("\n".join(lines) + "\n")
    # Preserve the simple array-equivalent measurements, then measure actual
    # wire/archive/heap costs including metadata in a separate explicit audit.
    subprocess.run([sys.executable, str(ROOT / "scripts/audit_representation_costs.py"), str(output)], check=True)
    print(json.dumps({"output": str(output), "rows": len(rows), "failures": len(failures), "elapsed_seconds": manifest["elapsed_seconds"]}), flush=True)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
