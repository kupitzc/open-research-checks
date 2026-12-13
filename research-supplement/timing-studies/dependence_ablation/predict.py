"""Cell-specific class-conditional ratio densities for the blind echo study."""
import os
for env in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[env]="1"

import argparse
import csv
import hashlib
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent
LABELS=("coast","accel","exp")
VIEWS={"cross":(0,), "first":(1,), "both":(1,2)}
TRAIN_HASH="53bf66436a4eb664036d103ca917791848e05192bfd259874c9931b0b57039c3"
BLIND_HASH="cbcf2c39c0322b554ba5ca6e80d7360e69156edce20641f52c16e0025260bcd4"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ratio_angle(num, den):
    """atan(num/den), using a bounded extended-real chart with missing 0/0."""
    angle=np.arctan2(np.where(den<0,-num,num),np.abs(den))
    return np.where((den==0)&(num==0),np.nan,angle)


def read(path, labeled):
    with path.open(newline="",encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    ids=[r["id"] for r in rows]
    assert len(set(ids))==len(rows)
    cells=np.array([(float(r["h"]),float(r["sigma"])) for r in rows])
    a,b,c,d=np.array([[float(r[k]) for k in "abcd"] for r in rows]).T
    assert np.isfinite([a,b,c,d]).all()
    u,v,w=b-a,c-b,d-c
    first,second=ratio_angle(v,u),ratio_angle(w,v)
    # Homogeneous normalization prevents overflow of products. Discard the scale.
    size=np.maximum.reduce((np.abs(u),np.abs(v),np.abs(w)))
    size=np.where(size==0,1,size)
    u,v,w=u/size,v/size,w/size
    obs=np.column_stack((ratio_angle((u+v)*(v+w),v*(u+v+w)),first,second))
    # Enforce ideal coincidences before any scores. Never use a row's label here.
    clean=cells[:,1]==0
    tol=1e-9
    for j,landmark in enumerate((np.arctan(4/3),np.pi/4,np.pi/4)):
        match=clean&(np.abs(obs[:,j]-landmark)<tol)
        obs[match,j]=landmark
    equal=clean&(np.abs(obs[:,1]-obs[:,2])<tol)
    mean=(obs[equal,1]+obs[equal,2])/2
    # Snap the diagonal only for the two-coordinate view. Preserve first alone.
    pair=obs[:,1:3].copy()
    pair[equal]=mean[:,None]
    obs[clean]=np.round(obs[clean],9)
    pair[clean]=np.round(pair[clean],9)
    views={"cross":obs[:,:1],"first":obs[:,1:2],"both":pair}
    labels=np.array([LABELS.index(r["label"]) for r in rows]) if labeled else None
    return ids,cells,views,labels


def scores(samples,query):
    """Equal-weight Student kernel mixture, with a robust bandwidth matrix."""
    n,d=samples.shape
    if not n:
        return np.full(len(query),-np.inf)
    low,high=np.quantile(samples,[.05,.95],axis=0)
    clipped=np.clip(samples,low,high)
    centered=clipped-clipped.mean(axis=0)
    covariance=centered.T@centered/max(n-1,1)
    eigen,axes=np.linalg.eigh(covariance)
    widths=np.maximum(np.sqrt(np.maximum(eigen,0))*n**(-1/(d+4)),1e-6)
    whitening=axes/widths
    values=[]
    for start in range(0,len(query),96):
        distance=(query[start:start+96,None,:]-samples[None,:,:])@whitening
        rr=(distance**2).sum(axis=2)
        k=(1+rr/5)**(-(5+d)/2)
        values.extend(np.log(k.mean(axis=1))-np.log(widths).sum())
    return np.array(values)


def classify(training,targets):
    _,cells,views,labels=training
    ids,regimes,new,_=targets
    result={m:np.zeros(len(ids),dtype=int) for m in VIEWS}
    for cell in sorted(set(map(tuple,regimes))):
        tr=(cells==cell).all(axis=1)
        at=np.flatnonzero((regimes==cell).all(axis=1))
        if not tr.any():
            raise ValueError(f"Unknown physical regime {cell}")
        for m in VIEWS:
            examples,queries=views[m][tr],new[m][at]
            patterns=np.isfinite(queries)
            for pattern in np.unique(patterns,axis=0):
                here=(patterns==pattern).all(axis=1)
                if not pattern.any():
                    continue
                q=queries[here][:,pattern]
                s=examples[:,pattern]
                ok=np.isfinite(s).all(axis=1)
                loglik=np.column_stack([scores(s[ok&(labels[tr]==i)],q) for i in range(3)])
                result[m][at[here]]=np.argmax(loglik,axis=1)
    return result


def subset(data,ix):
    ids,cells,views,labels=data
    return [ids[i] for i in ix],cells[ix],{m:v[ix] for m,v in views.items()},labels[ix]


def develop(data):
    _,cells,_,labels=data
    rng=np.random.default_rng(73609)
    hold=[]
    for cell in sorted(set(map(tuple,cells))):
        for i in range(3):
            subset_rows=np.flatnonzero((cells==cell).all(axis=1)&(labels==i))
            hold.extend(rng.permutation(subset_rows)[:len(subset_rows)//5])
    hold=np.array(sorted(hold))
    fit=np.setdiff1d(np.arange(len(labels)),hold)
    test=subset(data,hold)
    pred=classify(subset(data,fit),test)
    for m in VIEWS:
        print(m,{str(s):round(float((pred[m][test[1][:,1]==s]==test[3][test[1][:,1]==s]).mean()),5)
                 for s in sorted(set(test[1][:,1]))},"all",round(float((pred[m]==test[3]).mean()),5))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("phase",choices=("develop","predict"))
    phase=ap.parse_args().phase
    train=ROOT/"train.csv"
    if sha(train)!=TRAIN_HASH:
        raise ValueError("Unexpected training bytes")
    training=read(train,True)
    if phase=="develop":
        develop(training)
        return
    blind=ROOT/"blind.csv"
    if sha(blind)!=BLIND_HASH:
        raise ValueError("Unexpected blind bytes")
    held=read(blind,False)
    pred=classify(training,held)
    path=ROOT/"predictions.csv"
    with path.open("x",encoding="utf-8",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(("id",*VIEWS))
        writer.writerows((key,*(LABELS[pred[m][i]] for m in VIEWS)) for i,key in enumerate(held[0]))
    print(len(held[0]),"predictions, SHA-256",sha(path))


if __name__=="__main__":
    main()
