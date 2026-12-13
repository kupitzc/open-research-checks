"""Recompute the fixed-window accuracy scores. Run with Python 3.9 or later."""

import csv
import hashlib
import math
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import variance


ROOT = Path(__file__).resolve().parent
ARMS = ("equal_four", "tuned_122_four", "equal_five")
CLASSES = ("accel", "exp", "coast")


def read_rows(name, fields):
    with (ROOT / name).open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(fields):
            raise ValueError(f"Unexpected columns in {name}")
        rows = {}
        for row in reader:
            trace = row["id"]
            if not trace or trace in rows:
                raise ValueError(f"Missing or duplicate ID in {name}: {trace!r}")
            rows[trace] = row
    return rows


def report(label, cells, hits):
    differences = [d for cell in cells for d in cell]
    n = len(differences)
    delta = 100 * sum(differences) / n
    se = 100 * math.sqrt(sum(len(cell) * variance(cell) for cell in cells)) / n
    print(f"\n{label} ({n:,} traces)")
    for arm in ARMS:
        print(f"  {arm}: {hits[arm]:,}/{n:,} ({100 * hits[arm] / n:.2f}%)")
    print(f"  Only tuned four correct: {differences.count(1):,}")
    print(f"  Only equal five correct: {differences.count(-1):,}")
    print(f"  Tuned four minus equal five: {delta:+.3f} pp "
          f"(95% MC interval {delta - 1.96 * se:+.3f} to {delta + 1.96 * se:+.3f})")


def main():
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch: {name}")
    predictions = read_rows("predictions.csv", ("id", *ARMS))
    key = read_rows("key.csv", ("id", "h", "sigma", "f", "label"))
    if predictions.keys() != key.keys():
        raise ValueError("Predictions and scoring key have different trace IDs")

    cells = defaultdict(list)
    hits = {label: Counter() for label in CLASSES}
    for trace, row in key.items():
        label = row["label"]
        guesses = predictions[trace]
        if label not in CLASSES or any(guesses[arm] not in CLASSES for arm in ARMS):
            raise ValueError(f"Unknown class in trace {trace}")
        correct = {arm: int(guesses[arm] == label) for arm in ARMS}
        hits[label].update(correct)
        cell = (float(row["h"]), float(row["sigma"]), float(row["f"]), label)
        cells[cell].append(correct["tuned_122_four"] - correct["equal_five"])
    grid = set(product((0.1, 0.35, 1.0), (0.001, 0.005, 0.02),
                       (0.1, 0.25, 0.5, 0.75, 0.9), CLASSES))
    if cells.keys() != grid or any(len(values) != 100 for values in cells.values()):
        raise ValueError("Expected 100 traces in each of 135 strata")
    report("All classes", list(cells.values()), sum(hits.values(), Counter()))
    for label in CLASSES:
        report(label, [values for cell, values in cells.items() if cell[3] == label],
               hits[label])


if __name__ == "__main__":
    main()
