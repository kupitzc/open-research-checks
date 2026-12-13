"""Replay both ladder lower bounds and the positive circuit on every assignment."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json
import hashlib

HERE=Path(__file__).resolve().parent
# Inputs 0..5 are the exterior ORs at the six vertices. Bits 6..12 are
# selected internal edges, in this order. Vertex labels match round 3.
EDGES=((0,1),(0,2),(0,3),(1,4),(1,5),(2,4),(3,5))
F=tuple(sorted((1<<v)|sum(1<<(6+j) for j,uv in enumerate(EDGES) if v in uv)
               for v in range(6)))

def demand(c,msg):
    if not c: raise ValueError(msg)

def bits(word):
    while word:
        x=word&-word
        yield x
        word^=x

@lru_cache(None)
def vars_of(cs):
    allbits=0
    for c in cs:allbits|=c
    return tuple(bits(allbits))

def minimal(cs):
    cs=frozenset(cs)
    return tuple(sorted(c for c in cs if not any(c!=d and (c&d)==d for d in cs)))

@lru_cache(None)
def branches(cs,x):
    return minimal(c&~x for c in cs),tuple(c for c in cs if not (x&c))

@lru_cache(None)
def path_4(cs):
    vs=vars_of(cs)
    adj={v:sum(w for w in vs if w!=v and any(v&c and w&c for c in cs)) for v in vs}
    for b,c in combinations(vs,2):
        if not adj[b]&c:continue
        left=adj[b]&~(c|adj[c])
        right=adj[c]&~(b|adj[b])
        for a in bits(left):
            if right&~adj[a]: return True
    return False

@lru_cache(None)
def binary_lower(cs):
    vs=vars_of(cs)
    if len(vs)<=1:return 0
    lb=len(vs)-1+int(path_4(cs))
    for x in vs:
        m,M=sorted(binary_lower(child) for child in branches(cs,x))
        lb=max(lb,M+1,m+2 if len(vs)>=3 else 0)
    return lb

@lru_cache(None)
def prove_pos(cs,target):
    """Prove B_pos(cs)>=target; failure is inconclusive."""
    if binary_lower(cs)>=target:return True
    vs=vars_of(cs)
    if len(vs)<3:return False
    for x,y in combinations(vs,2):
        for control in (0,1): # AND, OR
            if best_restriction(cs,x,y,control,target) is None:return False
    return True

def best_restriction(cs,x,y,control,target):
    """Return an input, its fixed value, and the guaranteed gates eliminated."""
    for a,b in ((x,y),(y,x)):
        # When b=control the first gate is constant. Continued dependence on a
        # proves that a has another direct consumer in the candidate circuit.
        fanout=1+int(a in vars_of(branches(cs,b)[control]))
        for value in (control,1-control):
            eliminated=fanout+int(value==control)
            child=branches(cs,a)[value]
            if prove_pos(child,target-eliminated):
                return a.bit_length()-1,value,eliminated
    return None

def reference_net():
    # Disjoint edges (0,1),(2,4),(3,5): each pair shares its rung.
    gates=[]
    def gate(op,*args):
        out=13+len(gates)
        gates.append([op,*args])
        return out
    def covers(v,shared):
        incident=[v]+[6+j for j,pair in enumerate(EDGES) if v in pair and j!=shared]
        out=incident[0]
        for x in incident[1:]:out=gate("OR",out,x)
        return out
    pairs=[]
    for j in (0,5,6):
        v,w=EDGES[j]
        pairs.append(gate("OR",6+j,gate("AND",covers(v,j),covers(w,j))))
    out=gate("AND",gate("AND",pairs[0],pairs[1]),pairs[2])
    return {"external_vertex_or_inputs":list(range(6)),
            "internal_edges_in_wire_order":[list(p) for p in EDGES],
            "gates":gates,"output":out}

def all_inputs(net):
    expected=reference_net()
    demand(net==expected,"candidate schema or circuit differs")
    demand(len(net["gates"])==16,"wrong gate count")
    for i,(op,*args) in enumerate(net["gates"],13):
        demand(op in {"AND","OR"} and len(args)==2 and all(type(a) is int and 0<=a<i for a in args),
               "invalid gate or topology")
    positives=0
    for mask in range(8192):
        wires=[bool(mask&(1<<i)) for i in range(13)]
        for op,a,b in net["gates"]:wires.append((wires[a] and wires[b]) if op=="AND" else (wires[a] or wires[b]))
        # Independently read the explicit incidence lists as a coverage oracle.
        covered={i for i in range(6) if mask & (1<<i)}
        for j,uv in enumerate(net["internal_edges_in_wire_order"],6):
            if mask & (1<<j):covered.update(uv)
        want=len(covered)==6
        demand(want==wires[net["output"]],f"mask {mask}")
        positives+=want
    return positives

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--emit",action="store_true",help="regenerate ladder16.json")
    args=p.parse_args()
    fn=HERE/"ladder16.json"
    if args.emit:
        with fn.open("w",encoding="utf-8",newline="\n") as fp:
            json.dump(reference_net(),fp,indent=2);fp.write("\n")
    net=json.loads(fn.read_bytes())
    positives=all_inputs(net)
    demand(binary_lower(F)==15,"unexpected all-polarity binary bound")
    demand(prove_pos(F,16),"unresolved positive first-gate case")
    root_counts=Counter()
    for x,y in combinations(vars_of(F),2):
        for c in (0,1):
            root_counts[best_restriction(F,x,y,c,16)[-1]]+=1
    print(f"16-gate upper: all 8192 inputs, {positives} covered. sha256={hashlib.sha256(fn.read_bytes()).hexdigest()}")
    print(f"binary lower with free complements: {binary_lower(F)}; positive lower: 16")
    print(f"root first-gate cases by selected number eliminated: {dict(sorted(root_counts.items()))}")
    print(f"free bound states={binary_lower.cache_info().currsize} positive threshold states={prove_pos.cache_info().currsize}")
    print("PASS: exact counted circuit minimum 16 for this 13-input covered-ladder function.")

if __name__=="__main__":main()
