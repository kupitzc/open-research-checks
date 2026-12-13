"""Read the proof DAG with sets; no graph canonicalizer or proof search is used."""
import gzip
from itertools import combinations,product
import json
from pathlib import Path
from time import perf_counter


def need(condition,message):
    if not condition:
        raise ValueError(message)


def minimal(rows):
    unique=list(dict.fromkeys(rows))
    return [r for r in unique if not any(s<r for s in unique)]


def decode(columns):
    return [frozenset(i for i,c in enumerate(columns) if c&(1<<row))
            for row in range(max(columns,default=0).bit_length())]


def relabel(rows,witness):
    if not rows or frozenset() in rows:
        need(witness=="","constant witness")
        return (),frozenset()
    permutation=tuple(map(int,witness))
    need(sorted(permutation)==list(range(len(rows))),"bad clause permutation")
    live=frozenset().union(*rows)
    columns=tuple(sorted(sum(1<<p for p,r in zip(permutation,rows) if i in r) for i in live))
    return columns,live


def cheap(rows,n):
    base=max(0,n-1)
    adj=[frozenset().union(*(r for r in rows if i in r))-{i} for i in range(n)]
    for x in range(n):
        for y in adj[x]:
            left=adj[x]-(adj[y]|{y})
            right=adj[y]-(adj[x]|{x})
            if any(right-adj[a] for a in left):
                return base+1
    return base


def node_cost(cols,arcs,proved):
    rows=decode(cols)
    need(rows==minimal(rows),"input clauses must form a prime antichain")
    n=len(cols)
    base=cheap(rows,n)
    if not arcs:
        return base
    kinds=sorted(set(cols))
    need(len(arcs)==2*len(kinds),"missing or surplus cofactor witnesses")
    ordering={kind:arcs[2*j:2*j+2] for j,kind in enumerate(kinds)}
    bounds={}
    supports={}
    for i,col in enumerate(cols):
        reduced=[minimal([r-{i} for r in rows]),minimal([r for r in rows if i not in r])]
        for v in (0,1):
            child,live=relabel(reduced[v],ordering[col][v])
            need(len(child)<n and child in proved,"cofactor not yet proved")
            bounds[i,v]=proved[child]
            supports[i,v]=live
        if n>=2:
            base=max(base,1+max(bounds[i,0],bounds[i,1]))
        if n>=3:
            base=max(base,2+min(bounds[i,0],bounds[i,1]))
    if n<3:
        return base
    first=[]
    for x,y in combinations(range(n),2):
        for cx,cy in product((0,1),repeat=2):
            terms=[]
            for a,b,ca,cb in ((x,y,cx,cy),(y,x,cy,cx)):
                fanout=1+int(a in supports[b,cb])
                for va in (0,1):
                    terms.append(bounds[a,va]+fanout+int(va==ca))
            first.append(max(terms))
    return max(base,min(first))


def main():
    start=perf_counter()
    source=Path(__file__).with_name("cofactor_certificate.json.gz")
    doc=json.loads(gzip.decompress(source.read_bytes()))
    proved={}
    root_arcs={}
    checked_cases=0
    for arr,target,arcs in doc["nodes"]:
        cols=tuple(arr)
        need(cols==tuple(sorted(cols)) and all(type(c)==int and c>0 for c in cols),
             "bad incidence codes")
        need(cols not in proved and type(target)==int and target>=0,"bad node")
        need(node_cost(cols,arcs,proved)>=target,f"invalid bound {target} on {cols}")
        proved[cols]=target
        if len(cols)==18:
            root_arcs[cols]=arcs
        if arcs:
            checked_cases+=2*len(cols)*(len(cols)-1)
    for k,expected in ((2,9),(3,16),(4,23)):
        # Independently construct each vertex's terminal set from a two-row grid.
        adjacent=[(r,c) for r in range(2*k) for c in range(r+1,2*k)
                  if (r//2==c//2 or (r%2==c%2 and c-r==2))]
        rows=[frozenset([v]+[2*k+j for j,e in enumerate(adjacent) if v in e])
              for v in range(2*k)]
        root,_=relabel(rows,doc["roots"][str(k)])
        need(proved[root]>=expected,"root threshold unavailable")
        print(f"2x{k}: verified >= {expected} binary gates with free complements")
        if k==4:
            perm=list(map(int,doc["roots"][str(k)]))
            witnesses=root_arcs[root]
            rows=decode(root)
            for name,endpoints in (("end exterior",(0,)),("interior exterior",(2,)),
                                   ("end rung",(0,1)),("interior rung",(2,3)),
                                   ("end rail",(0,2)),("central rail",(2,4))):
                col=sum(1<<perm[v] for v in endpoints)
                index=root.index(col)
                reduced=(minimal([r-{index} for r in rows]),minimal([r for r in rows if index not in r]))
                child=[relabel(s,witnesses[2*index+t])[0] for t,s in enumerate(reduced)]
                print(f"  {name}: {proved[child[0]]}, {proved[child[1]]} (fix 0,1)")
    print(f"{len(proved)} nodes, {checked_cases} signed first-gate cases in expanded nodes, "
          f"{perf_counter()-start:.3f}s")


if __name__=="__main__":
    main()
