"""Blind 35B Steering Crucible Protocol & Scorer (Zero-Dependency Stdlib).

Closes the pre-reveal flip-visibility loophole by:
1. Locking a salted SHA-256 of the hidden ground-truth answer key BEFORE challenger runs.
2. Requiring the challenger to pre-commit a frozen vector SHA-256 + Haar null SHA-256 + alpha.
3. Scoring BOTH:
   - Net accuracy lift of Steered vs Base and Steered vs matched-norm Haar Null
     (exact two-sided McNemar binomial p + paired sign-flip permutation p, Holm-Bonferroni adjusted).
   - Label-blind directional flip calling (+1 newly right vs -1 newly wrong on steered != base items).
4. Recording an explicit Najera-Ramirez four-row audit tally block.

Supports both:
- Legacy single-arm manifests (`prompts`, digest over `{"prompts": ...}`).
- Live two-arm manifests (`primary_prompts` + `secondary_prompts`, digest over
  `{"primary": primary_prompts, "secondary": secondary_prompts}`), keeping secondary
  free-form rollouts cryptographically bound to the manifest yet strictly separate from
  primary forced-choice scoring.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from datetime import UTC
except ImportError:  # pragma: no cover - Python 3.10 fallback
    from datetime import timezone as _timezone

    UTC = _timezone.utc  # noqa: UP017

LEGACY_MANIFEST_SCHEMA = "open_research_checks.blind_manifest.v1"
TWO_ARM_MANIFEST_SCHEMA = "open_research_checks.blind_crucible_35b.manifest.v1"
HIDDEN_KEY_V1_SCHEMA = "open_research_checks.hidden_key.v1"
HIDDEN_KEY_V2_SCHEMA = "open_research_checks.hidden_key.v2"
FORECAST_COMMIT_SCHEMA = "open_research_checks.blind_forecast_commit.v1"
SECONDARY_ROLLOUT_COMMIT_SCHEMA = "open_research_checks.blind_secondary_rollouts.v1"
SCORECARD_SCHEMA = "open_research_checks.blind_scorecard.v1"

_METADATA_PARITY_FIELDS = (
    "model_sha256",
    "runtime_build",
    "vector_sha256",
    "haar_sha256",
    "alpha",
    "layer_range",
)


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def exact_two_sided_binomial_p(k: int, n: int) -> float:
    """Exact two-sided binomial p-value for Bin(n, 0.5) observing k or more extreme."""
    if n <= 0:
        return 1.0
    m = min(k, n - k)
    tail = sum(math.comb(n, i) for i in range(m + 1)) / (2.0**n)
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


def _parse_flip_sign(raw_sign: Any, item_id: str) -> int:
    if isinstance(raw_sign, str):
        stripped = raw_sign.strip()
        if stripped not in ("-1", "0", "1", "+1"):
            raise ValueError(f"predicted_flip_sign must be -1, 0, or 1 (got {raw_sign!r} for {item_id})")
        return int(stripped)
    if type(raw_sign) is int and raw_sign in (-1, 0, 1):
        return raw_sign
    raise ValueError(f"predicted_flip_sign must be -1, 0, or 1 (got {raw_sign!r} for {item_id})")


def _collect_unique_ids(items: list[dict[str, Any]], label: str) -> list[str]:
    if not isinstance(items, list):
        raise TypeError(f"{label} must be a list.")
    seen: set[str] = set()
    ordered: list[str] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict) or "id" not in item:
            raise ValueError(f"{label}[{idx}] must be an object with an 'id' field.")
        raw_id = item["id"]
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise ValueError(f"{label}[{idx}]['id'] must be a non-empty string.")
        if raw_id in seen:
            raise ValueError(f"Duplicate item id '{raw_id}' in {label}.")
        seen.add(raw_id)
        ordered.append(raw_id)
    return ordered


def extract_manifest_arms(
    manifest: dict[str, Any],
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Return `(layout, primary_prompts, secondary_prompts)` for legacy or two-arm manifests."""
    if not isinstance(manifest, dict):
        raise TypeError("Manifest must be a JSON object.")

    has_legacy = "prompts" in manifest
    has_primary = "primary_prompts" in manifest
    has_secondary = "secondary_prompts" in manifest

    if has_legacy and (has_primary or has_secondary):
        raise ValueError(
            "Ambiguous manifest: cannot combine legacy 'prompts' with 'primary_prompts' or 'secondary_prompts'."
        )
    if has_primary:
        primary = manifest["primary_prompts"]
        if not isinstance(primary, list) or not primary:
            raise ValueError("Manifest 'primary_prompts' must be a non-empty list.")
        secondary = manifest.get("secondary_prompts", [])
        if not isinstance(secondary, list):
            raise ValueError("Manifest 'secondary_prompts' must be a list.")
        return "two_arm", primary, secondary
    if has_legacy:
        prompts = manifest["prompts"]
        if not isinstance(prompts, list) or not prompts:
            raise ValueError("Manifest 'prompts' must be a non-empty list.")
        return "legacy_single_arm", prompts, []
    raise ValueError("Manifest must contain 'primary_prompts' (two-arm) or 'prompts' (legacy).")


def compute_prompt_manifest_sha256(manifest: dict[str, Any]) -> str:
    """Compute the canonical prompt digest matching the manifest's arm layout."""
    layout, primary, secondary = extract_manifest_arms(manifest)
    if layout == "legacy_single_arm":
        return canonical_sha256({"prompts": primary})
    return canonical_sha256({"primary": primary, "secondary": secondary})


def verify_prompt_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Verify prompt manifest layout, unique/disjoint arm IDs, and prompt_manifest_sha256."""
    layout, primary, secondary = extract_manifest_arms(manifest)
    challenge_id = manifest.get("challenge_id")
    if not isinstance(challenge_id, str) or not challenge_id.strip():
        raise ValueError("Manifest must include a non-empty string 'challenge_id'.")
    primary_ids = _collect_unique_ids(primary, "primary_prompts" if layout == "two_arm" else "prompts")
    secondary_ids = _collect_unique_ids(secondary, "secondary_prompts")

    overlap = set(primary_ids) & set(secondary_ids)
    if overlap:
        raise ValueError(f"Primary and secondary prompt IDs must be disjoint (overlap: {sorted(overlap)[:5]}).")

    expected_prompt_hash = compute_prompt_manifest_sha256(manifest)
    recorded_prompt_hash = manifest.get("prompt_manifest_sha256")
    if not isinstance(recorded_prompt_hash, str) or recorded_prompt_hash != expected_prompt_hash:
        raise ValueError("Prompt manifest SHA-256 verification FAILED.")

    secondary_arm_counts: dict[str, int] = {}
    for item in secondary:
        arm = str(item.get("arm", "secondary_freeform"))
        secondary_arm_counts[arm] = secondary_arm_counts.get(arm, 0) + 1

    return {
        "layout": layout,
        "challenge_id": manifest.get("challenge_id"),
        "prompt_manifest_sha256": expected_prompt_hash,
        "primary_count": len(primary_ids),
        "secondary_count": len(secondary_ids),
        "primary_ids": primary_ids,
        "secondary_ids": secondary_ids,
        "secondary_arm_counts": dict(sorted(secondary_arm_counts.items())),
    }


def compute_answer_key_salted_sha256(hidden_key: dict[str, Any]) -> str:
    """Compute the canonical salted SHA-256 preimage for a v1 or two-arm v2 hidden key."""
    if not isinstance(hidden_key, dict):
        raise TypeError("hidden_key must be a JSON object.")
    salt = hidden_key.get("salt")
    if not isinstance(salt, str) or not salt:
        raise ValueError("hidden_key must include a non-empty string 'salt'.")
    labels_by_id = hidden_key.get("labels_by_id")
    if not isinstance(labels_by_id, dict):
        raise TypeError("hidden_key must include a dict 'labels_by_id'.")

    if "secondary_key_by_id" in hidden_key:
        secondary_key_by_id = hidden_key["secondary_key_by_id"]
        if not isinstance(secondary_key_by_id, dict):
            raise TypeError("hidden_key['secondary_key_by_id'] must be a dict when present.")
        return canonical_sha256(
            {
                "salt": salt,
                "labels_by_id": labels_by_id,
                "secondary_key_by_id": secondary_key_by_id,
            }
        )
    return canonical_sha256({"salt": salt, "labels_by_id": labels_by_id})


def verify_hidden_key(
    manifest: dict[str, Any],
    hidden_key: dict[str, Any],
    *,
    manifest_info: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Verify host salted key hash and arm ID coverage; return primary forced-choice labels."""
    info = manifest_info if manifest_info is not None else verify_prompt_manifest(manifest)

    if "challenge_id" in hidden_key and hidden_key["challenge_id"] != manifest.get("challenge_id"):
        raise ValueError("Hidden key challenge_id does not match manifest.")
    if "prompt_manifest_sha256" in hidden_key and (
        hidden_key["prompt_manifest_sha256"] != manifest["prompt_manifest_sha256"]
    ):
        raise ValueError("Hidden key prompt_manifest_sha256 does not match manifest.")

    expected_key_hash = compute_answer_key_salted_sha256(hidden_key)
    if expected_key_hash != manifest.get("answer_key_salted_sha256"):
        raise ValueError("Host answer_key_salted_sha256 verification FAILED.")
    if "answer_key_salted_sha256" in hidden_key and hidden_key["answer_key_salted_sha256"] != expected_key_hash:
        raise ValueError("Host answer_key_salted_sha256 internal mismatch in hidden_key.")

    labels_by_id = hidden_key["labels_by_id"]
    label_ids = set(labels_by_id.keys())
    primary_id_set = set(info["primary_ids"])
    secondary_id_set = set(info["secondary_ids"])

    if "secondary_key_by_id" in hidden_key:
        if info["layout"] == "legacy_single_arm":
            raise ValueError("Legacy single-arm manifest cannot pair with hidden_key containing 'secondary_key_by_id'.")
        if label_ids != primary_id_set:
            raise ValueError(
                f"Hidden key primary label ID mismatch: missing={len(primary_id_set - label_ids)}, "
                f"unexpected={len(label_ids - primary_id_set)}."
            )
        sec_ids = set(hidden_key["secondary_key_by_id"].keys())
        if sec_ids != secondary_id_set:
            raise ValueError(
                f"Hidden key secondary ID mismatch: missing={len(secondary_id_set - sec_ids)}, "
                f"unexpected={len(sec_ids - secondary_id_set)}."
            )
    else:
        allowed_combined = info["layout"] == "two_arm" and bool(secondary_id_set)
        if label_ids != primary_id_set and not (allowed_combined and label_ids == (primary_id_set | secondary_id_set)):
            raise ValueError(
                f"Hidden key label ID mismatch: missing_primary={len(primary_id_set - label_ids)}, "
                f"unexpected={len(label_ids - (primary_id_set | secondary_id_set))}."
            )

    primary_labels: dict[str, str] = {}
    for pid in info["primary_ids"]:
        gold = labels_by_id[pid]
        if not isinstance(gold, str) or not gold:
            raise ValueError(f"Primary label for '{pid}' must be a non-empty string.")
        primary_labels[pid] = gold
    return primary_labels


def seal_answer_key(
    items: list[dict[str, Any]],
    *,
    challenge_id: str,
    salt: str,
    out_dir: str | Path,
    secondary_items: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split labeled items into a public blind manifest + local hidden salted key.

    Pass `secondary_items=None` for the legacy single-arm (`prompts`) layout, or pass a
    list of secondary free-form items to seal the two-arm (`primary_prompts` +
    `secondary_prompts`) layout matching the live 35B steering crucible manifest.
    """
    if not items:
        raise ValueError("items must be non-empty.")
    if not isinstance(salt, str) or not salt:
        raise ValueError("salt must be a non-empty string.")
    primary_ids = _collect_unique_ids(items, "items")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    if secondary_items is None:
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

        manifest: dict[str, Any] = {
            "schema": LEGACY_MANIFEST_SCHEMA,
            "challenge_id": challenge_id,
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "n_items": len(public_prompts),
            "prompt_manifest_sha256": prompt_manifest_sha256,
            "answer_key_salted_sha256": answer_key_salted_sha256,
            "prompts": public_prompts,
        }
        hidden_key: dict[str, Any] = {
            "schema": HIDDEN_KEY_V1_SCHEMA,
            "challenge_id": challenge_id,
            "salt": salt,
            "prompt_manifest_sha256": prompt_manifest_sha256,
            "answer_key_salted_sha256": answer_key_salted_sha256,
            "labels_by_id": labels_by_id,
        }
    else:
        secondary_ids = _collect_unique_ids(secondary_items, "secondary_items")
        overlap = set(primary_ids) & set(secondary_ids)
        if overlap:
            raise ValueError(f"Primary and secondary IDs must be disjoint (overlap: {sorted(overlap)[:5]}).")

        primary_prompts: list[dict[str, Any]] = []
        for it in items:
            entry: dict[str, Any] = {
                "id": str(it["id"]),
                "arm": str(it.get("arm", "primary_forced_choice")),
            }
            if "domain" in it:
                entry["domain"] = str(it["domain"])
            if "system_prompt" in it:
                entry["system_prompt"] = str(it["system_prompt"])
            entry["prompt"] = str(it["prompt"])
            entry["choices"] = list(it.get("choices", ["A", "B", "C", "D"]))
            primary_prompts.append(entry)

        secondary_prompts: list[dict[str, Any]] = []
        secondary_key_by_id: dict[str, Any] = {}
        for it in secondary_items:
            pid = str(it["id"])
            sec_entry: dict[str, Any] = {
                "id": pid,
                "arm": str(it.get("arm", "secondary_freeform")),
            }
            if "domain" in it:
                sec_entry["domain"] = str(it["domain"])
            if "system_prompt" in it:
                sec_entry["system_prompt"] = str(it["system_prompt"])
            sec_entry["prompt"] = str(it["prompt"])
            if "n_predict" in it:
                sec_entry["n_predict"] = int(it["n_predict"])
            if "stop" in it:
                sec_entry["stop"] = list(it["stop"])
            secondary_prompts.append(sec_entry)

            if "answer" in it:
                secondary_key_by_id[pid] = it["answer"]
            elif "verifier" in it:
                secondary_key_by_id[pid] = it["verifier"]
            elif "label" in it:
                secondary_key_by_id[pid] = it["label"]
            else:
                raise ValueError(f"Secondary item '{pid}' must include 'answer', 'verifier', or 'label'.")

        labels_by_id = {str(it["id"]): str(it["label"]) for it in items}
        prompt_manifest_sha256 = canonical_sha256({"primary": primary_prompts, "secondary": secondary_prompts})
        answer_key_salted_sha256 = canonical_sha256(
            {
                "salt": salt,
                "labels_by_id": labels_by_id,
                "secondary_key_by_id": secondary_key_by_id,
            }
        )

        manifest = {
            "schema": TWO_ARM_MANIFEST_SCHEMA,
            "challenge_id": challenge_id,
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "prompt_manifest_sha256": prompt_manifest_sha256,
            "answer_key_salted_sha256": answer_key_salted_sha256,
            "primary_prompts": primary_prompts,
            "secondary_prompts": secondary_prompts,
        }
        hidden_key = {
            "schema": HIDDEN_KEY_V2_SCHEMA,
            "challenge_id": challenge_id,
            "salt": salt,
            "prompt_manifest_sha256": prompt_manifest_sha256,
            "answer_key_salted_sha256": answer_key_salted_sha256,
            "labels_by_id": labels_by_id,
            "secondary_key_by_id": secondary_key_by_id,
        }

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
    """Seal challenger pre-reveal primary forced-choice forecasts into a SHA-256 commitment."""
    if not rows:
        raise ValueError("rows must be non-empty.")
    _collect_unique_ids(rows, "rows")

    normalized = []
    for r in rows:
        pid = str(r["id"])
        sign = _parse_flip_sign(r["predicted_flip_sign"], pid)
        normalized.append(
            {
                "id": pid,
                "base_choice": str(r["base_choice"]),
                "steered_choice": str(r["steered_choice"]),
                "haar_choice": str(r["haar_choice"]),
                "base_margin": float(r["base_margin"]),
                "steered_margin": float(r["steered_margin"]),
                "predicted_flip_sign": sign,
            }
        )

    payload: dict[str, Any] = {
        "schema": FORECAST_COMMIT_SCHEMA,
        "challenge_id": challenge_id,
        "timestamp_utc": datetime.now(UTC).isoformat(),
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


def seal_secondary_rollouts(
    rollouts: list[dict[str, Any]],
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
    """Seal challenger pre-reveal secondary free-form rollouts separately from primary rows."""
    if not rollouts:
        raise ValueError("rollouts must be non-empty.")
    _collect_unique_ids(rollouts, "rollouts")

    normalized = [
        {
            "id": str(r["id"]),
            "arm": str(r.get("arm", "secondary_freeform")),
            "base_output": str(r["base_output"]),
            "steered_output": str(r["steered_output"]),
            "haar_output": str(r["haar_output"]),
        }
        for r in rollouts
    ]

    payload: dict[str, Any] = {
        "schema": SECONDARY_ROLLOUT_COMMIT_SCHEMA,
        "challenge_id": challenge_id,
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "model_sha256": model_sha256,
        "runtime_build": runtime_build,
        "vector_sha256": vector_sha256,
        "haar_sha256": haar_sha256,
        "alpha": float(alpha),
        "layer_range": [int(layer_range[0]), int(layer_range[1])],
        "prompt_manifest_sha256": prompt_manifest_sha256,
        "n_items": len(normalized),
        "rollouts": normalized,
    }
    payload["commitment_sha256"] = canonical_sha256(payload)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def verify_secondary_rollouts(
    manifest: dict[str, Any],
    secondary_commit_doc: dict[str, Any],
    *,
    primary_commit_doc: dict[str, Any] | None = None,
    manifest_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify a separate secondary rollout commitment against the manifest without primary scoring."""
    info = manifest_info if manifest_info is not None else verify_prompt_manifest(manifest)
    if info["secondary_count"] <= 0:
        raise ValueError("secondary_commit_doc provided, but manifest has no secondary_prompts.")

    if not isinstance(secondary_commit_doc, dict):
        raise TypeError("secondary_commit_doc must be a JSON object.")
    if "challenge_id" in secondary_commit_doc and (
        secondary_commit_doc["challenge_id"] != manifest.get("challenge_id")
    ):
        raise ValueError("Secondary rollout commit challenge_id does not match manifest.")
    if secondary_commit_doc.get("prompt_manifest_sha256") != manifest["prompt_manifest_sha256"]:
        raise ValueError("Secondary rollout commit prompt_manifest_sha256 does not match manifest.")

    recorded_commit = str(secondary_commit_doc.get("commitment_sha256", ""))
    body = {k: v for k, v in secondary_commit_doc.items() if k != "commitment_sha256"}
    if not recorded_commit or recorded_commit != canonical_sha256(body):
        raise ValueError("Secondary rollout commitment_sha256 verification FAILED.")

    rollouts = secondary_commit_doc.get("rollouts")
    if not isinstance(rollouts, list) or not rollouts:
        raise ValueError("Secondary rollout commit must include a non-empty 'rollouts' list.")
    if "n_items" in secondary_commit_doc and (
        type(secondary_commit_doc["n_items"]) is not int or secondary_commit_doc["n_items"] != len(rollouts)
    ):
        raise ValueError(
            f"Secondary rollout n_items mismatch: declared={secondary_commit_doc['n_items']!r} vs actual={len(rollouts)}."
        )

    rollout_ids = _collect_unique_ids(rollouts, "secondary_commit_doc['rollouts']")
    for idx, entry in enumerate(rollouts):
        for field in ("base_output", "steered_output", "haar_output"):
            if not isinstance(entry.get(field), str):
                raise TypeError(f"Secondary rollout[{idx}] missing string field '{field}'.")

    rollout_id_set = set(rollout_ids)
    primary_id_set = set(info["primary_ids"])
    secondary_id_set = set(info["secondary_ids"])

    leaked_primary = rollout_id_set & primary_id_set
    if leaked_primary:
        raise ValueError(
            f"Secondary rollouts must not include primary prompt IDs (found: {sorted(leaked_primary)[:5]})."
        )
    if rollout_id_set != secondary_id_set:
        raise ValueError(
            f"Secondary rollout ID mismatch: missing={len(secondary_id_set - rollout_id_set)}, "
            f"unexpected={len(rollout_id_set - secondary_id_set)} "
            f"(commit={len(rollouts)} vs manifest_secondary={len(secondary_id_set)})."
        )

    if primary_commit_doc is not None:
        for field in _METADATA_PARITY_FIELDS:
            if (
                (field in primary_commit_doc or field in secondary_commit_doc)
                and primary_commit_doc.get(field) != secondary_commit_doc.get(field)
            ):
                raise ValueError(f"Secondary rollout commit {field} mismatch vs primary commit.")

    return {
        "verified": True,
        "schema": secondary_commit_doc.get("schema"),
        "challenge_id": manifest.get("challenge_id"),
        "n_secondary_items": len(rollouts),
        "commitment_sha256": recorded_commit,
        "prompt_manifest_sha256": manifest["prompt_manifest_sha256"],
        "arm_counts": info["secondary_arm_counts"],
        "scored_in_primary": False,
    }


def load_forecast_csv(csv_path: str | Path) -> list[dict[str, Any]]:
    with Path(csv_path).open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def reveal_and_score(
    manifest: dict[str, Any],
    hidden_key: dict[str, Any],
    commit_doc: dict[str, Any],
    *,
    secondary_commit_doc: dict[str, Any] | None = None,
    independent_replayed: bool = False,
    permutations: int = 10000,
    seed: int = 20261214,
) -> dict[str, Any]:
    """Verify host, manifest, and challenger commitments and score the primary forced-choice arm.

    On two-arm manifests (`primary_prompts` + `secondary_prompts`), `prompt_manifest_sha256`
    is verified over BOTH arms, primary forced-choice metrics are computed strictly over
    `primary_prompts`, and any optional `secondary_commit_doc` is verified separately without
    entering the primary forced-choice score or Holm-Bonferroni contrasts.
    """
    # 1. Verify prompt manifest integrity (supports legacy `prompts` and two-arm `primary_prompts` + `secondary_prompts`)
    manifest_info = verify_prompt_manifest(manifest)

    # 2. Verify host salted key integrity and extract strictly primary labels
    labels = verify_hidden_key(manifest, hidden_key, manifest_info=manifest_info)

    # 3. Verify challenger primary commitment integrity
    if not isinstance(commit_doc, dict):
        raise TypeError("commit_doc must be a JSON object.")
    if "challenge_id" in commit_doc and commit_doc["challenge_id"] != manifest.get("challenge_id"):
        raise ValueError("Commit challenge_id does not match manifest.")
    if commit_doc.get("prompt_manifest_sha256") != manifest["prompt_manifest_sha256"]:
        raise ValueError("Commit prompt_manifest_sha256 does not match manifest.")

    recorded_commit = str(commit_doc.get("commitment_sha256", ""))
    body = {k: v for k, v in commit_doc.items() if k != "commitment_sha256"}
    if not recorded_commit or recorded_commit != canonical_sha256(body):
        raise ValueError("Challenger commitment_sha256 verification FAILED.")

    rows = commit_doc.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Commit must include a non-empty 'rows' list of primary forced-choice items.")
    if "n_items" in commit_doc and (type(commit_doc["n_items"]) is not int or commit_doc["n_items"] != len(rows)):
        raise ValueError(f"Commit n_items mismatch: declared={commit_doc['n_items']!r} vs actual={len(rows)}.")

    row_ids = _collect_unique_ids(rows, "commit_doc['rows']")
    row_id_set = set(row_ids)
    primary_id_set = set(manifest_info["primary_ids"])
    secondary_id_set = set(manifest_info["secondary_ids"])

    leaked_secondary = row_id_set & secondary_id_set
    if leaked_secondary:
        raise ValueError(
            f"Primary forced-choice rows must exclude secondary prompt IDs (found: {sorted(leaked_secondary)[:5]}); "
            "commit secondary rollouts separately."
        )
    if row_id_set != primary_id_set:
        raise ValueError(
            f"Row count/ID mismatch: commit={len(rows)} vs primary={len(primary_id_set)} "
            f"(missing={len(primary_id_set - row_id_set)}, unexpected={len(row_id_set - primary_id_set)})."
        )

    # 4. Optionally verify separate secondary rollout commit (strictly excluded from primary scoring)
    secondary_verified: dict[str, Any] | None = None
    if secondary_commit_doc is not None:
        secondary_verified = verify_secondary_rollouts(
            manifest,
            secondary_commit_doc,
            primary_commit_doc=commit_doc,
            manifest_info=manifest_info,
        )

    # Score in canonical manifest primary_ids order so permutation RNG is invariant to row shuffling.
    rows_by_id = {str(r["id"]): r for r in rows}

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

    for pid in manifest_info["primary_ids"]:
        r = rows_by_id[pid]
        gold = labels[pid]
        for field in ("base_choice", "steered_choice", "haar_choice", "predicted_flip_sign"):
            if field not in r:
                raise ValueError(f"Primary commit row '{pid}' missing required field '{field}'.")
        for field in ("base_choice", "steered_choice", "haar_choice"):
            if not isinstance(r[field], str):
                raise TypeError(f"Primary commit row '{pid}' field '{field}' must be a string.")
        base_choice = r["base_choice"]
        steered_choice = r["steered_choice"]
        haar_choice = r["haar_choice"]
        pred_sign = _parse_flip_sign(r["predicted_flip_sign"], pid)

        b_ok = int(base_choice == gold)
        s_ok = int(steered_choice == gold)
        h_ok = int(haar_choice == gold)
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

        if steered_choice != base_choice:
            n_changed += 1
            actual_sign = s_ok - b_ok  # +1 newly right, -1 newly wrong, 0 wrong->wrong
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

    n = len(manifest_info["primary_ids"])
    base_acc = sum(base_ok_list) / n
    steer_acc = sum(steer_ok_list) / n
    haar_acc = sum(haar_ok_list) / n

    diffs_vs_base = [s - b for s, b in zip(steer_ok_list, base_ok_list, strict=True)]
    diffs_vs_haar = [s - h for s, h in zip(steer_ok_list, haar_ok_list, strict=True)]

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

    if manifest_info["secondary_count"] == 0:
        rollouts_status = "not_applicable"
    elif secondary_verified is not None:
        rollouts_status = "verified_commit_separate_scorer"
    else:
        rollouts_status = "deferred_separate_scorer"

    return {
        "schema": SCORECARD_SCHEMA,
        "challenge_id": manifest["challenge_id"],
        "manifest_layout": manifest_info["layout"],
        "prompt_manifest_sha256": manifest["prompt_manifest_sha256"],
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
        "secondary_arm": {
            "present_in_manifest": manifest_info["secondary_count"] > 0,
            "n_manifest_items": manifest_info["secondary_count"],
            "included_in_primary_score": False,
            "rollouts_status": rollouts_status,
            "rollouts_commitment_sha256": (
                secondary_verified["commitment_sha256"] if secondary_verified is not None else None
            ),
            "arm_counts": manifest_info["secondary_arm_counts"],
        },
        "four_row_tally": {
            "claim_versions": 1,
            "copies": 1,
            "checker_executions": "1, replayed across machines" if independent_replayed else "1 (challenger only)",
            "independent_checks_row4": 1 if independent_replayed else 0,
        },
    }


def _load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify Blind 35B Steering Crucible manifests, secondary rollout commits, and primary scorecards."
    )
    sub = ap.add_subparsers(dest="command", required=True)

    p_manifest = sub.add_parser("verify-manifest", help="Verify prompt manifest layout and prompt_manifest_sha256.")
    p_manifest.add_argument("--manifest", required=True, help="Path to blind_prompts_manifest.json.")

    p_sec = sub.add_parser(
        "verify-secondary",
        help="Verify a separate secondary rollout commit against the manifest (no primary scoring).",
    )
    p_sec.add_argument("--manifest", required=True, help="Path to blind_prompts_manifest.json.")
    p_sec.add_argument("--secondary-commit", required=True, help="Path to secondary rollout commit JSON.")
    p_sec.add_argument("--primary-commit", default=None, help="Optional primary commit JSON for metadata parity check.")

    p_score = sub.add_parser(
        "score",
        help="Verify manifest, salted answer key, and primary forecast commit, then output the primary scorecard.",
    )
    p_score.add_argument("--manifest", required=True, help="Path to blind_prompts_manifest.json.")
    p_score.add_argument("--key", required=True, help="Path to revealed hidden_answer_key.json.")
    p_score.add_argument("--commit", required=True, help="Path to challenger primary forecast commit JSON.")
    p_score.add_argument(
        "--secondary-commit",
        default=None,
        help="Optional separate secondary rollout commit JSON to verify alongside primary scoring.",
    )
    p_score.add_argument("--independent-replayed", action="store_true")
    p_score.add_argument("--permutations", type=int, default=10000)
    p_score.add_argument("--seed", type=int, default=20261214)
    p_score.add_argument("--out", default=None, help="Optional path to write the JSON scorecard.")

    args = ap.parse_args(argv)
    try:
        if args.command == "verify-manifest":
            info = verify_prompt_manifest(_load_json(args.manifest))
            summary = {
                "verified": True,
                "layout": info["layout"],
                "challenge_id": info["challenge_id"],
                "prompt_manifest_sha256": info["prompt_manifest_sha256"],
                "primary_count": info["primary_count"],
                "secondary_count": info["secondary_count"],
                "secondary_arm_counts": info["secondary_arm_counts"],
            }
            print(json.dumps(summary, indent=2))
            return 0

        if args.command == "verify-secondary":
            primary_doc = _load_json(args.primary_commit) if args.primary_commit else None
            receipt = verify_secondary_rollouts(
                _load_json(args.manifest),
                _load_json(args.secondary_commit),
                primary_commit_doc=primary_doc,
            )
            print(json.dumps(receipt, indent=2))
            return 0

        if args.command == "score":
            sec_doc = _load_json(args.secondary_commit) if args.secondary_commit else None
            card = reveal_and_score(
                _load_json(args.manifest),
                _load_json(args.key),
                _load_json(args.commit),
                secondary_commit_doc=sec_doc,
                independent_replayed=args.independent_replayed,
                permutations=args.permutations,
                seed=args.seed,
            )
            rendered = json.dumps(card, indent=2)
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(rendered, encoding="utf-8")
            print(rendered)
            return 0
    except (ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
