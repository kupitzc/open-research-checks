"""Check the stronger first-gate bound allowing free complements on every wire."""
from functools import lru_cache
from itertools import combinations, product
from collections import Counter
import check_ladder as ck

@lru_cache(None)
def prove(cs,needed):
    if ck.binary_lower(cs)>=needed:return True
    vs=ck.vars_of(cs)
    if len(vs)<3:return False
    return all(witness(cs,x,y,cx,cy,needed) is not None
               for x,y in combinations(vs,2) for cx,cy in product((0,1),repeat=2))

def witness(cs,x,y,cx,cy,needed):
    for a,b,ca,cb in ((x,y,cx,cy),(y,x,cy,cx)):
        fanout=1+int(a in ck.vars_of(ck.branches(cs,b)[cb]))
        for va in (ca,1-ca):
            removed=fanout+int(ca==va)
            child=ck.branches(cs,a)[va]
            if prove(child,needed-removed):return a.bit_length()-1,va,removed
    return None

def main():
    F=ck.F
    answer=prove(F,16)
    counts=Counter()
    for x,y in combinations(ck.vars_of(F),2):
        for cx,cy in product((0,1),repeat=2):
            w=witness(F,x,y,cx,cy,16)
            if w is None: counts[(cx,cy,"open")]+=1
            else: counts[(cx,cy,w[-1])]+=1
    ck.demand(answer and sum(counts.values())==312 and all(key[-1]!="open" for key in counts),
              "a signed first-gate case remains open")
    print(f"16 binary gates with free signs certified: {answer}")
    print(dict(counts),f"threshold states {prove.cache_info().currsize}")
if __name__=="__main__": main()
