"""Blind step. Its only data argument is the shared directory."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import predict
import numpy as np
from common import ARMS,FIELDS,FITS,dump,freeze,load,read_rows,sha,write_rows

def table(path,training):
    rows=read_rows(path,FIELDS+(["label"] if training else []))
    ids=[r["id"] for r in rows]
    mat=np.array([[float(r[k]) for k in FIELDS[1:]] for r in rows])
    if not np.isfinite(mat).all(): raise ValueError("Nonfinite data")
    h,a,e=mat[:,:3].T
    views={}
    for j,arm in enumerate(ARMS):
        b,c=mat[:,3+2*j:5+2*j].T
        views[arm]=np.column_stack((predict.ratio_angle(c-b,b-a),predict.ratio_angle(e-c,c-b)))
    y=np.array([predict.LABELS.index(r["label"]) for r in rows]) if training else None
    return ids,h[:,None],views,y

def fit_one(args):
    shared,name=args
    freeze(check=True)
    seals=load(shared/"data-seal.json")
    for dataset in (name,"blind"):
        if sha(shared/f"{dataset}.csv.gz")!=seals[dataset]:raise ValueError("Input hash mismatch")
    tr=table(shared/f"{name}.csv.gz",True)
    held=table(shared/"blind.csv.gz",False)
    predict.VIEWS=tuple(ARMS)
    pred=predict.classify(tr,held)
    path=shared/f"pred-{name}.csv.gz"
    write_rows(path,["id",*ARMS],([x,*[predict.LABELS[pred[a][i]] for a in ARMS]] for i,x in enumerate(held[0])))
    return name,sha(path)

def run(shared,workers):
    if (shared/"prediction-seal.json").exists():raise FileExistsError("Predictions already sealed")
    args=[(shared,n) for n in FITS]
    if workers>1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            hashes=dict(pool.map(fit_one,args))
    else:hashes=dict(map(fit_one,args))
    dump(shared/"prediction-seal.json",hashes)
    print("sealed",sha(shared/"prediction-seal.json"),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("shared",type=Path);p.add_argument("--workers",type=int,default=2)
    args=p.parse_args();run(args.shared,args.workers)
