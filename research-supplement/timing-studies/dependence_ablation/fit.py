"""Predict from public features only; seal all arms and fits together."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import predict
import numpy as np
from common import ARMS, FEATURES, FITS, PUBLIC, dump, freeze, load, read_csv, sha, write_csv


def table(file,training):
    rows = read_csv(file,PUBLIC + (["label"] if training else []))
    ids = [r["id"] for r in rows]
    h = np.array([float(r["h"]) for r in rows])[:,None]
    features = np.array([[float(r[k]) for k in FEATURES] for r in rows])
    views = {arm:features[:,2*i:2*i+2] for i,arm in enumerate(ARMS)}
    y = np.array([predict.LABELS.index(r["label"]) for r in rows]) if training else None
    if set(h.ravel()) != {.1,.35,1.0} or len(rows)!=(21600 if training else 54000):
        raise ValueError("Wrong cohort size or nominal spacing")
    return ids,h,views,y


def one(job):
    shared, out, name=job
    freeze()
    seals=load(shared/"data-seal.json")
    for cohort in (name,"blind"):
        if sha(shared/f"{cohort}.csv.gz")!=seals[cohort]:
            raise ValueError("Data checksum failure")
    train=table(shared/f"{name}.csv.gz",True)
    test=table(shared/"blind.csv.gz",False)
    predict.VIEWS = ARMS
    prediction=predict.classify(train,test)
    target=out/f"pred-{name}.csv.gz"
    write_csv(target,["id",*ARMS],([key,*[predict.LABELS[prediction[a][i]] for a in ARMS]]
                                  for i,key in enumerate(test[0])))
    return name,sha(target)


def run(shared,out,workers):
    out.mkdir(exist_ok=False,parents=True)
    jobs=[(shared,out,name) for name in FITS]
    if workers==1:
        hashes=dict(map(one,jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            hashes=dict(pool.map(one,jobs))
    dump(out/"prediction-seal.json",hashes)
    print("predictions",sha(out/"prediction-seal.json"),hashes)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("shared",type=Path);ap.add_argument("out",type=Path)
    ap.add_argument("--workers",type=int,choices=range(1,4),default=3)
    args=ap.parse_args();run(args.shared,args.out,args.workers)
