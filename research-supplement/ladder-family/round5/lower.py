"""Signed first-gate elimination on reduced, relabelled ladder cofactors."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from time import perf_counter

import ladder


def bits(word):
    while word:
        bit=word & -word
        yield bit.bit_length()-1
        word ^= bit


@lru_cache(maxsize=32000)
def canonical_info(cols):
    """Canonize clause vertices; columns are the 1- or 2-vertex input incidences."""
    if not cols:
        return (),()
    n=max(cols).bit_length()
    singles=[0]*n
    adj=[0]*n
    for col in cols:
        endpoints=list(bits(col))
        if len(endpoints)==1:
            singles[endpoints[0]]+=1
        else:
            x,y=endpoints
            assert not adj[x]&(1<<y)
            adj[x]|=1<<y
            adj[y]|=1<<x
    def visit(groups):
        while True:
            refined=[]
            masks=[sum(1<<i for i in group) for group in groups]
            for group in groups:
                buckets={}
                for v in group:
                    key=tuple((adj[v]&mask).bit_count() for mask in masks)
                    buckets.setdefault(key,[]).append(v)
                refined.extend(buckets[key] for key in sorted(buckets))
            if len(refined)==len(groups):
                break
            groups=refined
        part=next((i for i,g in enumerate(groups) if len(g)>1),None)
        if part is None:
            order={g[0]:i for i,g in enumerate(groups)}
            result=tuple(sorted(sum(1<<order[v] for v in bits(c)) for c in cols))
            return result,tuple(order[v] for v in range(n))
        group=groups[part]
        reps=[]
        for v in group:
            if not any((adj[v] & ~(1<<w))==(adj[w] & ~(1<<v)) for w in reps):
                reps.append(v)
        return min(visit(groups[:part]+[[v],[w for w in group if w!=v]]+groups[part+1:])
                   for v in reps)
    initial={}
    for i in range(n):
        initial.setdefault((singles[i],adj[i].bit_count()),[]).append(i)
    return visit([initial[key] for key in sorted(initial)])


def canonical(cols):
    return canonical_info(cols)[0]


def clauses(cols):
    if not cols:
        return ()
    result=[0]*max(cols).bit_length()
    for i,col in enumerate(cols):
        for vertex in bits(col):
            result[vertex]|=1<<i
    return tuple(result)


def reduced(raw):
    """Return canonical function and support in its parent's variable numbering."""
    keep=[]
    for c in sorted(set(raw),key=lambda w:(w.bit_count(),w)):
        if not c:
            return (),0
        if not any((c&d)==d for d in keep):
            keep.append(c)
    support=0
    for c in keep:
        support|=c
    col=tuple(sorted(sum(1<<j for j,c in enumerate(keep) if c&(1<<i))
                     for i in bits(support)))
    return canonical(col),support


def path4(cols):
    adj=[sum(1<<j for j,c in enumerate(cols) if i!=j and a&c) for i,a in enumerate(cols)]
    for b,c in combinations(range(len(cols)),2):
        if not adj[b]&(1<<c):
            continue
        left=adj[b]&~(adj[c]|(1<<c))
        right=adj[c]&~(adj[b]|(1<<b))
        if any(right & ~adj[a] for a in bits(left)):
            return True
    return False


def children(cols):
    cs=clauses(cols)
    out=[]
    copies={}
    for i,col in enumerate(cols):
        if col in copies:
            j=copies[col]
            # Exchange identical columns to recover actual parental support labels.
            def swap(mask):
                return mask^((1<<i)|(1<<j)) if ((mask>>i)^(mask>>j))&1 else mask
            out.append(tuple((child,swap(s)) for child,s in out[j]))
        else:
            copies[col]=i
            bit=1<<i
            out.append((reduced(c&~bit for c in cs),
                        reduced(c for c in cs if not c&bit)))
    return out


def first_cases(cols,branches):
    lower=[(bound(a[0]),bound(b[0])) for a,b in branches]
    for x,y in combinations(range(len(cols)),2):
        for cx,cy in product(range(2),repeat=2):
            dx=1+((branches[y][cy][1]>>x)&1)
            dy=1+((branches[x][cx][1]>>y)&1)
            costs=(lower[x][cx]+dx+1,lower[x][1-cx]+dx,
                   lower[y][cy]+dy+1,lower[y][1-cy]+dy)
            yield (x,y,cx,cy),max(costs)


@lru_cache(None)
def bound(cols):
    n=len(cols)
    if n<3:
        return max(n-1,0)
    br=children(cols)
    base=n-1+path4(cols)
    for pair in br:
        small,large=sorted(bound(child) for child,_ in pair)
        base=max(base,small+2,large+1)
    worst=None
    for _,value in first_cases(cols,br):
        if value<=base:
            return base
        worst=value if worst is None else min(worst,value)
    return worst


def root(k):
    return canonical(tuple(sorted([1<<v for v in range(2*k)]+
                                  [(1<<v)|(1<<w) for v,w in ladder.edges(k)])))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("columns",type=int,nargs="*",default=[2,3,4])
    args=p.parse_args()
    for k in args.columns:
        start=perf_counter()
        cs=root(k)
        lb=bound(cs)
        histogram=Counter(value for _,value in first_cases(cs,children(cs)))
        print(f"2x{k}: signed binary lower {lb}, "
              f"first-gate bounds {dict(sorted(histogram.items()))}, "
              f"canonical states {bound.cache_info().currsize}, "
              f"{perf_counter()-start:.3f}s",flush=True)
