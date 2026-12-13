"""Verify the finite lower bound encoded by certificate.json; Python 3.9+."""
from collections import Counter
from hashlib import sha256
from itertools import combinations, product, permutations
from functools import lru_cache
import argparse
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def clauses_for_edge_cover():
    """Generate signed 3-clauses, then test each literal on each assignment."""
    signed = []
    for triple in combinations(range(4), 3):
        for forbidden in range(8):
            signed.append(tuple((var, not (forbidden >> j & 1)) for j, var in enumerate(triple)))
    cover = []
    for assignment in product((False, True), repeat=4):
        # If an input clause is false at this assignment, its selector can cover it.
        cover.append(frozenset(i for i, clause in enumerate(signed)
                               if not any(assignment[v] == sign for v, sign in clause)))
    demand(len(signed) == 32 and len(set(cover)) == 16 and all(len(c) == 4 for c in cover),
           "definition must give 32 mask inputs and 16 four-literal cover clauses")
    return frozenset(cover)


def minimize(clauses):
    clauses = frozenset(clauses)
    return frozenset(c for c in clauses if not any(d < c for d in clauses))


def restrict(clauses, variable, value):
    if value:
        return minimize(c for c in clauses if variable not in c)
    return minimize(c - {variable} for c in clauses)


def is_induced_path(clauses, vertices):
    if len(set(vertices)) != 4:
        return False
    for i, j in combinations(range(4), 2):
        adjacent = any(vertices[i] in c and vertices[j] in c for c in clauses)
        if adjacent != (j == i + 1):
            return False
    return True


@lru_cache(None)
def cheap(clauses):
    vs=frozenset().union(*clauses)
    neighbors={v:frozenset().union(*(c for c in clauses if v in c))-{v} for v in vs}
    bound=max(0,len(vs)-1)
    for b in vs:
        for c in neighbors[b]:
            for a in neighbors[b]-(neighbors[c]|{c}):
                if neighbors[c]-(neighbors[b]|{b}|neighbors[a]):
                    return bound+1
    return bound


def first_gate(clauses, needed, cert_bounds=None):
    vs=sorted(frozenset().union(*clauses))
    demand(len(vs)>=3,"first gate requires at least three essential inputs")
    children={(v,t):restrict(clauses,v,t) for v in vs for t in range(2)}
    supports={k:frozenset().union(*d) for k,d in children.items()}
    costs={k:(cert_bounds[k] if isinstance(cert_bounds,dict) else
              cert_bounds[k[1]] if cert_bounds is not None else cheap(d))
           for k,d in children.items()}
    for x,y in combinations(vs,2):
        for cx,cy in product(range(2),repeat=2):
            dx=1+int(x in supports[y,cy])
            dy=1+int(y in supports[x,cx])
            val=max(costs[x,t]+dx+int(t==cx) for t in range(2))
            val=max(val,*(costs[y,t]+dy+int(t==cy) for t in range(2)))
            demand(val>=needed,f"first gate {(x,y,cx,cy)} certifies only {val}")


def verify(node, clauses, needed, counts, depth=0):
    variables = frozenset().union(*clauses)
    n = len(variables)
    counts["max_depth"] = max(counts["max_depth"], depth)
    if node is True:
        demand(max(0,n-1) >= needed, "essential-variable leaf too weak")
        counts["input_leaves"] += 1
        return
    demand(type(node) is list and node, "malformed proof node")
    if node==["g"]:
        first_gate(clauses,needed)
        counts["first_gate_leaves"]+=1
        return
    if node[0] == "p":
        path = node[1:]
        demand(len(path) == 4 and all(type(v) is int and v in variables for v in path),
               "bad path witness")
        demand(n >= needed and is_induced_path(clauses,path), "invalid read-once exclusion")
        counts["path_leaves"] += 1
        return
    if node[0] == "s":
        demand(len(node)==4 and type(node[1]) is int and node[1] in variables
               and type(node[2]) is int and node[2] in (0,1) and n>=2,
               "invalid one-branch elimination")
        counts["single_nodes"] += 1
        verify(node[3],restrict(clauses,node[1],node[2]),needed-1,counts,depth+1)
        return
    demand(len(node)==3 and type(node[0]) is int and node[0] in variables and n>=3,
           "invalid two-branch elimination")
    counts["double_nodes"] += 1
    for value, child in enumerate(node[1:]):
        verify(child,restrict(clauses,node[0],value),needed-2,counts,depth+1)


def check_symmetry(root):
    # A selector is the set of vertices lying in its falsifying edge.
    vertices=list(product(range(2),repeat=4))
    triples=list(combinations(range(4),3))
    edges=[frozenset(v for v in vertices if all(v[d]==(pattern>>j)&1
           for j,d in enumerate(triple))) for triple in triples for pattern in range(8)]
    idx={e:i for i,e in enumerate(edges)}
    orbit=set()
    stable=[]
    for perm in permutations(range(4)):
        for mask in vertices:
            def image(v): return tuple(v[perm[j]]^mask[j] for j in range(4))
            p=[idx[frozenset(image(v) for v in e)] for e in edges]
            demand(frozenset(frozenset(p[i] for i in c) for c in root)==root,
                   "unsigned cube automorphism changed target")
            orbit.add(p[0])
            if p[0]==0:
                stable.append(p)
    demand(orbit==set(range(32)),"canonical edge is not transitive")
    return {i:min(p[i] for p in stable) for i in range(1,32)}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("tree0"); ap.add_argument("tree1")
    ap.add_argument("--bound0",type=int,default=40); ap.add_argument("--bound1",type=int,default=40)
    args=ap.parse_args()
    root=clauses_for_edge_cover()
    check_symmetry(root)
    bounds=[args.bound0,args.bound1]
    for value,file in enumerate((args.tree0,args.tree1)):
        raw=Path(file).read_bytes()
        counts=Counter()
        verify(json.loads(raw),restrict(root,0,value),bounds[value],counts)
        print(value,bounds[value],dict(counts),sha256(raw).hexdigest())
    total_binary=min(bounds)+3
    first_gate(root,total_binary,bounds)
    demand(all(root) and root,"empty and full masks do not give opposite signs")
    print(f"PASS: 384 automorphisms, 1984 signed first gates; >= {total_binary} binary + 1 NOT = {total_binary+1} counted gates.")


if __name__ == "__main__":
    main()
