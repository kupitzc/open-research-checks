"""Generate the R36 echo benchmark. Uses only the Python standard library."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import secrets


CLASSES = ("coast", "accel", "exp")
SPACINGS = (0.1, 0.35, 1.0)
NOISES = (0.0, 0.001, 0.005, 0.02)
COLUMNS = ("id", "h", "sigma", "a", "b", "c", "d")


def trace(rng, label, h, sigma):
    scale = math.exp(rng.uniform(math.log(0.7), math.log(1.4)))
    start = rng.uniform(0, 1)
    offset = rng.uniform(-2, 2)
    gain = math.exp(rng.uniform(math.log(0.8), math.log(1.25)))
    stamps = []
    for j in range(4):
        t = start + j * h
        if label == "coast":
            emission = t  # Unit initial slope for all three calibrated shapes.
        elif label == "accel":
            emission = t / (1 + t / scale)
        else:
            emission = -scale * math.expm1(-t / scale)
        stamps.append(offset + gain * emission + rng.gauss(0, sigma))
    return [h, sigma, *stamps]


def write_rows(path, columns, rows):
    with path.open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def generate(private, shared, seeds):
    private.mkdir(parents=True, exist_ok=True)
    shared.mkdir(parents=True, exist_ok=True)
    files = []
    for split, count in (("train", 600), ("blind", 400)):
        rng = random.Random(seeds[split])
        rows = []
        for h in SPACINGS:
            for sigma in NOISES:
                for label in CLASSES:
                    for _ in range(count):
                        rows.append((trace(rng, label, h, sigma), label))
        rng.shuffle(rows)
        observations = []
        answers = []
        for i, (values, label) in enumerate(rows):
            key = f"{split}-{i:05d}"
            observations.append([key, *values] + ([label] if split == "train" else []))
            answers.append([key, label])
        path = shared / f"{split}.csv"
        write_rows(path, (*COLUMNS, "label") if split == "train" else COLUMNS, observations)
        files.append(path)
        if split == "blind":
            path = private / "labels.csv"
            write_rows(path, ("id", "label"), answers)
            files.append(path)
    receipt = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (private / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("private", type=Path)
    parser.add_argument("shared", type=Path)
    parser.add_argument("--seeds", type=Path, help="Reuse saved seeds for an exact replay")
    args = parser.parse_args()
    args.private.mkdir(parents=True, exist_ok=True)
    if args.seeds:
        seeds = json.loads(args.seeds.read_text())
    else:
        seeds = {k: secrets.randbits(128) for k in ("train", "blind")}
    (args.private / "seeds.json").write_text(json.dumps(seeds, indent=2) + "\n")
    print(json.dumps(generate(args.private, args.shared, seeds), indent=2))
