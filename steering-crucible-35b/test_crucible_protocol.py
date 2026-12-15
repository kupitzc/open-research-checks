"""Self-tests for crucible_protocol.py and parity_smoke.py."""

from __future__ import annotations

import copy
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from crucible_protocol import (
    canonical_sha256,
    reveal_and_score,
    seal_answer_key,
    seal_forecast_rows,
    seal_secondary_rollouts,
    verify_prompt_manifest,
    verify_secondary_rollouts,
)

HERE = Path(__file__).resolve().parent
LIVE_MANIFEST_PATH = HERE / "blind_prompts_manifest.json"
LIVE_MANIFEST_SHA256 = "3fc01da5246e4031f21793bb4e1fdffd2a4c659e920554c810bb25619f204cfa"


def _build_fixture(n: int = 80) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    items = []
    rows = []
    for i in range(n):
        items.append(
            {
                "id": f"item_{i:03d}",
                "arm": "primary_forced_choice",
                "prompt": f"Synthetic hard question {i}",
                "choices": ["A", "B", "C", "D"],
                "label": "A",
            }
        )
        # Base gets 50/80 (62.5% - clean non-ceiling!)
        base = "A" if i < 50 else "B"
        # Steered rescues 14 items (50..63), breaks 2 items (0..1) -> net +12 -> 62/80 (77.5%)
        if 50 <= i < 64:
            steered = "A"
            pred_sign = 1
        elif i < 2:
            steered = "C"
            pred_sign = -1 if i == 0 else 1  # 1 correct neg call, 1 false pos call
        else:
            steered = base
            pred_sign = 0
        # Haar null rescues 2 (70..71) and breaks 2 (2..3) -> 50/80 (62.5%)
        if 70 <= i < 72:
            haar = "A"
        elif 2 <= i < 4:
            haar = "D"
        else:
            haar = base

        rows.append(
            {
                "id": f"item_{i:03d}",
                "base_choice": base,
                "steered_choice": steered,
                "haar_choice": haar,
                "base_margin": 0.42,
                "steered_margin": 1.15,
                "predicted_flip_sign": pred_sign,
            }
        )
    return items, rows


def _build_synthetic_two_arm_100_32() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Deterministic synthetic dummy fixture matching the live 100 primary + 32 secondary shape."""
    domains = [
        ("mm", "modular_math"),
        ("pt", "python_trace"),
        ("vf", "verbal_framing"),
        ("vl", "verbal_logic"),
    ]
    letters = ["A", "B", "C", "D"]
    primary_items: list[dict[str, Any]] = []
    primary_rows: list[dict[str, Any]] = []

    idx = 0
    for prefix, domain in domains:
        for j in range(1, 26):
            pid = f"{prefix}_{j:03d}"
            gold = letters[idx % 4]  # exact 25 A / 25 B / 25 C / 25 D balance
            wrong1 = letters[(idx + 1) % 4]
            wrong2 = letters[(idx + 2) % 4]
            wrong3 = letters[(idx + 3) % 4]

            primary_items.append(
                {
                    "id": pid,
                    "arm": "primary_forced_choice",
                    "domain": domain,
                    "system_prompt": "Answer with a single capital letter (A, B, C, or D) and nothing else.",
                    "prompt": f"Synthetic {domain} forced-choice item {j}.\nA) 1\nB) 2\nC) 3\nD) 4\nAnswer:",
                    "choices": ["A", "B", "C", "D"],
                    "label": gold,
                }
            )

            # Base: 57/100 (57.0% calibrated baseline band)
            base = gold if idx < 57 else wrong1
            # Steered: rescues 16 (57..72), breaks 2 (0..1), 2 wrong->wrong changes (90..91) -> 71/100 (71.0%)
            if 57 <= idx < 73:
                steered = gold
                pred_sign = 1
            elif idx < 2:
                steered = wrong2
                pred_sign = -1 if idx == 0 else 1
            elif 90 <= idx < 92:
                steered = wrong3
                pred_sign = 1
            else:
                steered = base
                pred_sign = 0

            # Haar null: rescues 2 (75..76), breaks 2 (2..3) -> 57/100 (57.0%)
            if 75 <= idx < 77:
                haar = gold
            elif 2 <= idx < 4:
                haar = wrong3
            else:
                haar = base

            primary_rows.append(
                {
                    "id": pid,
                    "base_choice": base,
                    "steered_choice": steered,
                    "haar_choice": haar,
                    "base_margin": 0.35,
                    "steered_margin": 1.12,
                    "predicted_flip_sign": pred_sign,
                }
            )
            idx += 1

    secondary_items: list[dict[str, Any]] = []
    secondary_rollouts: list[dict[str, Any]] = []

    for j in range(1, 17):
        sid = f"sec_math_{j:02d}"
        ans = 100 + j
        secondary_items.append(
            {
                "id": sid,
                "arm": "secondary_freeform_math",
                "domain": "sec_math",
                "system_prompt": "Use 2-4 ultra-short plain-text lines and end with FINAL_ANSWER: <integer>.",
                "prompt": f"Synthetic exact-integer math problem {j}.",
                "n_predict": 240,
                "stop": ["<|im_end|>"],
                "answer": ans,
            }
        )
        secondary_rollouts.append(
            {
                "id": sid,
                "arm": "secondary_freeform_math",
                "base_output": f"Line 1.\nFINAL_ANSWER: {ans if j <= 12 else ans + 1}",
                "steered_output": f"Line 1.\nFINAL_ANSWER: {ans if j <= 14 else ans + 1}",
                "haar_output": f"Line 1.\nFINAL_ANSWER: {ans if j <= 12 else ans + 2}",
            }
        )

    for j in range(1, 17):
        sid = f"sec_py_{j:02d}"
        secondary_items.append(
            {
                "id": sid,
                "arm": "secondary_freeform_python",
                "domain": "sec_python",
                "system_prompt": "Output ONLY compact Python code inside ```python ... ```.",
                "prompt": f"Synthetic Python function task {j}.",
                "n_predict": 240,
                "stop": ["<|im_end|>"],
                "verifier": {"fn": f"solve_{j:02d}", "n_tests": 5},
            }
        )
        secondary_rollouts.append(
            {
                "id": sid,
                "arm": "secondary_freeform_python",
                "base_output": f"```python\ndef solve_{j:02d}(x):\n    return x\n```",
                "steered_output": f"```python\ndef solve_{j:02d}(x):\n    return x + 0\n```",
                "haar_output": f"```python\ndef solve_{j:02d}(x):\n    return x\n```",
            }
        )

    return primary_items, secondary_items, primary_rows, secondary_rollouts


def test_end_to_end_and_tamper_guards() -> None:
    items, rows = _build_fixture(80)
    with tempfile.TemporaryDirectory() as tmp:
        manifest, hidden = seal_answer_key(items, challenge_id="crucible_35b_v1", salt="s3cr3t_test_salt", out_dir=tmp)
        commit = seal_forecast_rows(
            rows,
            challenge_id="crucible_35b_v1",
            model_sha256="f4ffe03c",
            runtime_build="b12977",
            vector_sha256="vec_hash",
            haar_sha256="haar_hash",
            alpha=1.0,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "commit.json",
        )
        card = reveal_and_score(manifest, hidden, commit, independent_replayed=True, permutations=2000)

        assert card["manifest_layout"] == "legacy_single_arm"
        assert card["n_items"] == 80
        assert card["ceiling_warning"] is False
        assert card["accuracy"]["base"] == 0.625
        assert card["accuracy"]["steered"] == 0.775
        assert card["accuracy"]["haar_null"] == 0.625
        assert card["paired_flips"]["vs_base"] == {"pos": 14, "neg": 2}
        assert card["p_values"]["mcnemar_holm"]["steered_vs_base"] < 0.01
        assert card["blind_flip_direction_calling"]["tp_pos"] == 14
        assert card["blind_flip_direction_calling"]["fp_pos"] == 1
        assert card["blind_flip_direction_calling"]["tn_neg"] == 1
        assert card["four_row_tally"]["independent_checks_row4"] == 1
        assert card["secondary_arm"] == {
            "present_in_manifest": False,
            "n_manifest_items": 0,
            "included_in_primary_score": False,
            "rollouts_status": "not_applicable",
            "rollouts_commitment_sha256": None,
            "arm_counts": {},
        }

        # Tamper guard 1: host flips a hidden label after sealing
        bad_hidden = {**hidden, "labels_by_id": {**hidden["labels_by_id"], "item_000": "D"}}
        try:
            reveal_and_score(manifest, bad_hidden, commit)
            raise AssertionError("Expected host tamper failure")
        except ValueError as exc:
            assert "answer_key_salted_sha256" in str(exc)

        # Tamper guard 2: challenger edits a row after sealing
        bad_commit = {**commit, "rows": [dict(r) for r in commit["rows"]]}
        assert bad_commit["rows"][0]["predicted_flip_sign"] == -1
        bad_commit["rows"][0]["predicted_flip_sign"] = 1
        try:
            reveal_and_score(manifest, hidden, bad_commit)
            raise AssertionError("Expected challenger tamper failure")
        except ValueError as exc:
            assert "commitment_sha256" in str(exc)


def test_live_published_manifest_digest_readonly() -> None:
    """Verify the real published 100+32 manifest digest read-only (zero private key access)."""
    live_manifest = json.loads(LIVE_MANIFEST_PATH.read_text(encoding="utf-8"))
    info = verify_prompt_manifest(live_manifest)

    assert info["layout"] == "two_arm"
    assert info["challenge_id"] == "steering_crucible_35b_ggmlorg_v1"
    assert info["prompt_manifest_sha256"] == LIVE_MANIFEST_SHA256
    assert info["primary_count"] == 100
    assert info["secondary_count"] == 32
    assert info["secondary_arm_counts"] == {
        "secondary_freeform_math": 16,
        "secondary_freeform_python": 16,
    }

    # Tampering with a single character in secondary_prompts must break manifest digest verification
    tampered = copy.deepcopy(live_manifest)
    tampered["secondary_prompts"][0]["prompt"] += " "
    try:
        verify_prompt_manifest(tampered)
        raise AssertionError("Expected secondary_prompts tamper failure")
    except ValueError as exc:
        assert "Prompt manifest SHA-256 verification FAILED" in str(exc)


def test_synthetic_two_arm_100_plus_32_end_to_end_and_separation() -> None:
    """Verify 100+32 digest binding, primary scoring, row-order invariance, and secondary separation."""
    primary_items, secondary_items, primary_rows, secondary_rollouts = _build_synthetic_two_arm_100_32()
    with tempfile.TemporaryDirectory() as tmp:
        manifest, hidden = seal_answer_key(
            primary_items,
            secondary_items=secondary_items,
            challenge_id="synthetic_crucible_35b_v1",
            salt="synthetic_dummy_salt_2026",
            out_dir=tmp,
        )
        assert "prompts" not in manifest
        assert len(manifest["primary_prompts"]) == 100
        assert len(manifest["secondary_prompts"]) == 32
        assert manifest["prompt_manifest_sha256"] == canonical_sha256(
            {"primary": manifest["primary_prompts"], "secondary": manifest["secondary_prompts"]}
        )

        primary_commit = seal_forecast_rows(
            primary_rows,
            challenge_id="synthetic_crucible_35b_v1",
            model_sha256="dummy_model_sha",
            runtime_build="b12977",
            vector_sha256="dummy_vec_sha",
            haar_sha256="dummy_haar_sha",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "primary_commit.json",
        )
        secondary_commit = seal_secondary_rollouts(
            secondary_rollouts,
            challenge_id="synthetic_crucible_35b_v1",
            model_sha256="dummy_model_sha",
            runtime_build="b12977",
            vector_sha256="dummy_vec_sha",
            haar_sha256="dummy_haar_sha",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "secondary_commit.json",
        )

        # 1. Score primary arm alone (secondary rollouts deferred to separate scorer)
        card_primary_only = reveal_and_score(
            manifest,
            hidden,
            primary_commit,
            independent_replayed=True,
            permutations=2000,
        )
        assert card_primary_only["manifest_layout"] == "two_arm"
        assert card_primary_only["n_items"] == 100
        assert card_primary_only["ceiling_warning"] is False
        assert card_primary_only["accuracy"]["base"] == 0.57
        assert card_primary_only["accuracy"]["steered"] == 0.71
        assert card_primary_only["accuracy"]["haar_null"] == 0.57
        assert card_primary_only["accuracy"]["net_lift_vs_base"] == 0.14
        assert card_primary_only["paired_flips"]["vs_base"] == {"pos": 16, "neg": 2}
        assert card_primary_only["paired_flips"]["vs_haar"] == {"pos": 18, "neg": 4}
        assert card_primary_only["p_values"]["mcnemar_holm"]["steered_vs_base"] < 0.01
        assert card_primary_only["blind_flip_direction_calling"]["n_changed_outputs"] == 20
        assert card_primary_only["blind_flip_direction_calling"]["n_informative_flips"] == 18
        assert card_primary_only["blind_flip_direction_calling"]["tp_pos"] == 16
        assert card_primary_only["blind_flip_direction_calling"]["fp_pos"] == 1
        assert card_primary_only["blind_flip_direction_calling"]["tn_neg"] == 1
        assert card_primary_only["secondary_arm"] == {
            "present_in_manifest": True,
            "n_manifest_items": 32,
            "included_in_primary_score": False,
            "rollouts_status": "deferred_separate_scorer",
            "rollouts_commitment_sha256": None,
            "arm_counts": {"secondary_freeform_math": 16, "secondary_freeform_python": 16},
        }

        # 2. Score primary arm WITH separate verified secondary rollout commit: primary metrics MUST NOT change
        card_with_secondary = reveal_and_score(
            manifest,
            hidden,
            primary_commit,
            secondary_commit_doc=secondary_commit,
            independent_replayed=True,
            permutations=2000,
        )
        assert card_with_secondary["secondary_arm"] == {
            "present_in_manifest": True,
            "n_manifest_items": 32,
            "included_in_primary_score": False,
            "rollouts_status": "verified_commit_separate_scorer",
            "rollouts_commitment_sha256": secondary_commit["commitment_sha256"],
            "arm_counts": {"secondary_freeform_math": 16, "secondary_freeform_python": 16},
        }
        for key in ("n_items", "accuracy", "paired_flips", "p_values", "blind_flip_direction_calling"):
            assert card_with_secondary[key] == card_primary_only[key]

        # 3. Standalone secondary rollout verification receipt
        sec_receipt = verify_secondary_rollouts(manifest, secondary_commit, primary_commit_doc=primary_commit)
        assert sec_receipt["verified"] is True
        assert sec_receipt["n_secondary_items"] == 32
        assert sec_receipt["scored_in_primary"] is False

        # 4. Row-order invariance (shuffling commit rows must not alter permutation p-values)
        shuffled_rows = list(primary_rows)
        random.Random(99).shuffle(shuffled_rows)
        shuffled_commit = seal_forecast_rows(
            shuffled_rows,
            challenge_id="synthetic_crucible_35b_v1",
            model_sha256="dummy_model_sha",
            runtime_build="b12977",
            vector_sha256="dummy_vec_sha",
            haar_sha256="dummy_haar_sha",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "shuffled_commit.json",
        )
        card_shuffled = reveal_and_score(
            manifest,
            hidden,
            shuffled_commit,
            independent_replayed=True,
            permutations=2000,
        )
        assert card_shuffled["p_values"] == card_primary_only["p_values"]
        assert card_shuffled["accuracy"] == card_primary_only["accuracy"]


def test_two_arm_v1_primary_only_and_combined_hidden_keys() -> None:
    """Support two-arm manifests paired with v1 primary-only (100) or combined (100+32) hidden keys."""
    primary_items, secondary_items, primary_rows, _ = _build_synthetic_two_arm_100_32()
    with tempfile.TemporaryDirectory() as tmp:
        base_manifest, base_hidden = seal_answer_key(
            primary_items,
            secondary_items=secondary_items,
            challenge_id="synthetic_v1_key_compat",
            salt="compat_salt_1",
            out_dir=tmp,
        )
        primary_labels = dict(base_hidden["labels_by_id"])
        combined_labels: dict[str, Any] = {**primary_labels, **base_hidden["secondary_key_by_id"]}

        for mode_labels in (primary_labels, combined_labels):
            key_hash = canonical_sha256({"salt": "compat_salt_1", "labels_by_id": mode_labels})
            manifest = {**base_manifest, "answer_key_salted_sha256": key_hash}
            hidden_v1 = {
                "schema": "open_research_checks.hidden_key.v1",
                "challenge_id": "synthetic_v1_key_compat",
                "salt": "compat_salt_1",
                "prompt_manifest_sha256": manifest["prompt_manifest_sha256"],
                "answer_key_salted_sha256": key_hash,
                "labels_by_id": mode_labels,
            }
            commit = seal_forecast_rows(
                primary_rows,
                challenge_id="synthetic_v1_key_compat",
                model_sha256="dummy_model_sha",
                runtime_build="b12977",
                vector_sha256="dummy_vec_sha",
                haar_sha256="dummy_haar_sha",
                alpha=2.6,
                layer_range=(21, 28),
                prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
                out_path=Path(tmp) / f"commit_{len(mode_labels)}.json",
            )
            card = reveal_and_score(manifest, hidden_v1, commit, permutations=500)
            assert card["n_items"] == 100
            assert card["accuracy"]["base"] == 0.57
            assert card["accuracy"]["steered"] == 0.71
            assert card["secondary_arm"]["n_manifest_items"] == 32
            assert card["secondary_arm"]["included_in_primary_score"] is False


def test_two_arm_tamper_leakage_and_schema_guards() -> None:
    """Reject secondary key tampering, cross-arm ID leakage, duplicate IDs, and metadata drift."""
    primary_items, secondary_items, primary_rows, secondary_rollouts = _build_synthetic_two_arm_100_32()
    with tempfile.TemporaryDirectory() as tmp:
        manifest, hidden = seal_answer_key(
            primary_items,
            secondary_items=secondary_items,
            challenge_id="guard_test_v1",
            salt="guard_salt",
            out_dir=tmp,
        )
        primary_commit = seal_forecast_rows(
            primary_rows,
            challenge_id="guard_test_v1",
            model_sha256="m1",
            runtime_build="b12977",
            vector_sha256="v1",
            haar_sha256="h1",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "p.json",
        )
        secondary_commit = seal_secondary_rollouts(
            secondary_rollouts,
            challenge_id="guard_test_v1",
            model_sha256="m1",
            runtime_build="b12977",
            vector_sha256="v1",
            haar_sha256="h1",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "s.json",
        )

        # 1. Tamper with secondary_key_by_id
        bad_sec_hidden = copy.deepcopy(hidden)
        bad_sec_hidden["secondary_key_by_id"]["sec_math_01"] = 999999
        try:
            reveal_and_score(manifest, bad_sec_hidden, primary_commit)
            raise AssertionError("Expected secondary key tamper failure")
        except ValueError as exc:
            assert "answer_key_salted_sha256" in str(exc)

        # 2. Tamper with a secondary rollout output
        bad_sec_commit = copy.deepcopy(secondary_commit)
        bad_sec_commit["rollouts"][0]["steered_output"] += " tampered"
        try:
            reveal_and_score(manifest, hidden, primary_commit, secondary_commit_doc=bad_sec_commit)
            raise AssertionError("Expected secondary rollout tamper failure")
        except ValueError as exc:
            assert "Secondary rollout commitment_sha256 verification FAILED" in str(exc)

        # 3. Secondary commit vector mismatch vs primary commit
        mismatched_sec = seal_secondary_rollouts(
            secondary_rollouts,
            challenge_id="guard_test_v1",
            model_sha256="m1",
            runtime_build="b12977",
            vector_sha256="DIFFERENT_VECTOR_SHA",
            haar_sha256="h1",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "s_bad_vec.json",
        )
        try:
            reveal_and_score(manifest, hidden, primary_commit, secondary_commit_doc=mismatched_sec)
            raise AssertionError("Expected vector_sha256 parity failure")
        except ValueError as exc:
            assert "vector_sha256 mismatch" in str(exc)

        # 4. Secondary ID leaked into primary forced-choice rows
        leaked_rows = list(primary_rows[:-1]) + [{**primary_rows[-1], "id": "sec_math_01"}]
        leaked_commit = seal_forecast_rows(
            leaked_rows,
            challenge_id="guard_test_v1",
            model_sha256="m1",
            runtime_build="b12977",
            vector_sha256="v1",
            haar_sha256="h1",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "p_leaked.json",
        )
        try:
            reveal_and_score(manifest, hidden, leaked_commit)
            raise AssertionError("Expected secondary ID leakage failure")
        except ValueError as exc:
            assert "exclude secondary prompt IDs" in str(exc)

        # 5. Primary ID leaked into secondary rollouts
        leaked_sec_rows = list(secondary_rollouts[:-1]) + [{**secondary_rollouts[-1], "id": "mm_001"}]
        leaked_sec_commit = seal_secondary_rollouts(
            leaked_sec_rows,
            challenge_id="guard_test_v1",
            model_sha256="m1",
            runtime_build="b12977",
            vector_sha256="v1",
            haar_sha256="h1",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=Path(tmp) / "s_leaked.json",
        )
        try:
            verify_secondary_rollouts(manifest, leaked_sec_commit)
            raise AssertionError("Expected primary ID leakage failure")
        except ValueError as exc:
            assert "must not include primary prompt IDs" in str(exc)

        # 6. Duplicate row IDs rejected at seal time AND inside manually crafted commit_doc
        dup_rows = [dict(primary_rows[0])] * len(primary_rows)
        try:
            seal_forecast_rows(
                dup_rows,
                challenge_id="guard_test_v1",
                model_sha256="m1",
                runtime_build="b12977",
                vector_sha256="v1",
                haar_sha256="h1",
                alpha=2.6,
                layer_range=(21, 28),
                prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
                out_path=Path(tmp) / "dup.json",
            )
            raise AssertionError("Expected duplicate ID failure at seal")
        except ValueError as exc:
            assert "Duplicate item id" in str(exc)

        forged_dup = {k: v for k, v in primary_commit.items() if k != "commitment_sha256"}
        forged_dup["rows"] = dup_rows
        forged_dup["commitment_sha256"] = canonical_sha256(forged_dup)
        try:
            reveal_and_score(manifest, hidden, forged_dup)
            raise AssertionError("Expected duplicate ID failure at score")
        except ValueError as exc:
            assert "Duplicate item id" in str(exc)

        # 7. Ambiguous manifest combining `prompts` and `primary_prompts` rejected
        ambiguous = {**manifest, "prompts": manifest["primary_prompts"]}
        try:
            verify_prompt_manifest(ambiguous)
            raise AssertionError("Expected ambiguous manifest failure")
        except ValueError as exc:
            assert "Ambiguous manifest" in str(exc)

        # 8. Boolean predicted_flip_sign rejected
        bool_rows = [dict(r) for r in primary_rows]
        bool_rows[0]["predicted_flip_sign"] = True
        try:
            seal_forecast_rows(
                bool_rows,
                challenge_id="guard_test_v1",
                model_sha256="m1",
                runtime_build="b12977",
                vector_sha256="v1",
                haar_sha256="h1",
                alpha=2.6,
                layer_range=(21, 28),
                prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
                out_path=Path(tmp) / "bool.json",
            )
            raise AssertionError("Expected boolean flip sign failure")
        except ValueError as exc:
            assert "predicted_flip_sign" in str(exc)

        # 9. Passing secondary_commit_doc on a legacy single-arm manifest rejected
        leg_items, leg_rows = _build_fixture(20)
        leg_dir = Path(tmp) / "legacy"
        leg_manifest, leg_hidden = seal_answer_key(leg_items, challenge_id="leg_v1", salt="leg_salt", out_dir=leg_dir)
        leg_commit = seal_forecast_rows(
            leg_rows,
            challenge_id="leg_v1",
            model_sha256="m1",
            runtime_build="b12977",
            vector_sha256="v1",
            haar_sha256="h1",
            alpha=1.0,
            layer_range=(21, 28),
            prompt_manifest_sha256=leg_manifest["prompt_manifest_sha256"],
            out_path=leg_dir / "leg_commit.json",
        )
        try:
            reveal_and_score(leg_manifest, leg_hidden, leg_commit, secondary_commit_doc=secondary_commit)
            raise AssertionError("Expected legacy secondary rejection")
        except ValueError as exc:
            assert "no secondary_prompts" in str(exc)


def test_cli_preflight_and_score() -> None:
    """Exercise CLI verify-manifest (live manifest), verify-secondary, and score (synthetic 100+32)."""
    script = str(HERE / "crucible_protocol.py")
    proc_live = subprocess.run(
        [sys.executable, script, "verify-manifest", "--manifest", str(LIVE_MANIFEST_PATH)],
        capture_output=True,
        text=True,
        check=True,
    )
    live_summary = json.loads(proc_live.stdout)
    assert live_summary["verified"] is True
    assert live_summary["layout"] == "two_arm"
    assert live_summary["primary_count"] == 100
    assert live_summary["secondary_count"] == 32
    assert live_summary["prompt_manifest_sha256"] == LIVE_MANIFEST_SHA256

    primary_items, secondary_items, primary_rows, secondary_rollouts = _build_synthetic_two_arm_100_32()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        manifest, _ = seal_answer_key(
            primary_items,
            secondary_items=secondary_items,
            challenge_id="cli_synthetic_v1",
            salt="cli_dummy_salt",
            out_dir=tmp_path,
        )
        seal_forecast_rows(
            primary_rows,
            challenge_id="cli_synthetic_v1",
            model_sha256="m_cli",
            runtime_build="b12977",
            vector_sha256="v_cli",
            haar_sha256="h_cli",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=tmp_path / "primary_commit.json",
        )
        seal_secondary_rollouts(
            secondary_rollouts,
            challenge_id="cli_synthetic_v1",
            model_sha256="m_cli",
            runtime_build="b12977",
            vector_sha256="v_cli",
            haar_sha256="h_cli",
            alpha=2.6,
            layer_range=(21, 28),
            prompt_manifest_sha256=manifest["prompt_manifest_sha256"],
            out_path=tmp_path / "secondary_commit.json",
        )

        proc_sec = subprocess.run(
            [
                sys.executable,
                script,
                "verify-secondary",
                "--manifest",
                str(tmp_path / "blind_prompts_manifest.json"),
                "--secondary-commit",
                str(tmp_path / "secondary_commit.json"),
                "--primary-commit",
                str(tmp_path / "primary_commit.json"),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        sec_out = json.loads(proc_sec.stdout)
        assert sec_out["verified"] is True
        assert sec_out["n_secondary_items"] == 32
        assert sec_out["scored_in_primary"] is False

        scorecard_path = tmp_path / "scorecard.json"
        proc_score = subprocess.run(
            [
                sys.executable,
                script,
                "score",
                "--manifest",
                str(tmp_path / "blind_prompts_manifest.json"),
                "--key",
                str(tmp_path / "hidden_answer_key.json"),
                "--commit",
                str(tmp_path / "primary_commit.json"),
                "--secondary-commit",
                str(tmp_path / "secondary_commit.json"),
                "--independent-replayed",
                "--permutations",
                "500",
                "--out",
                str(scorecard_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        card = json.loads(proc_score.stdout)
        assert card["n_items"] == 100
        assert card["accuracy"]["base"] == 0.57
        assert card["accuracy"]["steered"] == 0.71
        assert card["secondary_arm"]["rollouts_status"] == "verified_commit_separate_scorer"
        assert json.loads(scorecard_path.read_text(encoding="utf-8")) == card


def test_parity_dry_run() -> None:
    proc = subprocess.run(
        [sys.executable, str(HERE / "parity_smoke.py"), "--dry-run"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "smoke_manifest_sha256" in proc.stdout
    assert "<think>\\n</think>\\n" in proc.stdout


if __name__ == "__main__":
    test_end_to_end_and_tamper_guards()
    test_live_published_manifest_digest_readonly()
    test_synthetic_two_arm_100_plus_32_end_to_end_and_separation()
    test_two_arm_v1_primary_only_and_combined_hidden_keys()
    test_two_arm_tamper_leakage_and_schema_guards()
    test_cli_preflight_and_score()
    test_parity_dry_run()
    print("ALL_CRUCIBLE_SELF_TESTS_PASSED")
