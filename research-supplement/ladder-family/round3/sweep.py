"""Finite constructive search for the S4 mask; Python 3.10+, standard library only."""
from collections import Counter
from functools import cache
from itertools import combinations, permutations
from pathlib import Path
import hashlib
import json
import time
import argparse

HERE=Path(__file__).resolve().parent
N=16
ALL=(1<<N)-1

def neighbors(v): return [v^(1<<axis) for axis in range(4)]
def edge(v,w):
    axis=(v^w).bit_length()-1
    return 8*(3-axis)+((v>>(axis+1))<<axis)+(v&((1<<axis)-1))

def bits(mask):
    while mask:
        b=mask & -mask
        yield b
        mask ^= b

def minimize(clauses):
    terms=set(clauses)
    return tuple(sorted(c for c in terms if not any(d!=c and d&c==d for d in terms)))

def support(clauses):
    result=0
    for c in clauses: result|=c
    return result

def cofactors(clauses,x):
    return minimize(c&~x for c in clauses),minimize(c for c in clauses if not c&x)

class Gates:
    """Hash-consed DAG with constant folding; IDs 0/1 are constants."""
    def __init__(self,inputs):
        self.defs=[("CONST",0),("CONST",1)]+[("IN",i) for i in range(inputs)]
        self.reach=[frozenset() for _ in self.defs]
        self.cache={}
    def put(self,op,a,b=None):
        if op=="NOT":
            if a in (0,1): return 1-a
            if self.defs[a][0]=="NOT": return self.defs[a][1]
            key=(op,a)
        else:
            a,b=sorted([a,b])
            if a==b: return a
            if a<=1:
                return (a if a==0 else b) if op=="AND" else (b if a==0 else a)
            key=(op,a,b)
        if key not in self.cache:
            i=len(self.defs)
            self.defs.append(key)
            reach=self.reach[a].union({i})
            if b is not None: reach=reach.union(self.reach[b])
            self.reach.append(reach)
            self.cache[key]=i
        return self.cache[key]
    def fold(self,op,wires):
        values=iter(wires)
        out=next(values)
        for v in values: out=self.put(op,out,v)
        return out
    def emit(self,output,n):
        remap={i+2:i for i in range(n)}
        gates=[]
        for i in sorted(self.reach[output]):
            op,*args=self.defs[i]
            remap[i]=n+len(gates)
            gates.append([op,*(remap[j] for j in args)])
        return {"gates":gates,"output":remap[output]}

def layout(vertices):
    # Degree is an isomorphism invariant. Label only within degree classes.
    deg={v:sum(w in vertices for w in neighbors(v)) for v in vertices}
    order=sorted(deg.values(),reverse=True)
    best=None
    for perm in permutations(vertices):
        if any(deg[v]!=order[i] for i,v in enumerate(perm)):continue
        edges=tuple((i,j) for i,j in combinations(range(len(perm)),2)
                    if (perm[i]^perm[j]).bit_count()==1)
        if best is None or edges<best[0]: best=(edges,perm)
    return best

def is_connected(vertices):
    seen={vertices[0]}
    for _ in vertices:
        seen|={w for v in tuple(seen) for w in neighbors(v) if w in vertices}
    return len(seen)==len(vertices)

def local_cnf(k,pairs):
    # Terminal i<k is OR of i's external edges. Other terminals are internal edges.
    clauses=[1<<i if sum(i in p for p in pairs)<4 else 0 for i in range(k)]
    for h,(a,b) in enumerate(pairs,k):
        clauses[a]|=1<<h
        clauses[b]|=1<<h
    return tuple(sorted(clauses))

def local_search(k,pairs):
    g=Gates(k+len(pairs))
    counts=Counter()
    @cache
    def best(cnf):
        counts["states"]+=1
        if not cnf: return 1
        if cnf==(0,): return 0
        if len(cnf)==1 and cnf[0].bit_count()==1: return 1+(cnf[0]).bit_length()
        options=[]
        def offer(family,node):
            counts[family]+=1
            options.append(node)
        # Each unordered proper bipartition, including all singleton partitions.
        for mask in range(1,1<<len(cnf),2):
            if mask==(1<<len(cnf))-1: continue
            a=tuple(c for i,c in enumerate(cnf) if mask>>i&1)
            b=tuple(c for i,c in enumerate(cnf) if not mask>>i&1)
            offer("and_partition",g.put("AND",best(a),best(b)))
        for x in bits(support(cnf)):
            p=1+x.bit_length()
            lo,hi=cofactors(cnf,x)
            z,o=best(lo),best(hi)
            # Monotone Shannon identities as well as the ordinary signed mux.
            offer("or_shannon",g.put("OR",z,g.put("AND",p,o)))
            offer("and_shannon",g.put("AND",o,g.put("OR",p,z)))
            offer("signed_mux",g.put("OR",g.put("AND",g.put("NOT",p),z),g.put("AND",p,o)))
        return min(options,key=lambda node:(len(g.reach[node]),node))
    result=best(local_cnf(k,pairs))
    return g,result,dict(counts)

def p4(clauses,vars_):
    nbs={x:support(c for c in clauses if c&x)&~x for x in vars_}
    for b in vars_:
        for c in bits(nbs[b]):
            if c<=b:continue
            ends=nbs[c]&~(b|nbs[b])
            for a in bits(nbs[b]&~(c|nbs[c])):
                if ends&~nbs[a]:return True
    return False

def lower_check(cnf):
    # Same free-negation gate-elimination rules as R34 round 2. Exact for
    # these local motifs when their certified lower matches a found circuit.
    @cache
    def bound(cs):
        variables=list(bits(support(cs)))
        n=len(variables)
        if n<=1: return 0
        val=n-1+int(p4(cs,variables))
        for x in variables:
            lo,hi=sorted(bound(child) for child in cofactors(cs,x))
            val=max(val,hi+1)
            if n>=3: val=max(val,lo+2)
        return val
    return bound(cnf)

def local_truth(g,out,cnf,n):
    ones=(1<<(1<<n))-1
    inputs=[sum(1<<v for v in range(1<<n) if v>>i&1) for i in range(n)]
    values={0:0,1:ones,**{2+i:t for i,t in enumerate(inputs)}}
    for j in sorted(g.reach[out]):
        op,*args=g.defs[j]
        a=values[args[0]]
        values[j]=ones^a if op=="NOT" else (
            a & values[args[1]] if op=="AND" else a | values[args[1]])
    expected=sum(1<<v for v in range(1<<n) if all(v&clause for clause in cnf))
    if values[out]!=expected: raise ValueError("local truth-table mismatch")

def tile_wire(mask,groups,motifs,g):
    key,perm,cost=groups[mask]
    k,pairs=key
    local,out,_=motifs[key]
    bind={0:0,1:1}
    for i,v in enumerate(perm):
        external=[2+edge(v,w) for w in neighbors(v) if w not in perm]
        bind[2+i]=g.fold("OR",external) if external else 0
    for i,(a,b) in enumerate(pairs,k): bind[2+i]=2+edge(perm[a],perm[b])
    for i in sorted(local.reach[out]):
        op,*args=local.defs[i]
        bind[i]=g.put(op,*(bind[a] for a in args))
    return bind[out]

def tile_net(partition,groups,motifs):
    g=Gates(32)
    outputs=[tile_wire(mask,groups,motifs,g) for mask in partition]
    out=g.put("NOT",g.fold("AND",outputs))
    return g.emit(out,32)

def signed_clauses():
    return [[-v if (j>>i)&1 else v for i,v in enumerate(triple)]
            for triple in combinations(range(1,5),3) for j in range(8)]

def certify(net):
    # Compare against independent literal evaluation using a common reduced
    # ordered BDD. Arbitrary internal NOT gates are supported.
    unique={}; nodes=[(),()]
    def make(v,l,r):
        if l==r:return l
        key=(v,l,r)
        if key not in unique: unique[key]=len(nodes);nodes.append(key)
        return unique[key]
    @cache
    def apply(op,a,b):
        if a in (0,1) and b in (0,1):
            return a&b if op=="AND" else a|b if op=="OR" else a^b
        v=min(nodes[i][0] for i in (a,b) if i>=2)
        al,ar=nodes[a][1:] if a>=2 and nodes[a][0]==v else (a,a)
        bl,br=nodes[b][1:] if b>=2 and nodes[b][0]==v else (b,b)
        return make(v,apply(op,al,bl),apply(op,ar,br))
    # A geometry-local variable order avoids wide all-axis intermediate levels.
    order=sorted(range(32),key=lambda i: min(v for v in range(16) if i in [edge(v,w) for w in neighbors(v)]))
    inputs=[make(order.index(i),0,1) for i in range(32)]
    wires=list(inputs)
    for op,*args in net["gates"]:
        if op not in {"AND","OR","NOT"} or len(args)!=(1 if op=="NOT" else 2) or any(
                type(a) is not int or not 0<=a<len(wires) for a in args):
            raise ValueError("invalid circuit")
        a=wires[args[0]]
        val=apply("XOR",a,1) if op=="NOT" else apply(op,a,wires[args[1]])
        wires.append(val)
    clauses=signed_clauses()
    oracle=0
    for v in range(16):
        surviving=1
        for i,clause in enumerate(clauses):
            if not any(bool((v>>(abs(lit)-1))&1)==(lit>0) for lit in clause):
                surviving=apply("AND",surviving,apply("XOR",inputs[i],1))
        oracle=apply("OR",oracle,surviving)
    output=net["output"]
    if type(output) is not int or not 0<=output<len(wires):
        raise ValueError("invalid output wire")
    if oracle!=wires[output]: raise ValueError("all-mask mismatch")
    return len(nodes)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--max-group",type=int,choices=(4,5,6),default=5)
    parser.add_argument("--check",type=Path,help="verify a serialized upper-bound candidate and exit")
    args=parser.parse_args()
    if args.check:
        saved=json.loads(args.check.read_text(encoding="utf-8"))
        if saved["input_clauses"]!=signed_clauses():raise ValueError("wrong signed input order")
        net=saved["candidate"]
        nodes=certify(net)
        print(f"All masks certified. BDD arena={nodes}; gate census={dict(Counter(g[0] for g in net['gates']))}")
        return
    start=time.perf_counter()
    groups={}; motifs={}; summary={}
    for n in range(1,args.max_group+1):
        for group in combinations(range(16),n):
            if not is_connected(group):continue
            pairs,perm=layout(group);key=(n,pairs)
            if key not in motifs:
                g,out,stats=local_search(*key)
                cnf=local_cnf(*key)
                local_truth(g,out,cnf,n+len(pairs))
                low=lower_check(cnf)
                if low>len(g.reach[out]): raise ValueError("local bounds crossed")
                motifs[key]=(g,out,stats)
                summary[key]={"placements":0,"terminals":support(cnf).bit_count(),"binary_lower":low,
                              "gates":len(g.reach[out]),"counts":stats}
            summary[key]["placements"]+=1
            exterior=sum(max(0,3-sum(i in pair for pair in pairs)) for i in range(n))
            # Each local external-OR terminal combines 4-degree(v) inputs.
            groups[sum(1<<v for v in group)]=(key,perm,exterior+summary[key]["gates"])
    print("local motif counts:")
    for key,data in summary.items():
        print(key,data,flush=True)
    by_first={v:[mask for mask in groups if mask & -mask==1<<v] for v in range(16)}
    @cache
    def solve(todo):
        if not todo:return 0,1,1,()
        best=1000; all_count=0; best_count=0; winner=()
        low=(todo&-todo).bit_length()-1
        for mask in by_first[low]:
            if mask & todo !=mask:continue
            rest,total,ways,tiles=solve(todo^mask)
            all_count+=total
            value=rest+groups[mask][2]+1
            if value<best:
                best,best_count,winner=value,ways,(mask,*tiles)
            elif value==best: best_count+=ways
        return best,all_count,best_count,winner
    cost,total,ties,tiles=solve(ALL)
    # Sum of (tile gates + 1) counts one AND per extra tile and output NOT.
    net=tile_net(tiles,groups,motifs)
    bdd=certify(net)
    print(f"tilesets={total} minimum additive size={cost} ties={ties} "
          f"candidate={len(net['gates'])} BDD arena={bdd}",flush=True)
    # Enumerate cross-tile CSE where it is possible. A common gate requires
    # two disjoint placements which use exactly the same global gate ID.
    pooled=Gates(32)
    owners={}
    for mask in groups:
        wire=tile_wire(mask,groups,motifs,pooled)
        for gate in pooled.reach[wire]:
            owners.setdefault(gate,[]).append(mask)
    shared={gate for gate,owners_ in owners.items() if any(
            not (a&b) for a,b in combinations(owners_,2))}
    print(f"nontrivial gates reusable across disjoint tile placements: {len(shared)}",flush=True)
    if shared:
        # Track only overlapping gate IDs. Each fresh AND at the final join
        # and the final NOT are charged in the additive tile cost.
        indices={gate:1<<i for i,gate in enumerate(sorted(shared))}
        reuse={mask:sum(indices[g] for g in pooled.reach[tile_wire(mask,groups,motifs,pooled)]
                        if g in indices) for mask in groups}
        chosen=[]
        best_cost=cost
        checked=0
        def enumerate_tiles(todo,seen,current):
            nonlocal checked,best_cost,net
            if not todo:
                checked+=1
                if current<best_cost:
                    candidate=tile_net(chosen,groups,motifs)
                    certify(candidate)
                    net=candidate
                    best_cost=current
                return
            low=(todo&-todo).bit_length()-1
            for mask in by_first[low]:
                if mask&todo!=mask:continue
                chosen.append(mask)
                enumerate_tiles(todo^mask,seen|reuse[mask],
                                current+groups[mask][2]+1-(seen&reuse[mask]).bit_count())
                chosen.pop()
        enumerate_tiles(ALL,0,0)
        if checked!=total:raise ValueError("population mismatch")
        print(f"cross-tile CSE: checked={checked}, best={best_cost}")
    def matching(todo, chosen=()):
        if not todo:
            yield chosen
            return
        v=(todo & -todo).bit_length()-1
        for w in neighbors(v):
            if todo & (1<<w):
                mask=(1<<v)|(1<<w)
                yield from matching(todo^mask,chosen+(mask,))
    match_hist=Counter()
    for m in matching(ALL):
        cand=tile_net(m,groups,motifs)
        match_hist[len(cand['gates'])]+=1
        if len(cand['gates'])<len(net['gates']):
            certify(cand); net=cand
    print("all perfect matchings, emitted gate counts:",sorted(match_hist.items()))
    name="upper.json"
    with (HERE/name).open("w",encoding="utf-8",newline="\n") as f:
        json.dump({"input_clauses":signed_clauses(),"candidate":net},f,separators=(",",":"))
        f.write("\n")
    print(f"best verified={len(net['gates'])} sha256={hashlib.sha256((HERE/name).read_bytes()).hexdigest()} "
          f"elapsed={time.perf_counter()-start:.3f}s")

if __name__=="__main__":main()
