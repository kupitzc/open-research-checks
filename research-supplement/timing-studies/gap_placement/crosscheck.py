"""Independent standard-library readback of held-out scores and conditional intervals."""
from collections import Counter,defaultdict
import csv,gzip,hashlib,itertools,json,math,statistics,sys
from pathlib import Path

root=Path(sys.argv[1])
def read(name):
    with gzip.open(root/name,"rt",encoding="ascii",newline="") as fp:return list(csv.DictReader(fp))
def load(name):return json.loads((root/name).read_text())
def digest(name):return hashlib.sha256((root/name).read_bytes()).hexdigest()
truth={r["id"]:r for r in read("private/key.csv.gz")}
scores=load("results/scores.json")
seals=load("shared/prediction-seal.json")
labels=["coast","accel","exp"]
arms=["early","middle","late","equal"]
preds=[]
for name,s in sorted(seals.items()):
    file=f"shared/pred-{name}.csv.gz";assert digest(file)==s
    p={r["id"]:r for r in read(file)};assert set(p)==set(truth)
    preds.append(p)
for i,j in itertools.combinations(arms,2):
    strata=defaultdict(list)
    for t,k in truth.items():
        label=k["label"]
        dif=sum(int(p[t][i]==label)-int(p[t][j]==label) for p in preds)/len(preds)
        strata[(k["h"],k["sigma"],k["f"],label)].append(dif)
    for subset in ["all",*labels,"0.001","0.005","0.02"]:
        cells=[vs for (h,s,f,c),vs in strata.items() if subset in ("all",s,c)]
        assert all(len(v)==100 for v in cells)
        n=sum(map(len,cells))
        delta=100*sum(map(sum,cells))/n
        se=100*math.sqrt(sum(len(v)*statistics.variance(v) for v in cells))/n
        k=i+"-"+j+"/"+subset
        if (i,j,subset)==("early","late","all"):tab=scores["primary"];family=1
        elif subset in ("all",*labels):tab=scores["secondary"][k];family=23
        else:tab=scores["noise"][k];family=18
        z=statistics.NormalDist().inv_cdf(1-.025/family)
        assert tab["n"]==n and abs(delta-tab["delta_pp"])<1e-10
        assert max(abs(delta+x*z*se-v) for x,v in zip((-1,1),tab["ci_pp"]))<1e-10
for a in arms:
    conf=Counter((k["label"],p[t][a]) for t,k in truth.items() for p in preds)
    assert [[conf[y,z] for z in labels] for y in labels]==scores["arms"][a]["confusion_total_five_fits"]
joined=read("results/trace-results.csv.gz")
assert len(joined)==len(truth)==13500
for row in joined:
    k=truth[row["id"]]
    assert all(row[f]==x for f,x in k.items())
    assert all(row[f"fit{ix}_{a}"]==p[row["id"]][a] for ix,p in enumerate(preds,1) for a in arms)
print("Independent readback passed all 42 paired estimates and intervals, all four confusion matrices, and all 270,000 predictions in the joined trace receipt.")
