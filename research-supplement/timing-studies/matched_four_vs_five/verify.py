"""Clean-room verifier for the matched 3-arm fixed-window (W = 4h) blind study.

Checks immutable commitment hashes, custodian receipts, and exact re-scoring.
With --repeat-in <fresh-dir>, regenerates all CSVs from seeds.json and reruns
predict_blind.py in isolation, confirming byte-identical SHA-256 digests.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from custodian_generate import generate
from predict_blind import BASE_PREDICT_SHA, run_predict
from score_blind import evaluate

ROOT = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repeat-in", type=Path, default=None)
    args = ap.parse_args()

    commit = json.loads((ROOT / "commitment.json").read_text(encoding="utf-8"))
    assert commit["code_sha256"]["predict.py"] == BASE_PREDICT_SHA
    for fname, digest in commit["code_sha256"].items():
        assert sha(ROOT / fname) == digest, f"Committed file modified: {fname}"

    saved = json.loads((ROOT / "scores.json").read_text(encoding="utf-8"))
    receipt = json.loads((ROOT / "private" / "receipt.json").read_bytes())
    assert receipt == saved["receipt"], "Saved custodian receipt mismatch!"
    source_csvs = (ROOT / "shared" / "train.csv", ROOT / "shared" / "blind.csv",
                   ROOT / "shared" / "predictions.csv", ROOT / "private" / "key.csv")
    if args.repeat_in is None or any(path.exists() for path in source_csvs):
        recomputed = evaluate(ROOT, saved["predictions_sha256"])
        assert recomputed == saved, "Re-scored scores.json mismatch!"

    if args.repeat_in is not None:
        dest = args.repeat_in.resolve()
        if dest.exists():
            raise FileExistsError(f"Repeat directory already exists: {dest}")
        dest.mkdir(parents=True)
        for fname in ("predict.py", "custodian_generate.py", "predict_blind.py", "score_blind.py", "commitment.json", "protocol.md"):
            shutil.copy2(ROOT / fname, dest / fname)
        rec = generate(dest, seeds_file=ROOT / "private" / "seeds.json")
        assert rec == saved["receipt"], "Regenerated receipt mismatch!"
        seal = run_predict(dest / "shared", rec["train.csv"], rec["blind.csv"])
        assert seal == saved["predictions_sha256"], "Replayed predictions.csv SHA-256 mismatch!"
        assert evaluate(dest, seal) == saved, "Replayed scores mismatch!"
        print(f"Clean-room full replay in {dest} byte-matched ALL hashes and scores!")

    print("All commitment, receipt, and blind scoring checks passed.")


if __name__ == "__main__":
    main()
