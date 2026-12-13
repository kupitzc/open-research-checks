"""Diversified local cofactor search on the three near-budget cores."""
from functools import cache
from itertools import combinations, product
from collections import Counter
import time
from sweep import Gates, bits, cofactors, local_cnf, local_truth, support

MOTIFS={
    "five-star":(5,((0,1),(0,2),(0,3),(0,4))),
    "square-with-tail":(5,((0,1),(0,2),(0,4),(1,3),(2,3))),
    "six-ladder":(6,((0,1),(0,2),(0,3),(1,4),(1,5),(2,4),(3,5))),
}

def scan(k,pairs):
    n=k+len(pairs)
    g=Gates(n)
    counts=Counter()
    cnf=local_cnf(k,pairs)
    @cache
    def factored(cs):
        counts["states"]+=1
        if not cs:return (1,)
        if cs==(0,):return (0,)
        if len(cs)==1 and cs[0].bit_count()==1:return (1+cs[0].bit_length(),)
        pool=set()
        for mask in range(1,(1<<len(cs))-1,2):
            a=tuple(c for i,c in enumerate(cs) if mask>>i&1)
            b=tuple(c for i,c in enumerate(cs) if not mask>>i&1)
            for l,r in product(factored(a),factored(b)):
                pool.add(g.put("AND",l,r));counts["factor_shapes"]+=1
        common=cs[0]
        for c in cs[1:]:common &= c
        for x in bits(common):
            for rest in factored(tuple(c^x for c in cs)):
                pool.add(g.put("OR",1+x.bit_length(),rest))
                counts["factor_shapes"]+=1
        ranked=sorted(pool,key=lambda z:(len(g.reach[z]),z))
        cutoff=len(g.reach[ranked[0]])+1
        pending=[r for r in ranked[:48] if len(g.reach[r])<=cutoff]
        chosen=[pending.pop(0)]
        while pending and len(chosen)<4:
            # Prefer small and structurally distinct tied implementations.
            take=min(pending,key=lambda r:(len(g.reach[r]),max(len(g.reach[r]&g.reach[q])
                                                             for q in chosen),r))
            pending.remove(take); chosen.append(take)
        return tuple(chosen)
    best=min(factored(cnf),key=lambda z:len(g.reach[z]))
    for x in bits(support(cnf)):
        lo,hi=cofactors(cnf,x)
        wire=1+x.bit_length()
        for z,o in product(factored(lo),factored(hi)):
            ranked=[g.put("OR",z,g.put("AND",wire,o)),g.put("AND",o,g.put("OR",wire,z)),
                    g.put("OR",g.put("AND",g.put("NOT",wire),z),g.put("AND",wire,o))]
            counts["mapped_roots"]+=len(ranked)
            for r in ranked:
                if len(g.reach[r])<len(g.reach[best]):best=r
    local_truth(g,best,cnf,n)
    return len(g.reach[best]),dict(counts)

if __name__=="__main__":
    t=time.perf_counter()
    for name,args in MOTIFS.items():print(name,scan(*args))
    print(f"elapsed={time.perf_counter()-t:.3f}s")
