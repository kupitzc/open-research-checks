"""Custodian scoring; verify public, private and prediction receipts before joining."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import NormalDist
from common import ARMS, AUDIT, FITS, PUBLIC, REPS, dump, freeze, load, read_csv, sha
from predict import LABELS, ratio_angle
import numpy as np


def run(shared,private,pred_dir,out):
    commitment=freeze()
    seals=load(pred_dir/"prediction-seal.json")
    data=load(shared/"data-seal.json")
    custody=load(private/"custody-seal.json")
    if custody["source"]!=commitment or data!=custody["public"] or set(seals)!=set(FITS):
        raise ValueError("Receipt mismatch")
    for name in FITS:
        if seals[name]!=sha(pred_dir/f"pred-{name}.csv.gz"):
            raise ValueError("Forecast checksum mismatch")
    if data["blind"]!=sha(shared/"blind.csv.gz") or custody["audit"]["blind"]!=sha(private/"blind-audit.csv.gz"):
        raise ValueError("Blind checksum mismatch")
    audit=sorted(read_csv(private/"blind-audit.csv.gz",AUDIT),key=lambda r:(r["latent"],int(r["rep"])))
    ids=[r["id"] for r in audit]
    if len(ids)!=54000:
        raise ValueError("Missing blind rows")
    public={r["id"]:r for r in read_csv(shared/"blind.csv.gz",PUBLIC)}
    if set(public)!=set(ids):
        raise ValueError("Unmatched public records")
    features=np.array([[float(public[key][f"{s}_{a}{j}"]) for s in ("early","late")
                        for a in ("i","s") for j in (1,2)] for key in ids]).reshape(-1,REPS,2,2,2)
    for j,schedule in enumerate(("early","late")):
        a,b,c,e=np.array([[float(r[k]) for k in ("a",schedule+"_b",schedule+"_c","e")] for r in audit]).T
        rebuilt=np.column_stack((ratio_angle(c-b,b-a),ratio_angle(e-c,c-b))).reshape(-1,REPS,2)
        if not np.array_equal(rebuilt, features[:,:,j,0,:], equal_nan=True):
            raise ValueError("Raw stamps do not reconstruct the public intact angles")
    labels=np.array([LABELS.index(r["label"]) for r in audit]).reshape(-1,REPS)
    strata=[]
    for start in range(0,len(audit),REPS):
        group=audit[start:start+REPS]
        nominal=tuple(group[0][k] for k in ("h","sigma","f","label"))
        constant=("latent","h","sigma","f","label","T","gain","offset","start")
        if any(len({r[k] for r in group})!=1 for k in constant) or [int(r["rep"]) for r in group]!=list(range(REPS)):
            raise ValueError("Bad latent cluster")
        donors=[int(r["donor"]) for r in group]
        if sorted(donors)!=list(range(REPS)) or any(r==d for r,d in enumerate(donors)):
            raise ValueError("Invalid donor permutation")
        ar=features[start//REPS]
        if not np.array_equal(ar[:,:,0,0],ar[:,:,1,0],equal_nan=True) or not np.array_equal(
            ar[donors,:,0,1],ar[:,:,1,1],equal_nan=True):
            raise ValueError("Angle pairing mismatch")
        strata.append(nominal)
    if len(set(strata))!=135 or set(Counter(strata).values())!={100}:
        raise ValueError("Stratum counts changed")
    pred=[]
    for name in FITS:
        rows={r["id"]:r for r in read_csv(pred_dir/f"pred-{name}.csv.gz",["id",*ARMS])}
        if set(rows)!=set(ids):
            raise ValueError("Unmatched forecast records")
        pred.append([[LABELS.index(rows[i][a]) for a in ARMS] for i in ids])
    p=np.asarray(pred,dtype=np.int8).reshape(len(FITS),-1,REPS,len(ARMS))
    hits=(p==labels[None,:,:,None]).astype(np.int8)
    diff_i=hits[:,:,:,0]-hits[:,:,:,2]
    diff_s=hits[:,:,:,1]-hits[:,:,:,3]
    latent_fit=(diff_i-diff_s).mean(axis=2)
    cluster=latent_fit.mean(axis=0)
    unique=sorted(set(strata));codes={g:i for i,g in enumerate(unique)}
    code=np.array([codes[g] for g in strata]); n=len(cluster)
    def bounded(latent):
        means=latent.mean(axis=0)
        var=sum(len(x)*x.var(ddof=1) for j in range(len(unique)) for x in [means[code==j]])/n**2
        se=100*float(np.sqrt(var)); est=100*float(means.mean()); z=NormalDist().inv_cdf(.975)
        return {"estimate_pp":est,"se_pp":se,"ci95_pp":[est-z*se,est+z*se]}
    def summary(mask):
        return {"latents":int(mask.sum()),"accuracy_pct":dict(zip(ARMS,(100*hits[:,mask].mean(axis=(0,1,2))).tolist())),
                "intact_early_minus_late_pp":float(100*diff_i[:,mask].mean()),
                "shuffled_early_minus_late_pp":float(100*diff_s[:,mask].mean()),
                "did_pp":float(100*cluster[mask].mean())}
    perfit=100*latent_fit.mean(axis=1)
    report={"source_sha256":commitment,"forecast_seal_sha256":sha(pred_dir/"prediction-seal.json"),
            "all":summary(np.ones(n,dtype=bool)),"primary":bounded(latent_fit),
            "intact_contrast":bounded(diff_i.mean(axis=2)),"shuffled_contrast":bounded(diff_s.mean(axis=2)),
            "fit_primary_pp":dict(zip(FITS,perfit.tolist())),"fit_sd_pp":float(perfit.std(ddof=1)),
            "fit_range_pp":[float(perfit.min()),float(perfit.max())],"groups":{},"cells":[],"confusion":{}}
    for k,idx in (("h",0),("sigma",1),("f",2),("class",3)):
        report["groups"][k]={v:summary(np.array([t[idx]==v for t in strata])) for v in sorted({t[idx] for t in strata})}
    for g in unique:
        report["cells"].append({"h":g[0],"sigma":g[1],"f":g[2],"label":g[3],**summary(code==codes[g])})
    for arm_i,arm in enumerate(ARMS):
        report["confusion"][arm]=[[int((p[:,labels[:,0]==a,:,arm_i]==b).sum()) for b in range(3)] for a in range(3)]
    controls={}
    for arm,sched in enumerate(("early","late")):
        x=features[:,:,arm,0,0];y=features[:,:,arm,0,1];sh=features[:,:,arm,1,1]
        valid=np.isfinite(x).all(axis=1)&np.isfinite(y).all(axis=1)
        x,y,sh=x[valid],y[valid],sh[valid]
        same=(x*y).sum(axis=1)
        offdiag=(x.sum(axis=1)*y.sum(axis=1)-same)/(REPS*(REPS-1))
        controls[sched]={"finite_latents":int(valid.sum()),"within_latent_cov_rad2":float((same/REPS-offdiag).mean()),
                         "shuffled_minus_all_distinct_products_rad2":float(((x*sh).mean(axis=1)-offdiag).mean())}
    report["feature_controls"]=controls
    report["redraws"]={k:sum(int(r[k]) for r in audit) for k in ("endpoint_redraws","early_redraws","late_redraws")}
    report["groups_with_distinct_endpoint_pairs"]=sum(
        len({(r["a"],r["e"]) for r in audit[i:i+REPS]})==REPS for i in range(0,len(audit),REPS))
    dump(out,report)
    print(report["primary"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for arg in ("shared","private","predictions","output"):
        ap.add_argument(arg,type=Path)
    a=ap.parse_args();run(a.shared,a.private,a.predictions,a.output)
