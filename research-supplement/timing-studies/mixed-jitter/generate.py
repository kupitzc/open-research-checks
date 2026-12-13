"""Seeded generator for the R36 mixed-jitter study. No third-party dependencies."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import secrets

CLASSES = ("coast", "accel", "exp")
H = (0.1, 0.35, 1.0)
SIGMA = (0.001, 0.005, 0.02)
MIXED = (0.1, 0.25, 0.5, 0.75, 0.9)
SHARES = (0.0, *MIXED, 1.0)
COLUMNS = ("id", "h", "sigma", "a", "b", "c", "d")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_rows(path, header, rows):
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def trace(rng, label, h, sigma, f):
    T = math.exp(rng.uniform(math.log(.7), math.log(1.4)))
    gain = math.exp(rng.uniform(math.log(.8), math.log(1.25)))
    offset = rng.uniform(-2, 2)
    start = rng.uniform(.2, 1.2)
    schedule_sd = sigma * math.sqrt(f)
    readout_sd = sigma * math.sqrt(1-f)
    redrawn = 0
    while True:
        times = [start + j*h + rng.gauss(0, schedule_sd) for j in range(4)]
        if times[0] >= 0 and all(u < v for u,v in zip(times,times[1:])):
            break
        redrawn += 1
    if label == "coast":
        raw = times
    elif label == "accel":
        raw = [t/(1+t/T) for t in times]
    else:
        raw = [-T*math.expm1(-t/T) for t in times]
    return [offset + gain*y + rng.gauss(0,readout_sd) for y in raw], redrawn


def generate(private, shared, seeds):
    for folder in (private,shared):
        folder.mkdir(parents=True,exist_ok=True)
    files = []
    redrawn = {}
    for split in ("train", "blind"):
        rng = random.Random(seeds[split])
        rows = []
        redrawn[split] = 0
        for h in H:
            for sigma in SIGMA:
                for label in CLASSES:
                    for share in ((None,) if split == "train" else SHARES):
                        for _ in range(800 if split == "train" else 250):
                            f = rng.random() if share is None else share
                            stamps,retries = trace(rng,label,h,sigma,f)
                            redrawn[split] += retries
                            rows.append((h,sigma,stamps,label,f))
        rng.shuffle(rows)
        data, key = [], []
        for i,(h,sigma,stamps,label,f) in enumerate(rows):
            idx = f"{split}-{i:05d}"
            data.append([idx,h,sigma,*stamps]+([label] if split=="train" else []))
            if split=="blind":
                key.append([idx,label,f])
        path = shared / (split+".csv")
        write_rows(path, (*COLUMNS,"label") if split=="train" else COLUMNS, data)
        files.append(path)
        if split=="blind":
            path = private / "key.csv"
            write_rows(path, ("id","label","f"), key)
            files.append(path)
    receipt = {p.name:sha(p) for p in files}
    (private/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    (private/"redraws.json").write_text(json.dumps(redrawn,indent=2)+"\n")
    return receipt


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("private",type=Path)
    parser.add_argument("shared",type=Path)
    parser.add_argument("--seeds",type=Path)
    args = parser.parse_args()
    seeds = json.loads(args.seeds.read_text()) if args.seeds else {s:secrets.randbits(128) for s in ("train","blind")}
    args.private.mkdir(parents=True,exist_ok=True)
    (args.private/"seeds.json").write_text(json.dumps(seeds,indent=2)+"\n")
    print(json.dumps(generate(args.private,args.shared,seeds),indent=2))
