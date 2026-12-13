"""Global one- and two-bit Shannon sweeps, standard library only."""
from collections import Counter
from itertools import permutations, product
from pathlib import Path
import json
import time
from sweep import Gates, certify, edge, neighbors, signed_clauses

HERE=Path(__file__).resolve().parent
INC=[sum(1<<edge(v,w) for w in neighbors(v)) for v in range(16)]

def residual(g,one,zero,order):
    relevant={v:inc&~zero for v,inc in enumerate(INC) if not inc&one}
    if 0 in relevant.values():return 0
    if not relevant:return 1
    # Preserve the vertex IDs for pairing after removing subsumed clauses.
    keep={v:c for v,c in relevant.items() if not any(
        (c&d)==d and (d!=c or w<v) for w,d in relevant.items() if w!=v)}
    def clause(v,skip=None):
        edges=[edge(v,v^(1<<d)) for d in order]
        nodes=[2+i for i in edges if i!=skip and keep[v]&(1<<i)]
        return g.fold("OR",nodes) if nodes else 0
    covered=set()
    terms=[]
    for axis in order:
        for v in sorted(keep):
            w=v^(1<<axis)
            if w<=v or w not in keep or v in covered or w in covered:continue
            shared=edge(v,w)
            if not (keep[v]&keep[w]&(1<<shared)):continue
            terms.append(g.put("OR",2+shared,g.put("AND",clause(v,shared),clause(w,shared))))
            covered.update([v,w])
    terms.extend(clause(v) for v in sorted(keep) if v not in covered)
    return g.fold("AND",terms)

def shannons(g,x,z,o):
    return (g.put("OR",z,g.put("AND",x,o)),g.put("AND",o,g.put("OR",x,z)),
            g.put("OR",g.put("AND",g.put("NOT",x),z),g.put("AND",x,o)))

def main():
    start=time.perf_counter()
    # Every cyclic order of the axes and each reversal.
    orders=sorted({tuple((a+b*j)%4 for j in range(4)) for a in range(4) for b in (1,-1)})
    best=56; hist=Counter(); tried=Counter(); minima={1:10**9,2:10**9}; witnesses={}
    def consider(g,r,depth):
        nonlocal best
        out=g.put("NOT",r)
        size=len(g.reach[out])
        hist[size]+=1;tried[depth]+=1
        if size<minima[depth]:
            minima[depth]=size
            witnesses[depth]=g.emit(out,32)
        if size<best:
            net=g.emit(out,32)
            certify(net)
            best=size
            with (HERE/"shannon-improvement.json").open("w",encoding="utf-8",newline="\n") as f:
                json.dump({"input_clauses":signed_clauses(),"candidate":net},f,separators=(",",":"))
                f.write("\n")
    for order in orders:
        for i in range(32):
            g=Gates(32);x=1<<i
            left=residual(g,0,x,order);right=residual(g,x,0,order)
            for r in shannons(g,2+i,left,right):consider(g,r,1)
        for i,j in permutations(range(32),2):
            g=Gates(32);x,y=1<<i,1<<j
            t00=residual(g,0,x|y,order);t01=residual(g,y,x,order)
            t10=residual(g,x,y,order);t11=residual(g,x|y,0,order)
            left=shannons(g,2+j,t00,t01);right=shannons(g,2+j,t10,t11)
            for a,b in product(left,right):
                for r in shannons(g,2+i,a,b):consider(g,r,2)
    for circuit in witnesses.values():certify(circuit)
    print(f"axis orders={len(orders)}, one-bit constructions={tried[1]}, minimum={minima[1]}")
    print(f"two-bit constructions={tried[2]}, minimum={minima[2]}")
    print(f"baseline or best improvement={best}; elapsed={time.perf_counter()-start:.3f}s")
    print("all sizes and construction counts:",sorted(hist.items()))

if __name__=="__main__":main()
