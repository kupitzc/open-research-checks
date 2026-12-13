"""Unpack the archive first. Run this file with a Python that has NumPy."""

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from algebra import check
from generate import generate
from score import evaluate, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, help="Create and retain a new replay directory")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    expected = json.loads((root / "scores.json").read_text())
    frozen = json.loads((root / "freeze.json").read_text())
    for filename, checksum in frozen.items():
        if sha(root / filename) != checksum:
            raise SystemExit(f"Frozen file mismatch: {filename}")
    if args.workdir:
        args.workdir.mkdir(parents=True, exist_ok=False)
    dest = nullcontext(args.workdir) if args.workdir else tempfile.TemporaryDirectory()
    with dest as tmp:
        work = Path(tmp)
        shared = work / "observations"
        private = work / "key"
        receipt = generate(private, shared, json.loads((root / "seeds.json").read_text()))
        if receipt != expected["data_sha256"]:
            raise SystemExit("Regenerated data differ from the pre-score commitments")
        check(shared / "train.csv")
        shutil.copy2(root / "predict.py", shared / "predict.py")
        subprocess.run([sys.executable, str(shared / "predict.py"), "predict"], check=True)
        scores = evaluate(shared, private, expected["predictions_sha256"])
        if scores != expected:
            raise SystemExit("Score mismatch")
        print("All data, predictions, and scores match the frozen run.")


if __name__ == "__main__":
    main()
