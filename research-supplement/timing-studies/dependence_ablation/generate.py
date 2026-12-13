"""Custodian entry point. Do not deliver private outputs to the predictor."""
import argparse
import hashlib
import itertools
import math
import random
import secrets
from pathlib import Path
import original_generator as g
from common import AUDIT, FITS, PUBLIC, REPS, SCHEDULES, dump, freeze, load, sha, write_csv
from predict import ratio_angle
import numpy as np

DERANGEMENTS = tuple(p for p in itertools.permutations(range(REPS)) if all(i != j for i,j in enumerate(p)))
assert len(DERANGEMENTS) == 9


def tape(master, domain):
    return random.Random(int.from_bytes(hashlib.sha256(master + b"\x00" + domain.encode("ascii")).digest(), "big"))


def cohort(master, name, shared, private):
    held = name == "blind"
    trajectories = tape(master, name+"/latents")
    shuffle = tape(master, name+"/row-shuffle")
    rows = []
    n = 0
    for h,sigma in itertools.product(g.H, g.SIGMAS):
        for fixed_f,label in itertools.product(g.MIXED if held else (None,), g.CLASSES):
            for _ in range(100 if held else 200):
                latent = f"{name}-L{n:05d}"
                n += 1
                f = trajectories.random() if fixed_f is None else fixed_f
                T = math.exp(trajectories.uniform(math.log(.7),math.log(1.4)))
                gain = math.exp(trajectories.uniform(math.log(.8),math.log(1.25)))
                off = trajectories.uniform(-2.,2.)
                start = trajectories.uniform(.2,1.2)
                w, st, sy = 4*h, sigma*math.sqrt(f), sigma*math.sqrt(1-f)
                donor = tape(master,latent+"/derangement").choice(DERANGEMENTS)
                group = []
                for rep in range(REPS):
                    base = latent+f"/rep{rep}"
                    ends = tape(master,base+"/endpoints")
                    er = 0
                    while True:
                        t0, te = start+ends.gauss(0,st), start+w+ends.gauss(0,st)
                        if 0 <= t0 < te:
                            break
                        er += 1
                    a = g.observe(label,t0,T,gain,off,sy,ends)
                    e = g.observe(label,te,T,gain,off,sy,ends)
                    inside, redraws = [], []
                    for fracs in SCHEDULES.values():
                        vals, rd = g.draw_interior(fracs,start,w,t0,te,st,sy,label,T,gain,off,
                                                   tape(master,base+"/interiors"))
                        inside.extend(vals)
                        redraws.append(rd)
                    raw = [latent,rep,donor[rep],h,sigma,f,label,T,gain,off,start,t0,te,a,e,
                           *inside,er,*redraws]
                    group.append((a,e,inside,raw))
                stamps = np.array([[a,*inside,e] for a,e,inside,_ in group])
                a,be,ce,bl,cl,e = stamps.T
                angles = [(ratio_angle(c-b,b-a),ratio_angle(e-c,c-b)) for b,c in ((be,ce),(bl,cl))]
                for r in range(REPS):
                    features = [x for first,second in angles for x in (first[r],second[r],first[r],second[donor[r]])]
                    rows.append(([h,*features] + ([] if held else [label]), group[r][3]))
    shuffle.shuffle(rows)
    def records(idx):
        for i, row in enumerate(rows):
            yield [f"{name}-{i:06d}",*row[idx]]
    pub = shared/f"{name}.csv.gz"
    audit = private/f"{name}-audit.csv.gz"
    write_csv(pub, PUBLIC if held else PUBLIC+["label"], records(0))
    write_csv(audit, AUDIT, records(1))
    return sha(pub),sha(audit)


def run(shared,private,master_file):
    code = freeze()
    if shared.resolve()==private.resolve():
        raise ValueError("Separate custody directories required")
    shared.mkdir(parents=True,exist_ok=False)
    private.mkdir(parents=True,exist_ok=False)
    master = bytes.fromhex(load(master_file)["master"]) if master_file else secrets.token_bytes(32)
    if len(master)!=32:
        raise ValueError("Wrong seed length")
    dump(private/"master.json",{"master":master.hex()})
    public, truth = {}, {}
    for name in (*FITS, "blind"):
        public[name],truth[name] = cohort(master,name,shared,private)
    dump(shared/"data-seal.json",public)
    dump(private/"custody-seal.json",{"source":code,"public":public,"audit":truth,
         "master_file":sha(private/"master.json")})
    print("shared manifest",sha(shared/"data-seal.json"),"custody manifest",sha(private/"custody-seal.json"))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--shared",type=Path,required=True)
    ap.add_argument("--private",type=Path,required=True)
    ap.add_argument("--master-file",type=Path)
    args=ap.parse_args()
    run(args.shared,args.private,args.master_file)
