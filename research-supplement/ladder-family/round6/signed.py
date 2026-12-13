"""Run round five's signed search at width five, or emit/check a certificate delta."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

BASE="cofactor_certificate.json.gz"
PINS={
    BASE:"de06dbdd2afb3901e10e66fae367b0b55378a012e61140a5447be8b04d55048c",
    "lower.py":"897efc11b03adc20202bd313c6c1aace6e4bdfcde8f5493c079fc92c07b3526f",
    "ladder.py":"6a7e4125e4ae5079540847ea38052296b09de7707b4e4263b731891d91d8ea57",
    "certificate.py":"71c60fe518dd51fb9896226d47e6e49e8a7c19ea04254a59f86d43f97736ba49",
    "verify.py":"b558ede3b7c539b41a840ba97dce93a967cd24c50c18fbae53b02ad4672b1c41",
}


def loadgz(p):
    with gzip.open(p,"rt",encoding="ascii") as f:
        return json.load(f)


def proof_delta(k,known):
    import certificate
    import ladder
    import lower
    cols=sorted([1<<v for v in range(2*k)]+[(1<<v)|(1<<w) for v,w in ladder.edges(k)])
    root,perm=lower.canonical_info(tuple(cols))
    todo=[root]
    nodes={}
    while todo:
        cs=todo.pop()
        if cs in nodes or cs in known:
            continue
        target=lower.bound(cs)
        arcs=[]
        if target>max(0,len(cs)-1)+int(lower.path4(cs)):
            rows=lower.clauses(cs)
            for i,incidence in enumerate(cs):
                if i and cs[i-1]==incidence:
                    continue
                bit=1<<i
                cofs=([r&~bit for r in rows],[r for r in rows if not r&bit])
                for cofactor in cofs:
                    child,relabelling=certificate.child_info(cofactor)
                    todo.append(child)
                    arcs.append(relabelling)
        nodes[cs]=[list(cs),target,arcs]
    return {"width":k,"root_permutation":"".join(map(str,perm)),
            "nodes":[nodes[s] for s in sorted(nodes,key=lambda s:(len(s),s))]}


def add_verified(nodes,proved):
    import verify
    for arr,target,arcs in nodes:
        cols=tuple(arr)
        verify.need(cols==tuple(sorted(cols)) and all(type(c)==int and c>0 for c in cols),
                    "invalid incidences")
        verify.need(cols not in proved and type(target)==int and target>=0,"invalid node")
        verify.need(verify.node_cost(cols,arcs,proved)>=target,"insufficient proof")
        proved[cols]=target


def verify_delta(doc,proved,k):
    import verify
    verify.need(doc["width"]==k,"wrong target")
    add_verified(doc["nodes"],proved)
    pairs=[(v,w) for v in range(2*k) for w in range(v+1,2*k)
           if (v//2==w//2 or (v%2==w%2 and w-v==2))]
    rows=[frozenset([v]+[2*k+j for j,e in enumerate(pairs) if v in e]) for v in range(2*k)]
    root,_=verify.relabel(rows,doc["root_permutation"])
    verify.need(proved.get(root,0)>=7*k-5,"missing signed lower bound")
    return proved[root]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--round5",type=Path,default=Path(__file__).resolve().parent.parent/"round5")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--emit",type=Path,metavar="NEW_DELTA.json.gz")
    mode.add_argument("--check",type=Path,metavar="DELTA.json.gz")
    mode.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    for name,expected in PINS.items():
        # Normalized source line endings permit checkouts on either platform.
        data=(a.round5/name).read_bytes()
        if name.endswith(".py"):
            data=data.replace(b"\r\n",b"\n")
        if sha256(data).hexdigest()!=expected:
            raise ValueError(f"round5 dependency mismatch: {name}")
    sys.path.insert(0,str(a.round5.resolve()))
    start=perf_counter()
    if a.self_test:
        doc=proof_delta(2,{})
        print("2x2 checker control:",verify_delta(doc,{},2))
        # Test delta reuse separately from a fully self-contained test proof.
        prefix=doc["nodes"][:len(doc["nodes"])//2]
        proved={}
        add_verified(prefix,proved)
        short=proof_delta(2,proved)
        print("2x2 incremental checker control:",verify_delta(short,proved,2))
    elif a.emit:
        if a.emit.exists():
            raise FileExistsError(a.emit)
        base=loadgz(a.round5/BASE)
        known={tuple(cs):v for cs,v,_ in base["nodes"]}
        delta=proof_delta(5,known)
        delta["parent_sha256"]=PINS[BASE]
        with a.emit.open("xb") as f, gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0) as z:
            z.write(json.dumps(delta,separators=(",",":")).encode("ascii"))
        print("New proof states:",len(delta["nodes"]))
    elif a.check:
        doc=loadgz(a.check)
        if doc["parent_sha256"]!=PINS[BASE]:
            raise ValueError("wrong parent")
        proved={}
        add_verified(loadgz(a.round5/BASE)["nodes"],proved)
        print("2x5 signed lower:",verify_delta(doc,proved,5))
    else:
        import lower
        root=lower.root(5)
        target=lower.bound(root)
        counts=Counter(v for _,v in lower.first_cases(root,lower.children(root)))
        expected={30:131,31:577,32:304}
        if target!=30 or counts!=expected:
            raise ValueError(f"unmatched round5 replay: {target}, {counts}")
        print("2x5 signed lower:",target,"first-gate counts",dict(sorted(counts.items())),
              "states",lower.bound.cache_info().currsize)
    print(f"{perf_counter()-start:.3f}s")


if __name__=="__main__":
    main()
