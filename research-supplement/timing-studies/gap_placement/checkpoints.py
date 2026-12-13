"""Compare the six frozen geometry checkpoints with the five fitted classifiers."""
import csv
import gzip
import sys
from pathlib import Path

with gzip.open(Path(sys.argv[1]), "rt", newline="", encoding="ascii") as f:
    rows = list(csv.DictReader(f))
arms = ("early", "equal", "middle", "late")
def rates(h=None, sigma=None, noise_f=None, labels=("exp","accel","coast")):
    selected = [r for r in rows if r["label"] in labels and
                all(v is None or float(r[k]) == v for k,v in (("h",h),("sigma",sigma),("f",noise_f)))]
    return [100*sum(r[f"fit{i}_{arm}"]==r["label"] for r in selected for i in range(1,6))/(5*len(selected))
            for arm in arms]
for name,params in [("C1",{}),("C2",{"labels":("accel","exp")})]:
    print(name, *rates(**params))
for h,s in ((.35,.001),(.35,.005),(1.,.005),(1.,None)):
    for labels in (("accel","exp","coast"),("accel","exp")):
        print("C3" if s else "C4",h,s,labels,*rates(h=h,sigma=s,labels=labels))
for labels in (("coast",),("accel","exp")):
    print("C5",labels,*rates(h=.1,labels=labels))
for f in (.1,.25,.9):
    print("C6",f,*rates(noise_f=f))
