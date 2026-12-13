"""Verify the sealed submissions and summarize paired blind accuracies."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import variance

from generate import CLASSES, COLUMNS, H, MIXED, SHARES, SIGMA, sha

METHODS = ("cross","first","both")
PRED_FIELDS = (*METHODS, *(m+"_hidden" for m in METHODS))


def keyed(path, fields):
    with path.open(encoding="utf-8-sig",newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != tuple(fields):
            raise ValueError(f"Wrong fields in {path.name}")
        rows = {}
        for row in reader:
            if row["id"] in rows:
                raise ValueError(f"Duplicate id in {path.name}")
            rows[row["id"]] = row
        return rows


def summary(rows):
    out = {"n":len(rows)}
    for mode,suffix in (("known",""),("hidden","_hidden")):
        metrics, paired = {}, {}
        for method in METHODS:
            counts = {label:Counter({c:0 for c in CLASSES}) for label in CLASSES}
            for r in rows:
                counts[r["label"]][r[method+suffix]] += 1
            hits = sum(counts[c][c] for c in CLASSES)
            metrics[method] = {"hits":hits,"accuracy":hits/len(rows),"confusion":counts,
                               "recall":{c:counts[c][c]/sum(counts[c].values()) for c in CLASSES}}
        for baseline in ("cross","first"):
            strata = defaultdict(list)
            wins = losses = 0
            for r in rows:
                d = int(r["both"+suffix]==r["label"]) - int(r[baseline+suffix]==r["label"])
                wins += d==1
                losses += d==-1
                strata[(r["h"],r["sigma"],r["f"],r["label"])].append(d)
            delta = (wins-losses)/len(rows)
            se = math.sqrt(sum(len(v)*variance(v) for v in strata.values()))/len(rows)
            paired[baseline] = {"wins":wins,"losses":losses,"diff":delta,
                                "ci95":[delta-1.96*se,delta+1.96*se]}
        out[mode] = {"metrics":metrics,"paired":paired}
    return out


def evaluate(shared, private, pred_sha):
    receipt = json.loads((private/"receipt.json").read_text())
    for path in (shared/"train.csv",shared/"blind.csv",private/"key.csv"):
        if sha(path)!=receipt[path.name]:
            raise ValueError("Data commitment mismatch: "+path.name)
    if sha(shared/"predictions.csv")!=pred_sha:
        raise ValueError("Prediction commitment mismatch")
    measured = keyed(shared/"blind.csv",COLUMNS)
    pred = keyed(shared/"predictions.csv",("id",*PRED_FIELDS))
    key = keyed(private/"key.csv",("id","label","f"))
    if not measured.keys()==pred.keys()==key.keys():
        raise ValueError("Mismatched IDs")
    rows, cell, share = [], defaultdict(list), defaultdict(list)
    tally = Counter()
    for idx,obs in measured.items():
        r = {**pred[idx], "label":key[idx]["label"], "f":float(key[idx]["f"]),
             "h":float(obs["h"]), "sigma":float(obs["sigma"])}
        if any(r[k] not in CLASSES for k in ("label",*PRED_FIELDS)):
            raise ValueError("Invalid class")
        rows.append(r)
        cell[(r["h"],r["sigma"],r["f"])].append(r)
        share[r["f"]].append(r)
        tally[(r["h"],r["sigma"],r["f"],r["label"])] += 1
    expected = {(h,s,f,c) for h in H for s in SIGMA for f in SHARES for c in CLASSES}
    if set(tally)!=expected or set(tally.values())!={250}:
        raise ValueError("Stratum counts differ from the frozen protocol")
    def cell_name(t):
        return "/".join(map(str,t))
    mixed = [r for r in rows if r["f"] in MIXED]
    by_cell = {cell_name(k):summary(v) for k,v in sorted(cell.items())}
    signs = {}
    exceptions = {}
    for mode in ("known","hidden"):
        signs[mode], exceptions[mode] = {},{}
        for b in ("cross","first"):
            comparisons = [(k,by_cell[cell_name(k)][mode]["paired"][b]["diff"])
                           for k in sorted(cell) if k[2] in MIXED]
            signs[mode][b] = {n:sum(v==0 if n=="tie" else (v>0 if n=="win" else v<0)
                                    for k,v in comparisons) for n in ("win","tie","loss")}
            exceptions[mode][b] = {cell_name(k):v for k,v in comparisons if v<=0}
    return {"data_sha256":receipt,"predictions_sha256":pred_sha,"mixed":summary(mixed),
            "by_sampling_variance_share":{str(f):summary(share[f]) for f in SHARES},
            "by_cell_h_sigma_share":by_cell,"mixed_cell_counts":signs,"mixed_cell_exceptions":exceptions}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("shared",type=Path)
    parser.add_argument("private",type=Path)
    parser.add_argument("pred_sha")
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    results = evaluate(args.shared,args.private,args.pred_sha)
    args.output.write_text(json.dumps(results,indent=2)+"\n")
    for name,g in [("mixed",results["mixed"]), *results["by_sampling_variance_share"].items()]:
        print(name,g["n"],{mode:[round(100*g[mode]["metrics"][m]["accuracy"],2) for m in METHODS]
                            for mode in ("known","hidden")})
    print("Paired", {mode:results["mixed"][mode]["paired"] for mode in ("known","hidden")})
    print("Cell summary",results["mixed_cell_counts"])
    print("Nonwins",results["mixed_cell_exceptions"])
