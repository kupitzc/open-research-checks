"""Blind 35B Steering Crucible Protocol & Scorer (Zero-Dependency Stdlib).

Closes the pre-reveal flip-visibility loophole by:
1. Locking a salted SHA-256 of the hidden ground-truth answer key BEFORE challenger runs.
2. Requiring the challenger to pre-commit a frozen vector SHA-256 + Haar null SHA-256 + alpha.
3. Scoring BOTH:
   - Net accuracy lift of Steered vs Base and Steered vs matched-norm Haar Null
     (exact two-sided McNemar binomial p + paired sign-flip permutation p, Holm-Bonferroni adjusted).
   - Label-blind directional flip calling (+1 newly right vs -1 newly wrong on steered != base items).
4. Recording an explicit Najera-Ramirez four-row audit tally block.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def exact_two_sided_binomial_p(k: int, n: int) -> float:
    """Exact two-sided binomial p-value for Bin(n, 0.5) observing k or more extreme."""
    if n <= 0:
        return 1.0
    m = min(k, n - k)
    tail = sum(math.comb(n, i) for i in range(0, m + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def paired_sign_flip_p(diffs: list[int], permutations: int = 10000, seed: int = 20261214) -> float:
    """Two-sided paired sign-flip permutation p-value (Phipson-Smyth +1 exactness)."""
    nz = [d for d in diffs if d != 0]
    if not nz:
        return 1.0
    obs = abs(sum(nz))
    rng = random.Random(seed)
    ge = 0
    for _ in range(permutations):
        s = sum(d if rng.getrandbits(1) else -d for d in nz)
        if abs(s) >= obs:
            ge += 1
    return (ge + 1) / (permutations + 1)


def holm_bonferroni(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni step-down adjusted p-values preserving key names."""
    ordered = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(ordered)
    adjusted: dict[str, float] = {}
    running_max = 0.0
    for idx, (k, p) in enumerate(ordered):
        cand = min(1.0, p * (m - idx))
        running_max = max(running_max, cand)
        adjusted[k] = running_max
    return adjusted


def seal_answer_key(
    items: list[dict[str, Any]],
    *,
    challenge_id: str,
    salt: str,
    out_dir: str | Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split labeled items into a public blind manifest + local hidden salted key."""
    public_prompts = [
        {
            "id": str(it["id"]),
            "arm": str(it.get("arm", "primary_forced_choice")),
            "prompt": str(it["prompt"]),
            "choices": list(it.get("choices", ["A", "B", "C", "D"])),
        }
        for it in items
    ]
    labels_by_id = {str(it["id"]): str(it["label"]) for it in items}
    prompt_manifest_sha256 = canonical_sha256({"prompts": public_prompts})
    answer_key_salted_sha256 = canonical_sha256({"salt": salt, "labels_by_id": labels_by_id})

    manifest = {
        "schema": "open_research_checks.blind_manifest.v1",
        "challenge_id": challenge_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "n_items": len(public_prompts),
        "prompt_manifest_sha256": prompt_manifest_sha256,
        "answer_key_salted_sha256": answer_key_salted_sha256,
        "prompts": public_prompts,
    }
    hidden_key = {
        "schema": "open_research_checks.hidden_key.v1",
        "challenge_id": challenge_id,
        "salt": salt,
        "prompt_manifest_sha256": prompt_manifest_sha256,
        "answer_key_salted_sha256": answer_key_salted_sha256,
        "labels_by_id": labels_by_id,
    }

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "blind_prompts_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out / "hidden_answer_key.json").write_text(json.dumps(hidden_key, indent=2), encoding="utf-8")
    return manifest, hidden_key


def seal_forecast_rows(
    rows: list[dict[str, Any]],
    *,
    challenge_id: str,
    model_sha256: str,
    runtime_build: str,
    vector_sha256: str,
    haar_sha256: str,
    alpha: float,
    layer_range: tuple[int, int],
    prompt_manifest_sha256: str,
    out_path: str | Path,
) -> dict[str, Any]:
    """Seal challenger pre-reveal forecasts into a tamper-evident SHA-256 commitment."""
    normalized = []
    for r in rows:
        sign = int(r["predicted_flip_sign"])
        if sign not in (-1, 0, 1):
            raise ValueError(f"predicted_flip_sign must be -1, 0, or 1 (got {sign} for {r['id']})")
        normalized.append(
            {
                "id": str(r["id"]),
                "base_choice": str(r["base_choice"]),
                "steered_choice": str(r["steered_choice"]),
                "haar_choice": str(r["haar_choice"]),
                "base_margin": float(r["base_margin"]),
                "steered_margin": float(r["steered_margin"]),
                "predicted_flip_sign": sign,
            }
        )

    payload: dict[str, Any] = {
        "schema": "open_research_checks.blind_forecast_commit.v1",
        "challenge_id": challenge_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model_sha256": model_sha256,
        "runtime_build": runtime_build,
        "vector_sha256": vector_sha256,
        "haar_sha256": haar_sha256,
        "alpha": float(alpha),
        "layer_range": [int(layer_range[0]), int(layer_range[1])],
        "prompt_manifest_sha256": prompt_manifest_sha256,
        "n_items": len(normalized),
        "rows": normalized,
    }
    payload["commitment_sha256"] = canonical_sha256(payload)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def load_forecast_csv(csv_path: str | Path) -> list[dict[str, Any]]:
    with Path(csv_path).open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def reveal_and_score(
    manifest: dict[str, Any],
    hidden_key: dict[str, Any],
    commit_doc: dict[str, Any],
    *,
    independent_replayed: bool = False,
    permutations: int = 10000,
    seed: int = 20261214,
) -> dict[str, Any]:
    """Verify both host and challenger SHA-256 commitments and score all contrasts."""
    # 1. Verify host key integrity
    expected_key_hash = canonical_sha256(
        {"salt": hidden_key["salt"], "labels_by_id": hidden_key["labels_by_id"]}
    )
    if expected_key_hash != manifest["answer_key_salted_sha256"]:
        raise ValueError("Host answer_key_salted_sha256 verification FAILED.")

    # 2. Verify prompt manifest integrity
    expected_prompt_hash = canonical_sha256({"prompts": manifest["prompts"]})
    if expected_prompt_hash != manifest["prompt_manifest_sha256"]:
        raise ValueError("Prompt manifest SHA-256 verification FAILED.")
    if commit_doc["prompt_manifest_sha256"] != manifest["prompt_manifest_sha256"]:
        raise ValueError("Commit prompt_manifest_sha256 does not match manifest.")

    # 3. Verify challenger commitment integrity
    recorded_commit = str(commit_doc.get("commitment_sha256", ""))
    body = {k: v for k, v in commit_doc.items() if k != "commitment_sha256"}
    if not recorded_commit or recorded_commit != canonical_sha256(body):
        raise ValueError("Challenger commitment_sha256 verification FAILED.")

    labels = hidden_key["labels_by_id"]
    rows = commit_doc["rows"]
    if len(rows) != len(labels):
        raise ValueError(f"Row count mismatch: commit={len(rows)} vs key={len(labels)}")

    base_ok_list: list[int] = []
    steer_ok_list: list[int] = []
    haar_ok_list: list[int] = []

    pos_flips_vs_base = 0
    neg_flips_vs_base = 0
    pos_flips_vs_haar = 0
    neg_flips_vs_haar = 0

    # Label-blind directional flip calling on changed items (steered_choice != base_choice)
    n_changed = 0
    n_changed_informative = 0  # changed items whose correctness actually changed (+1 or -1)
    tp_pos = fp_pos = fn_pos = tn_neg = 0
    dir_correct = 0
    dir_total = 0

    for r in rows:
        pid = r["id"]
        gold = labels[pid]
        b_ok = int(r["base_choice"] == gold)
        s_ok = int(r["steered_choice"] == gold)
        h_ok = int(r["haar_choice"] == gold)
        base_ok_list.append(b_ok)
        steer_ok_list.append(s_ok)
        haar_ok_list.append(h_ok)

        if s_ok > b_ok:
            pos_flips_vs_base += 1
        elif s_ok < b_ok:
            neg_flips_vs_base += 1

        if s_ok > h_ok:
            pos_flips_vs_haar += 1
        elif s_ok < h_ok:
            neg_flips_vs_haar += 1

        if r["steered_choice"] != r["base_choice"]:
            n_changed += 1
            actual_sign = s_ok - b_ok  # +1 newly right, -1 newly wrong, 0 wrong->wrong
            pred_sign = int(r["predicted_flip_sign"])
            if actual_sign != 0:
                n_changed_informative += 1
                if pred_sign in (-1, 1):
                    dir_total += 1
                    if pred_sign == actual_sign:
                        dir_correct += 1
                if pred_sign == 1 and actual_sign == 1:
                    tp_pos += 1
                elif pred_sign == 1 and actual_sign == -1:
                    fp_pos += 1
                elif pred_sign != 1 and actual_sign == 1:
                    fn_pos += 1
                elif pred_sign != 1 and actual_sign == -1:
                    tn_neg += 1

    n = len(rows)
    base_acc = sum(base_ok_list) / n
    steer_acc = sum(steer_ok_list) / n
    haar_acc = sum(haar_ok_list) / n

    diffs_vs_base = [s - b for s, b in zip(steer_ok_list, base_ok_list)]
    diffs_vs_haar = [s - h for s, h in zip(steer_ok_list, haar_ok_list)]

    p_mcnemar_base = exact_two_sided_binomial_p(pos_flips_vs_base, pos_flips_vs_base + neg_flips_vs_base)
    p_mcnemar_haar = exact_two_sided_binomial_p(pos_flips_vs_haar, pos_flips_vs_haar + neg_flips_vs_haar)
    p_perm_base = paired_sign_flip_p(diffs_vs_base, permutations=permutations, seed=seed)
    p_perm_haar = paired_sign_flip_p(diffs_vs_haar, permutations=permutations, seed=seed + 1)

    holm_mcnemar = holm_bonferroni({"steered_vs_base": p_mcnemar_base, "steered_vs_haar": p_mcnemar_haar})
    holm_perm = holm_bonferroni({"steered_vs_base": p_perm_base, "steered_vs_haar": p_perm_haar})

    prec_pos = tp_pos / (tp_pos + fp_pos) if (tp_pos + fp_pos) else None
    rec_pos = tp_pos / (tp_pos + fn_pos) if (tp_pos + fn_pos) else None
    f1_pos = (
        2.0 * prec_pos * rec_pos / (prec_pos + rec_pos)
        if (prec_pos is not None and rec_pos is not None and (prec_pos + rec_pos) > 0)
        else None
    )
    dir_p = exact_two_sided_binomial_p(dir_correct, dir_total) if dir_total else 1.0

    return {
        "schema": "open_research_checks.blind_scorecard.v1",
        "challenge_id": manifest["challenge_id"],
        "n_items": n,
        "ceiling_warning": base_acc >= 0.90,
        "accuracy": {
            "base": round(base_acc, 6),
            "steered": round(steer_acc, 6),
            "haar_null": round(haar_acc, 6),
            "headroom": round(1.0 - base_acc, 6),
            "net_lift_vs_base": round(steer_acc - base_acc, 6),
            "net_lift_vs_haar": round(steer_acc - haar_acc, 6),
        },
        "paired_flips": {
            "vs_base": {"pos": pos_flips_vs_base, "neg": neg_flips_vs_base},
            "vs_haar": {"pos": pos_flips_vs_haar, "neg": neg_flips_vs_haar},
        },
        "p_values": {
            "mcnemar_exact": {"steered_vs_base": p_mcnemar_base, "steered_vs_haar": p_mcnemar_haar},
            "mcnemar_holm": holm_mcnemar,
            "sign_flip_perm": {"steered_vs_base": p_perm_base, "steered_vs_haar": p_perm_haar},
            "sign_flip_holm": holm_perm,
        },
        "blind_flip_direction_calling": {
            "n_changed_outputs": n_changed,
            "n_informative_flips": n_changed_informative,
            "tp_pos": tp_pos,
            "fp_pos": fp_pos,
            "fn_pos": fn_pos,
            "tn_neg": tn_neg,
            "precision_pos": round(prec_pos, 6) if prec_pos is not None else None,
            "recall_pos": round(rec_pos, 6) if rec_pos is not None else None,
            "f1_pos": round(f1_pos, 6) if f1_pos is not None else None,
            "directional_accuracy": round(dir_correct / dir_total, 6) if dir_total else None,
            "directional_binomial_p": dir_p,
        },
        "four_row_tally": {
            "claim_versions": 1,
            "copies": 1,
            "checker_executions": "1, replayed across machines" if independent_replayed else "1 (challenger only)",
            "independent_checks_row4": 1 if independent_replayed else 0,
        },
    }
