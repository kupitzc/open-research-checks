"""Blind predictor for the matched 3-arm fixed-window (W = 4h) study.

Reads ONLY shared/train.csv, shared/blind.csv, and unmodified predict.py.
Never accesses private/key.csv, sigma, or f. Refuses to overwrite predictions.csv.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import predict  # Sets single-thread BLAS before importing NumPy.
import numpy as np

BASE_PREDICT_SHA = "0d040d541660cb2802c7907d8d87ece64ac4ece267ea7a78e14993c791366e00"
METHODS = ("equal_four", "tuned_122_four", "equal_five")
SHARED_FIELDS = ["id", "h", "a", "u1", "u2", "v1", "v2", "w1", "w2", "w3", "e"]


def load_table(path: Path, labeled: bool):
    with path.open(encoding="ascii", newline="") as stream:
        reader = csv.DictReader(stream)
        expected = SHARED_FIELDS + (["label"] if labeled else [])
        if reader.fieldnames != expected:
            raise ValueError(f"Unexpected schema in {path.name}: {reader.fieldnames}")
        rows = list(reader)
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate IDs in {path.name}")
    h = np.array([[float(r["h"])] for r in rows])
    arr = np.array([[float(r[k]) for k in SHARED_FIELDS[2:]] for r in rows])
    if not np.isfinite(arr).all() or not np.isfinite(h).all() or not (h > 0).all():
        raise ValueError(f"Non-finite values in {path.name}")
    a, u1, u2, v1, v2, w1, w2, w3, e = arr.T

    # Each method receives ONLY its own allowed timestamp columns
    f_eq4 = np.column_stack((
        predict.ratio_angle(u2 - u1, u1 - a),
        predict.ratio_angle(e - u2, u2 - u1),
    ))
    f_122 = np.column_stack((
        predict.ratio_angle(v2 - v1, v1 - a),
        predict.ratio_angle(e - v2, v2 - v1),
    ))
    f_eq5 = np.column_stack((
        predict.ratio_angle(w2 - w1, w1 - a),
        predict.ratio_angle(w3 - w2, w2 - w1),
        predict.ratio_angle(e - w3, w3 - w2),
    ))
    views = {"equal_four": f_eq4, "tuned_122_four": f_122, "equal_five": f_eq5}
    labels = np.array([predict.LABELS.index(r["label"]) for r in rows]) if labeled else None
    return ids, h, views, labels


def run_predict(shared_dir: Path, train_sha: str, blind_sha: str) -> str:
    if predict.sha(ROOT / "predict.py") != BASE_PREDICT_SHA:
        raise ValueError("predict.py SHA-256 mismatch")
    train_csv = shared_dir / "train.csv"
    blind_csv = shared_dir / "blind.csv"
    pred_csv = shared_dir / "predictions.csv"
    if pred_csv.exists():
        raise FileExistsError(f"Refusing to overwrite {pred_csv}")
    if predict.sha(train_csv) != train_sha.lower():
        raise ValueError("train.csv SHA-256 mismatch")
    if predict.sha(blind_csv) != blind_sha.lower():
        raise ValueError("blind.csv SHA-256 mismatch")

    train = load_table(train_csv, labeled=True)
    blind = load_table(blind_csv, labeled=False)

    predict.VIEWS = METHODS
    pred = predict.classify(train, blind)

    with pred_csv.open("x", encoding="ascii", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(("id", *METHODS))
        w.writerows(
            (blind[0][i], *(predict.LABELS[pred[m][i]] for m in METHODS))
            for i in range(len(blind[0]))
        )
    return predict.sha(pred_csv)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shared", type=Path, default=ROOT / "shared")
    ap.add_argument("--train-sha256", required=True)
    ap.add_argument("--blind-sha256", required=True)
    args = ap.parse_args()
    seal = run_predict(args.shared.resolve(), args.train_sha256, args.blind_sha256)
    print(f"predictions.csv sealed SHA-256: {seal}")


if __name__ == "__main__":
    main()
