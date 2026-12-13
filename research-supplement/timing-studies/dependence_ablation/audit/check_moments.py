"""Verify first/second mixed moments over the twelve off-diagonal pairs directly."""
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import covariance, fmean
from check_features import read

def moments(root):
    _,public=read(root/"shared"/"blind.csv.gz")
    _,labels=read(root/"private"/"blind-audit.csv.gz")
    features={r["id"]:r for r in public}
    groups=defaultdict(list)
    for r in labels:groups[r["latent"]].append(features[r["id"]])
    result={}
    for arm in ("early","late"):
        cov=[];excess=[]
        for rows in groups.values():
            x,y,z=zip(*((float(r[arm+"_i1"]),float(r[arm+"_i2"]),float(r[arm+"_s2"])) for r in rows))
            if not all(map(math.isfinite,(*x,*y))):continue
            ref=fmean(a*b for i,a in enumerate(x) for j,b in enumerate(y) if i!=j)
            intact=fmean(a*b for a,b in zip(x,y))
            shuffled=fmean(a*b for a,b in zip(x,z))
            diff=intact-ref
            assert math.isclose(diff,covariance(x,y),abs_tol=2e-15)
            cov.append(diff);excess.append(shuffled-ref)
        result[arm]={"finite_latents":len(cov),"within_latent_cov_rad2":fmean(cov),
                     "shuffled_minus_all_distinct_products_rad2":fmean(excess)}
    return result

if __name__=="__main__":
    import sys
    print(json.dumps(moments(Path(sys.argv[1])),indent=2))
