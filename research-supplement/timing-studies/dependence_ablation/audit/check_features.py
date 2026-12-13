"""Rebuild each view from custody stamps without reading any forecasts."""
import csv
import gzip
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from rescore import demand

ARMS=("early","late")
PUBLIC=["id","h"]+[f"{a}_{v}{k}" for a in ARMS for v in ("i","s") for k in (1,2)]
PARAM=("h","sigma","f","label","T","gain","offset","start")

def read(path):
    with gzip.open(path,"rt",newline="",encoding="ascii") as f:
        reader=csv.DictReader(f)
        return reader.fieldnames,list(reader)

def check_donors(p):
    demand(sorted(p)==[0,1,2,3] and all(i!=j for i,j in enumerate(p)),"invalid donor permutation")

def angle(num,den):
    if den==num==0: return math.nan
    return math.atan2(-num if den<0 else num,abs(den))

def same(x,y):
    return math.isclose(x,y,rel_tol=0,abs_tol=2e-15) or (math.isnan(x) and math.isnan(y))

def block(audit,features):
    demand(len(audit)==4 and {int(r["rep"]) for r in audit}==set(range(4)),"repetition IDs or cluster size")
    audit=sorted(audit,key=lambda r:int(r["rep"]))
    demand(len({tuple(r[k] for k in PARAM) for r in audit})==1,"latent values differ within cluster")
    donors=[int(z["donor"]) for z in audit]
    check_donors(donors)
    # Distinct actual endpoint times and readouts provide a replay check for this finite draw.
    for name in ("t0","tend","a","e"):
        demand(len({r[name] for r in audit})==4,"reused or identical endpoint: "+ name)
    for s in ARMS:
        recomputed=[]
        for r in audit:
            a,b,c,e=(float(r[key]) for key in ("a",s+"_b",s+"_c","e"))
            recomputed.append((angle(c-b,b-a),angle(e-c,c-b)))
        for i,r in enumerate(audit):
            z=features[r["id"]]
            demand(z["h"]==r["h"] and z.get("label",r["label"])==r["label"],"public/audit metadata mismatch")
            measured=tuple(float(z[s+"_"+tag]) for tag in ("i1","i2","s1","s2"))
            u,v=recomputed[i]
            expected=(u,v,u,recomputed[donors[i]][1])
            demand(all(same(x,y) for x,y in zip(measured,expected)),"feature reconstruction or donor mismatch")
        for k in ("1","2"):
            intact=[features[r["id"]][f"{s}_i{k}"] for r in audit]
            shuffled=[features[r["id"]][f"{s}_s{k}"] for r in audit]
            demand(Counter(intact)==Counter(shuffled),"marginal values changed")
    return tuple(r["donor"] for r in audit)

def check(root):
    global_ids=set()
    global_nuisance=set()
    result={}
    for cohort in ("fit1","fit2","fit3","blind"):
        header,f=read(root/"shared"/f"{cohort}.csv.gz")
        _,rows=read(root/"private"/f"{cohort}-audit.csv.gz")
        held=cohort=="blind"
        demand(header==PUBLIC+([] if held else ["label"]),"unexpected public columns")
        groups=defaultdict(list);cells=Counter();derangements=Counter();redraws=Counter()
        features={z["id"]:z for z in f}
        demand(len(features)==len(f)==len(rows)==(54000 if held else 21600),"row count")
        demand(sorted(z["id"] for z in rows)==sorted(features),"audit/public ID mismatch")
        demand(global_ids.isdisjoint(features),"cohort collision")
        global_ids.update(features)
        for r in rows:
            groups[r["latent"]].append(r)
            for name in ("endpoint","early","late"):
                redraws[name]+=int(r[name+"_redraws"])
        for group in groups.values():
            derangements[block(group,features)]+=1
            r=group[0]
            nuisance=tuple(r[p] for p in ("T","gain","offset","start"))
            demand(nuisance not in global_nuisance,"duplicate nuisance draw across latent blocks")
            global_nuisance.add(nuisance)
            cell=(float(r["h"]),float(r["sigma"]),r["label"])
            cells[cell+(float(r["f"]),) if held else cell]+=1
        expected=itertools.product((.1,.35,1.),(.001,.005,.02),("coast","accel","exp"),*((.1,.25,.5,.75,.9),) if held else ())
        demand(set(cells)==set(expected) and set(cells.values())==({100} if held else {200}),"latent stratum imbalance")
        result[cohort]=dict(rows=len(rows),latents=len(groups),observed_derangements=len(derangements),redraws=redraws)
    return result

if __name__=="__main__":
    import sys
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
