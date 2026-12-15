"""Self-tests for crucible_protocol.py and parity_smoke.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from crucible_protocol import reveal_and_score, seal_answer_key, seal_forecast_rows


def _build_fixture(n: int = 80) -> tuple[list[dict], list[dict]]:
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


def test_parity_dry_run() -> None:
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).parent / "parity_smoke.py"), "--dry-run"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "smoke_manifest_sha256" in proc.stdout
    assert "<think>\\n</think>\\n" in proc.stdout


if __name__ == "__main__":
    test_end_to_end_and_tamper_guards()
    test_parity_dry_run()
    print("ALL_CRUCIBLE_SELF_TESTS_PASSED")
