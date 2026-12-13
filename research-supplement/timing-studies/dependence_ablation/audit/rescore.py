"""Independent primary scorer for the four-arm conditional-dependence experiment."""
import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from contextlib import contextmanager
from itertools import product
from pathlib import Path
from statistics import NormalDist, stdev, variance


ARMS = ("early_intact", "early_shuffled", "late_intact", "late_shuffled")
LABELS = ("accel", "exp", "coast")
WEIGHTS = {"early_intact": 1, "early_shuffled": -1, "late_intact": -1, "late_shuffled": 1}


def demand(test, message):
    if not test:
        raise ValueError(message)


@contextmanager
def reader(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="ascii", newline="") as f:
        yield csv.DictReader(f)


def forecasts(path):
    with reader(path) as rows:
        demand(rows.fieldnames == ["id", *ARMS], "forecast schema")
        joined = {}
        for row in rows:
            i = row["id"]
            demand(i and i not in joined, "duplicate or empty forecast ID")
            demand(all(row[a] in LABELS for a in ARMS), "unknown forecast class")
            joined[i] = row
    return joined


def compute(paths, key_path):
    demand(len(paths) == 3, "three fits required")
    predictions = [forecasts(p) for p in paths]
    ids = predictions[0].keys()
    demand(all(p.keys() == ids for p in predictions), "inconsistent forecast ID sets")
    seen, clusters = set(), defaultdict(list)
    correct = [Counter() for p in predictions]
    cells, assignment = {}, {}
    with reader(key_path) as key:
        demand({"id","label","h","sigma","f","latent","rep"} <= set(key.fieldnames), "scoring key schema")
        for row in key:
            i, label, latent = (row[f] for f in ("id","label","latent"))
            demand(i in ids and i not in seen and label in LABELS, "bad/missing/duplicate score ID or truth")
            seen.add(i)
            cell = (float(row["h"]), float(row["sigma"]), float(row["f"]), label)
            demand(assignment.setdefault(latent, cell) == cell, "latent crosses strata")
            repetitions = cells.setdefault(latent,set())
            demand(row["rep"] not in repetitions, "duplicate replicate position")
            repetitions.add(row["rep"])
            delta = 0
            for j,p in enumerate(predictions):
                for arm in ARMS:
                    hit = int(p[i][arm] == label)
                    correct[j][arm] += hit
                    delta += WEIGHTS[arm] * hit
            clusters[latent].append(delta)
    demand(seen == ids and len(seen) == 54000, "incomplete ID join")
    demand(len(clusters) == 13500 and all(len(rs) == 4 for rs in cells.values()), "cluster sizes")
    strata = defaultdict(list)
    for latent, values in clusters.items():
        strata[assignment[latent]].append(sum(values) / 12)
    expected = set(product((0.1,0.35,1.0),(.001,.005,.02),(.1,.25,.5,.75,.9),LABELS))
    demand(strata.keys()==expected and all(len(v)==100 for v in strata.values()), "stratified cluster counts")
    averages = {arm:sum(c[arm] for c in correct)*100/(3*len(ids)) for arm in ARMS}
    fit_d = [100 * sum(c[a] * WEIGHTS[a] for a in ARMS)/len(ids) for c in correct]
    delta = 100 * sum(sum(v) for v in strata.values())/len(clusters)
    se = 100 * math.sqrt(sum(len(v) * variance(v) for v in strata.values()))/len(clusters)
    intact=averages["early_intact"]-averages["late_intact"]
    shuffled=averages["early_shuffled"]-averages["late_shuffled"]
    demand(math.isclose(delta,intact-shuffled,abs_tol=1e-11),"contrast consistency")
    z=NormalDist().inv_cdf(.975)
    return dict(accuracy_pct=averages,correct_by_fit=correct,fit_primary_pp=fit_d,fit_sd_pp=stdev(fit_d),
                intact_pp=intact,shuffled_pp=shuffled,primary_pp=delta,se_pp=se,
                interval_pp=[delta-z*se,delta+z*se],test_latents=len(clusters),
                measurements=len(ids),forecast_hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("key",type=Path)
    parser.add_argument("forecasts",type=Path,nargs=3)
    args=parser.parse_args()
    print(json.dumps(compute(args.forecasts,args.key),indent=2))
