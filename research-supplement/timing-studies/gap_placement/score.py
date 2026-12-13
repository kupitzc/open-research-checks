"""Custodian scoring. Verify every prediction seal before reading held-out truth."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import NormalDist
import numpy as np
from common import ARMS,FITS,dump,freeze,load,read_rows,sha,write_rows
from generate import KEY_FIELDS
from original_generator import CLASSES

def run(root):
    freeze(check=True)
    shared=root/"shared";private=root/"private"
    seals=load(shared/"prediction-seal.json")
    if set(seals)!=set(FITS):raise ValueError("Incomplete fits")
    predictions=[]
    for name in FITS:
        file=shared/f"pred-{name}.csv.gz"
        if sha(file)!=seals[name]:raise ValueError("Prediction hash mismatch")
        predictions.append({r["id"]:[CLASSES.index(r[a]) for a in ARMS] for r in read_rows(file,["id",*ARMS])})
    if sha(private/"key.csv.gz")!=load(private/"generation.json")["key"]:raise ValueError("Key hash mismatch")
    key=read_rows(private/"key.csv.gz",KEY_FIELDS)
    ids=[r["id"] for r in key]
    if any(set(p)!=set(ids) for p in predictions):raise ValueError("Unmatched IDs")
    truth=np.array([CLASSES.index(r["label"]) for r in key])
    sig=np.array([float(r["sigma"]) for r in key])
    groups=[(r["h"],r["sigma"],r["f"],r["label"]) for r in key]
    counts=Counter(groups)
    if len(counts)!=135 or set(counts.values())!={100}:raise ValueError("Invalid test stratification")
    unique={g:i for i,g in enumerate(sorted(counts))}
    strata=np.array([unique[g] for g in groups]);arms=list(ARMS)
    pred=np.array([[p[x] for x in ids] for p in predictions])
    right=pred==truth[None,:,None]
    allrows=np.ones(len(key),dtype=bool)
    def contrast(mask,i,j,comparisons):
        diff=right[:,mask,i].astype(float)-right[:,mask,j]
        per_trace=diff.mean(axis=0);per_fit=diff.mean(axis=1)*100
        group=strata[mask];n=mask.sum()
        var=sum(len(v)*v.var(ddof=1) for g in np.unique(group) for v in [per_trace[group==g]])/n**2
        z=NormalDist().inv_cdf(1-.025/comparisons)
        estimate=float(100*per_trace.mean());half=float(z*np.sqrt(var)*100)
        return {"n":int(n),"delta_pp":estimate,"ci_pp":[estimate-half,estimate+half],
                "conditional_se_pp":float(np.sqrt(var)*100),"fit_deltas_pp":per_fit.tolist(),
                "fit_sd_pp":float(per_fit.std(ddof=1)),"fit_range_pp":[float(per_fit.min()),float(per_fit.max())],
                "gain_loss_by_fit":[[int((r==1).sum()),int((r==-1).sum())] for r in diff]}
    scores={"primary":contrast(allrows,0,2,1),"secondary":{},"noise":{},"arms":{}}
    for i,j in combinations(range(4),2):
        name=f"{arms[i]}-{arms[j]}"
        if (i,j)!=(0,2):scores["secondary"][name+"/all"]=contrast(allrows,i,j,23)
        for k,cls in enumerate(CLASSES):
            scores["secondary"][name+"/"+cls]=contrast(truth==k,i,j,23)
        for s in sorted(set(sig)):
            scores["noise"][name+"/"+str(s)]=contrast(sig==s,i,j,18)
    for i,a in enumerate(arms):
        groups={"all":allrows,**{c:truth==j for j,c in enumerate(CLASSES)}}
        tab={}
        for k,mask in groups.items():
            hits=right[:,mask,i].sum(axis=1)
            tab[k]={"n":int(mask.sum()),"hits_per_fit":hits.tolist(),"mean_pct":float(np.mean(hits)*100/mask.sum())}
        tab["confusion_total_five_fits"]=[[int((pred[:,truth==j,i]==k).sum()) for k in range(3)] for j in range(3)]
        scores["arms"][a]=tab
    output=root/"results";output.mkdir(exist_ok=False)
    dump(output/"scores.json",scores)
    fields=KEY_FIELDS+[f"{n}_{a}" for n in FITS for a in arms]
    write_rows(output/"trace-results.csv.gz",fields,([*[r[f] for f in KEY_FIELDS],*[CLASSES[j] for j in pred[:,t,:].ravel()]] for t,r in enumerate(key)))
    digest={f:sha(output/f) for f in ("scores.json","trace-results.csv.gz")}
    dump(output/"result-seal.json",digest)
    print("Primary:",scores["primary"],flush=True)
    return scores

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);run(p.parse_args().root)
