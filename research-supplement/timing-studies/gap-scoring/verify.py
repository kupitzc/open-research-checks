"""Independently recount saved R36 predictions and all registered contrasts (stdlib)."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
from itertools import combinations, product
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, NormalDist, stdev, variance


def check(value, reference, name):
    if not isclose(value, reference, abs_tol=1e-10, rel_tol=1e-12):
        raise ValueError(f"{name}: recounted {value}, recorded {reference}")


def read(path):
    with gzip.open(path, "rt", encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {r["id"]: r for r in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Duplicate ID in {path}")
    return indexed


def sealed(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Hash mismatch for {path}")


def audit(root):
    shared, private = root / "predictions", root / "truth"
    scores = json.loads((root / "scores.json").read_text())
    key_path = private / "key.csv.gz"
    sealed(key_path, json.loads((private / "hash.json").read_text())["key"])
    truth = read(key_path)
    fits = [f"fit{i}" for i in range(1, 6)]
    arms = ("early", "middle", "late", "equal")
    labels = ("coast", "accel", "exp")
    seals = json.loads((shared / "prediction-seal.json").read_text())
    forecasts = {}
    for fit in fits:
        path = shared / f"pred-{fit}.csv.gz"
        sealed(path, seals[fit])
        table = read(path)
        if table.keys() != truth.keys():
            raise ValueError("Unpaired truth and forecasts")
        forecasts[fit] = table
    strata = defaultdict(list)
    classes = {}
    for ident, record in truth.items():
        strata[tuple(record[k] for k in ("h", "sigma", "f", "label"))].append(ident)
        classes[ident] = record["label"]
    expected = set(product((.1,.35,1.),(.001,.005,.02),(.1,.25,.5,.75,.9),labels))
    actual = {(float(h),float(s),float(f),label) for h,s,f,label in strata}
    if actual != expected or {len(ids) for ids in strata.values()} != {100}:
        raise ValueError("Unexpected cells or denominators")

    hit = {a: {} for a in arms}
    for a in arms:
        confusion = Counter()
        for ident, label in classes.items():
            called = [forecasts[f][ident][a] for f in fits]
            if set(called) - set(labels):
                raise ValueError("Unknown prediction")
            hit[a][ident] = [int(p == label) for p in called]
            confusion.update((label, p) for p in called)
        for group in ("all", *labels):
            ids = [ident for ident, label in classes.items() if group in ("all", label)]
            out = scores["arms"][a][group]
            n = len(ids)
            counted = [sum(hit[a][ident][i] for ident in ids) for i in range(5)]
            if n != out["n"] or counted != out["hits_per_fit"]:
                raise ValueError(f"Wrong counts {a}/{group}")
            check(mean(counted)*100/n, out["mean_pct"], a)
        if [[confusion[c,p] for p in labels] for c in labels] != scores["arms"][a]["confusion_total_five_fits"]:
            raise ValueError(f"Wrong confusion matrix {a}")
    def compare(a, b, group, reference, family=1):
        subset = [ids for (_,s,_,label),ids in strata.items() if group in ("all",label,s)]
        totals, contributions, n = [0]*5, [], 0
        for ids in subset:
            per_id = []
            for ident in ids:
                vals = [x-y for x,y in zip(hit[a][ident],hit[b][ident])]
                totals = [x+y for x,y in zip(totals,vals)]
                per_id.append(sum(vals)/5)
            contributions.append(len(ids)*variance(per_id))
            n += len(ids)
        deltas = [100*t/n for t in totals]
        diff, se = mean(deltas), 100*sqrt(sum(contributions))/n
        z = NormalDist().inv_cdf(1-0.025/family)
        for x,y in zip([diff,se,diff-z*se,diff+z*se,stdev(deltas),*deltas],
                       [reference["delta_pp"],reference["conditional_se_pp"],*reference["ci_pp"],
                        reference["fit_sd_pp"],*reference["fit_deltas_pp"]]):
            check(x, y, f"{a}-{b}/{group}")
    for a,b in combinations(arms,2):
        pair = f"{a}-{b}/"
        if (a,b) == ("early","late"):
            compare(a,b,"all",scores["primary"])
        else:
            compare(a,b,"all",scores["secondary"][pair+"all"],23)
        for label in labels:
            compare(a,b,label,scores["secondary"][pair+label],23)
        for sigma in ("0.001","0.005","0.02"):
            compare(a,b,sigma,scores["noise"][pair+sigma],18)
    print("Confirmed all 4 confusion matrices, 42 paired contrasts and 135 balanced strata.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    audit(parser.parse_args().run)
