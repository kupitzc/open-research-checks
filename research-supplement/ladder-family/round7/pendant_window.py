"""Seek a third forced deletion for a single pendant at a protected ladder end.

Try all essential single-input restrictions while the entire old local window
can still occur as a minor, up to a permutation of its local wires and rows.
Two markers denote the fixed incoming rails. This search certifies lower bounds.
"""
from functools import cache
from itertools import permutations
from operator import or_
from functools import reduce

A,B=1<<32,1<<33
LOCAL=A-1


def grid(k):
    rows=[1<<v for v in range(2*k)]
    rows[0]|=A
    rows[1]|=B
    edges=[(2*j,2*j+1) for j in range(k)]+[(j,j+2) for j in range(2*k-2)]
    for i,(u,v) in enumerate(edges,2*k):
        rows[u]|=1<<i
        rows[v]|=1<<i
    return tuple(sorted(rows))


def minimal(rows):
    uniq=set(rows)
    return tuple(sorted(r for r in uniq if not any(s!=r and r&s==s for s in uniq)))


def bits(mask):
    while mask:
        x=mask&-mask
        yield x
        mask-=x


def signatures(rows):
    left=next((r for r in rows if r&A),None)
    right=next((r for r in rows if r&B),None)
    if left is None or right is None:
        return
    rest=sorted(set(rows)-{left,right})
    xs=list(bits(reduce(or_,rows)&LOCAL))
    for order in permutations(rest):
        ordered=(left,right,*order)
        yield tuple(sorted(sum(1<<i for i,r in enumerate(ordered) if r&x) for x in xs))


def test(k):
    old=grid(k)
    # Keep a stable labeling of all old wires and add one new edge b and
    # one new private v at the bottom right; old vertices keep their own bits.
    b,v=1<<(5*k-2),1<<(5*k-1)
    private=1<<(2*k-1)
    start=minimal([r|b if r&private else r for r in old]+[b|v])
    target=next(signatures(old))
    failed=-100

    @cache
    def best(rows):
        support=reduce(or_,rows,0)
        n=(support&LOCAL).bit_count()
        if (support&(A|B))!=(A|B) or len(rows)<2*k or n<5*k-2:
            return failed
        if n==5*k-2:
            return 0 if len(rows)==2*k and target in signatures(rows) else failed
        live=reduce(or_,minimal(r&LOCAL for r in rows),0)
        result=failed
        for x in bits(live):
            c0=best(minimal(r&~x for r in rows))
            c1=best(tuple(r for r in rows if not r&x))
            if max(c0,c1)>=0:
                result=max(result,1+max(c0,c1))
            if min(c0,c1)>=0:
                result=max(result,2+min(c0,c1))
        return result

    value=best(start)
    return value,best.cache_info().currsize


if __name__=="__main__":
    for length in range(1,5):
        increment,states=test(length)
        print(f"{length} old local columns, one pendant: +{increment}; {states} states")
