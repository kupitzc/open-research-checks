"""Verify file commitments and score the three frozen, paired echo predictions."""

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

METHODS = ("cross", "first", "both")
CLASSES = ("coast", "accel", "exp")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keyed(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if set(rows.fieldnames or ()) != set(fields):
            raise ValueError(f"Wrong columns in {path.name}")
        by_id = {}
        for row in rows:
            if row["id"] in by_id:
                raise ValueError(f"Duplicate id in {path.name}")
            by_id[row["id"]] = row
        return by_id


def summarize(rows):
    metrics = {}
    for method in METHODS:
        confusion = {label: Counter({v: 0 for v in CLASSES}) for label in CLASSES}
        for row in rows:
            confusion[row["label"]][row[method]] += 1
        hits = sum(confusion[k][k] for k in CLASSES)
        recalls = {k: confusion[k][k] / sum(confusion[k].values()) for k in CLASSES}
        metrics[method] = dict(hits=hits, accuracy=hits / len(rows), recall=recalls,
                               macro=statistics.mean(recalls.values()), confusion=confusion)
    differences = {}
    for method in ("cross", "first"):
        cells = defaultdict(list)
        wins = losses = 0
        for row in rows:
            label = row["label"]
            d = int(row["both"] == label) - int(row[method] == label)
            cells[row["h"], row["sigma"], label].append(d)
            wins += d == 1
            losses += d == -1
        diff = (wins - losses) / len(rows)
        se = math.sqrt(sum(len(v)*statistics.variance(v) for v in cells.values())) / len(rows)
        differences[method] = dict(wins=wins, losses=losses, difference=diff,
                                   ci95=[diff - 1.96 * se, diff + 1.96 * se])
    return dict(n=len(rows), methods=metrics, paired_full_minus=differences)


def evaluate(shared, private, prediction_sha):
    receipt = json.loads((private / "receipt.json").read_text())
    files = [shared / "train.csv", shared / "blind.csv", private / "labels.csv"]
    for path in files:
        if sha(path) != receipt[path.name]:
            raise ValueError(f"Commitment mismatch for {path.name}")
    if sha(shared / "predictions.csv") != prediction_sha:
        raise ValueError("Prediction commitment mismatch")
    observed = keyed(shared / "blind.csv", "id h sigma a b c d".split())
    predictions = keyed(shared / "predictions.csv", ("id", *METHODS))
    labels = keyed(private / "labels.csv", ("id", "label"))
    if not observed.keys() == predictions.keys() == labels.keys():
        raise ValueError("Mismatched ID sets")
    rows = []
    tally = Counter()
    for key, measured in observed.items():
        row = {**predictions[key], "label": labels[key]["label"],
               "h": float(measured["h"]), "sigma": float(measured["sigma"])}
        if any(row[x] not in CLASSES for x in (*METHODS, "label")):
            raise ValueError("Unknown class or missing prediction")
        tally[row["h"], row["sigma"],row["label"]] += 1
        rows.append(row)
    expected = {(h, s, c) for h in [0.1, 0.35, 1.] for s in [0., .001, .005, .02] for c in CLASSES}
    if set(tally) != expected or set(tally.values()) != {400}:
        raise ValueError("Unbalanced or missing held-out class-condition cells")
    conditions = {}
    for sigma in (0., .001, .005, .02):
        noise_rows = [r for r in rows if r["sigma"] == sigma]
        conditions[str(sigma)] = summarize(noise_rows)
        for h in (.1,.35,1.):
            conditions[f"{sigma}/{h}"] = summarize([r for r in noise_rows if r["h"] == h])
    return dict(data_sha256=receipt, predictions_sha256=prediction_sha,
                all=summarize(rows), conditions=conditions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("shared", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("prediction_sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    scores = evaluate(args.shared, args.private, args.prediction_sha256)
    args.output.write_text(json.dumps(scores, indent=2) + "\n")
    for key, group in [("all", scores["all"]), *scores["conditions"].items()]:
        results = [100*group["methods"][m]["accuracy"] for m in METHODS]
        print(key, group["n"], *(f"{x:.2f}%" for x in results))
    print("Differences", scores["all"]["paired_full_minus"])
    print("Recall", {m: scores["all"]["methods"][m]["recall"] for m in METHODS})
