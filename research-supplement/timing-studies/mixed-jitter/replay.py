"""Apply the pinned echo classifier with and without nominal noise budgets."""
import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import predict

ROOT = Path(__file__).resolve().parent
BASE_SOURCE = "0d040d541660cb2802c7907d8d87ece64ac4ece267ea7a78e14993c791366e00"
BASE_METHOD = "3ac81430fc8412a4a525bb3111e859ef29d1fe642cd27e59aba48dc063d1a43d"


def require_hash(path, expected):
    if predict.sha(path) != expected.lower():
        raise ValueError(f"Unexpected SHA-256 for {path.name}")


def mask_budget(source, dest):
    with source.open(newline="", encoding="utf-8") as inp, dest.open(
        "x", newline="", encoding="utf-8"
    ) as out:
        rows = csv.DictReader(inp)
        writer = csv.DictWriter(out, fieldnames=rows.fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            row["sigma"] = "1"
            writer.writerow(row)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--train-sha256", required=True)
    ap.add_argument("--blind-sha256", required=True)
    args = ap.parse_args()
    output = ROOT / "predictions.csv"
    if output.exists():
        raise FileExistsError("Use a replay directory without existing predictions.")
    require_hash(ROOT / "predict.py", BASE_SOURCE)
    require_hash(ROOT / "BASE_METHOD.md", BASE_METHOD)
    train, blind = ROOT / "train.csv", ROOT / "blind.csv"
    require_hash(train, args.train_sha256)
    require_hash(blind, args.blind_sha256)
    fitted = predict.read(train, True)
    target = predict.read(blind, False)
    if not (fitted[1][:, 1] > 0).all() or not (target[1][:, 1] > 0).all():
        raise ValueError("The mixed study prespecifies positive nominal budgets.")
    known = predict.classify(fitted, target)

    # The secondary call receives no true sigma values even in feature extraction.
    with TemporaryDirectory(dir=ROOT) as scratch:
        masked_train = Path(scratch) / "train.csv"
        masked_blind = Path(scratch) / "blind.csv"
        mask_budget(train, masked_train)
        mask_budget(blind, masked_blind)
        pooled = predict.read(masked_train, True)
        pooled_target = predict.read(masked_blind, False)
        if pooled_target[0] != target[0] or pooled[0] != fitted[0]:
            raise ValueError("Input row order changed")
        if not (pooled[1][:, 1] == 1).all() or not (pooled_target[1][:, 1] == 1).all():
            raise ValueError("Unmasked secondary input")
        hidden = predict.classify(pooled, pooled_target)

    names = tuple(predict.VIEWS)
    with output.open("x", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("id", *names, *(name + "_hidden" for name in names)))
        for i, identifier in enumerate(target[0]):
            writer.writerow((identifier, *(predict.LABELS[run[m][i]]
                                           for run in (known, hidden) for m in names)))
    print(len(target[0]), "predictions, SHA-256", predict.sha(output))


if __name__ == "__main__":
    main()
