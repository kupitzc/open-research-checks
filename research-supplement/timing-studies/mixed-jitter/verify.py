"""Verify the archived blind scores; optionally repeat generation and prediction."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from generate import generate, sha
from score import evaluate


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repeat-in", type=Path, help="Repeat in a new directory with Python and NumPy")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent
    for manifest in ("commitments.json","hashes.json"):
        for name,checksum in json.loads((root/manifest).read_text()).items():
            if sha(root/name)!=checksum:
                raise ValueError(f"File mismatch: {name}")
    expected = json.loads((root/"scores.json").read_text())
    seal = expected["predictions_sha256"]
    if evaluate(root,root,seal)!=expected:
        raise ValueError("Packaged score mismatch")
    print("All sealed predictions, input hashes and scored summaries verified.",flush=True)
    if args.repeat_in is None:
        return
    folder = args.repeat_in.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    data = expected["data_sha256"]
    generated = generate(folder,folder,json.loads((root/"seeds.json").read_text()))
    if generated!=data:
        raise ValueError("Regenerated CSV bytes differ. Archived original input CSVs are included.")
    for name in ("predict.py","BASE_METHOD.md","replay.py"):
        shutil.copyfile(root/name,folder/name)
    subprocess.run([sys.executable,"-B",str(folder/"replay.py"),
                    "--train-sha256",data["train.csv"],"--blind-sha256",data["blind.csv"]],check=True)
    if evaluate(folder,folder,seal)!=expected:
        raise ValueError("Fresh scores differ from frozen scores")
    print("Regenerated every input, forecast and score.")


if __name__=="__main__":
    main()
