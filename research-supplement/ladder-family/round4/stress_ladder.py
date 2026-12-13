"""Adversarial small-domain check of the positive first-gate rule."""
from itertools import combinations
from collections import defaultdict
import check_ladder as ck


def signed_control(n,limit):
    # Exhaustively track attainable first-gate polarities modulo free output
    # complement, including nonmonotone functions and arbitrarily reused wires.
    width=1<<n
    ones=(1<<width)-1
    proj=[sum(1<<a for a in range(width) if a&(1<<i)) for i in range(n)]
    def canon(v):return min(v,v^ones)
    def restricted(f,i,value):
        return sum(((f>>((a&~(1<<i))|(value<<i)))&1)<<a for a in range(width))
    def depends(f,i):return restricted(f,i,0)!=restricted(f,i,1)
    initial=frozenset(map(canon,proj))
    names={canon(v):i for i,v in enumerate(proj)}
    dist={w:0 for w in initial|{0}}
    heads=defaultdict(set)
    layer={initial:set()}
    for depth in range(1,limit+1):
        nxt=defaultdict(set)
        for state,first in layer.items():
            for a,b in combinations(state,2):
                for av in (a,a^ones):
                    for bv in (b,b^ones):
                        v=canon(av&bv)
                        if v==0 or v in state:continue
                        if depth==1:
                            i,j=names[a],names[b]
                            ca,cb=int(av!=proj[i]),int(bv!=proj[j])
                            head={(i,j,ca,cb)} if i<j else {(j,i,cb,ca)}
                        else:head=first
                        dist.setdefault(v,depth)
                        if dist[v]==depth:heads[v].update(head)
                        if depth<limit:nxt[state|{v}].update(head)
        layer=nxt
    tests=0
    for f,d in dist.items():
        if sum(depends(f,i) for i in range(n))<3:continue
        for i,j,ci,cj in heads[f]:
            for a,b,ca,cb in ((i,j,ci,cj),(j,i,cj,ci)):
                fanout=1+int(depends(restricted(f,b,cb),a))
                for value in (0,1):
                    cost=dist[canon(restricted(f,a,value))]
                    if cost+fanout+int(value==ca)>d:
                        raise AssertionError(("invalid signed deletion",f,d,i,j,ci,cj,a,value))
                    tests+=1
    print(f"{n}-variable free-complement search through {limit} gates: "
          f"{len(dist)} complement classes, {tests} first-gate/branch checks passed.")


def main():
    # Enumerate all functions achieved by positive straight-line circuits with
    # four projections and at most five gates. Distinct wire sets retain all
    # possible first-gate identities. Useless constants/repeated gates can be
    # discarded from a minimum circuit.
    proj=tuple(sum(1<<a for a in range(16) if a&(1<<i)) for i in range(4))
    dist={t:0 for t in (*proj,0,(1<<16)-1)}
    firsts=defaultdict(set)
    layer={frozenset(proj):set()}
    for depth in range(1,6):
        nxt=defaultdict(set)
        for state,gates in layer.items():
            for x,y in combinations(state,2):
                for c,t in enumerate((x&y,x|y)):
                    if t in state:continue
                    heads={(min(proj.index(x),proj.index(y)),max(proj.index(x),proj.index(y)),c)} if depth==1 else gates
                    if t not in dist:dist[t]=depth
                    if dist[t]==depth:firsts[t].update(heads)
                    if depth<5:nxt[state|{t}].update(heads)
        layer=nxt
    pairs=0; tested=0
    for truth,d in dist.items():
        cnf=ck.minimal((~a)&15 for a in range(16) if not (truth&(1<<a)))
        if len(ck.vars_of(cnf))<3:continue
        tested+=1
        if ck.prove_pos(cnf,d+1):raise AssertionError(("inflated bound",truth,d))
        for x,y,c in firsts[truth]:
            # A circuit with an irrelevant first-gate input cannot attain a
            # genuine minimum: setting it to a constant discards that gate.
            if (1<<x) not in ck.vars_of(cnf) or (1<<y) not in ck.vars_of(cnf):
                raise AssertionError(("unexpected irrelevant first gate",truth,d,x,y))
            witness=ck.best_restriction(cnf,1<<x,1<<y,c,d+1)
            if witness is not None:raise AssertionError(("falsely excluded first gate",truth,d,x,y,c,witness))
            pairs+=1
    x,y,z=proj[:3]
    assert dist[(x&y)|z]==2 and dist[z]==0
    print(f"{len(dist)} monotone functions attained at depth <=5; {tested} functions with >=3 essential inputs; "
          f"{pairs} realized optimal first-gate/function combinations, all retained.")
    print("Negative control: (x AND y) OR z has only two gates available to remove when x=0.")
    signed_control(3,4)
    signed_control(4,3)


if __name__=="__main__":main()
