"""Custodian step. The data law and interior sampler come from the frozen generator."""
import argparse
import hashlib
import math
import random
import secrets
from collections import Counter
from pathlib import Path
from common import ARMS,FIELDS,FITS,dump,freeze,load,sha,write_rows
import original_generator as g

KEY_FIELDS = ["id","h","sigma","f","label","T","gain","offset","start","t0","tend","endpoint_redraws"] + [f"redraw_{a}" for a in ARMS]

def stream(master, name):
    return random.Random(int.from_bytes(hashlib.sha256(bytes.fromhex(master)+name.encode("ascii")).digest(),"big"))

def cohort(root,master,name,hidden):
    base=stream(master,name+"/base")
    keys=stream(master,name+"/interior")
    shuffler=stream(master,name+"/shuffle")
    rows=[]
    counts=Counter({a:0 for a in ("endpoints",*ARMS)})
    for h in g.H:
        for sigma in g.SIGMAS:
            for fixed_f in (g.MIXED if hidden else (None,)):
                for label in g.CLASSES:
                    for _ in range(100 if hidden else 800):
                        f=base.random() if fixed_f is None else fixed_f
                        T=math.exp(base.uniform(math.log(.7),math.log(1.4)))
                        gain=math.exp(base.uniform(math.log(.8),math.log(1.25)))
                        off=base.uniform(-2,2)
                        start=base.uniform(.2,1.2)
                        st,sy=sigma*math.sqrt(f),sigma*math.sqrt(1-f)
                        window=g.WINDOW_MULT*h
                        er=0
                        while True:
                            t0=start+base.gauss(0,st)
                            tend=start+window+base.gauss(0,st)
                            if t0>=0 and tend>t0: break
                            er+=1
                        a=g.observe(label,t0,T,gain,off,sy,base)
                        e=g.observe(label,tend,T,gain,off,sy,base)
                        seed=keys.getrandbits(128)
                        observations=[h,a,e]
                        redraws=[]
                        counts["endpoints"]+=er
                        for arm,fracs in ARMS.items():
                            vals,rd=g.draw_interior(fracs,start,window,t0,tend,st,sy,label,T,gain,off,random.Random(seed))
                            observations.extend(vals)
                            redraws.append(rd)
                            counts[arm]+=rd
                        key=[h,sigma,f,label,T,gain,off,start,t0,tend,er,*redraws]
                        rows.append((observations,key))
    shuffler.shuffle(rows)
    def make_rows(custody):
        for i,(obs,key) in enumerate(rows):
            content=key if custody else (obs if hidden else [*obs,key[3]])
            yield [f"{name}-{i:05d}",*content]
    path=root/"shared"/f"{name}.csv.gz"
    write_rows(path,FIELDS if hidden else FIELDS+["label"],make_rows(False))
    if hidden:write_rows(root/"private"/"key.csv.gz",KEY_FIELDS,make_rows(True))
    return sha(path),dict(counts)

def create(root,master_file):
    code=freeze(check=True)
    root.mkdir(exist_ok=False,parents=True)
    for folder in ("shared","private"): (root/folder).mkdir()
    master = load(master_file)["master"] if master_file else secrets.token_hex(32)
    if len(bytes.fromhex(master))!=32:raise ValueError("Invalid master")
    dump(root/"private"/"seeds.json",{"master":master})
    public,redraws={},{}
    for name in (*FITS,"blind"):
        public[name],redraws[name]=cohort(root,master,name,name=="blind")
    dump(root/"shared"/"data-seal.json",public)
    dump(root/"private"/"generation.json",{"commitment":code,"shared":public,"redraws":redraws,
         "key":sha(root/"private"/"key.csv.gz"),"seeds":sha(root/"private"/"seeds.json")})

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path);p.add_argument("--seeds",type=Path)
    args=p.parse_args();create(args.out,args.seeds)
