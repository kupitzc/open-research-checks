"""Replay the two cofactor bounds used to exclude a 44-gate S4 circuit."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import verify44 as v

HERE=Path(__file__).resolve().parent


def main():
    data=(HERE/"certificate45.json").read_bytes()
    cert=json.loads(data)
    root=v.clauses_for_edge_cover()
    orbits=v.check_symmetry(root)
    reps=sorted(set(orbits.values()))
    v.demand(reps==[1,3,7,8,9,11],"unexpected set of pair orbits")
    zero=v.restrict(root,0,0)
    counts=Counter()
    for rep,value in product(reps,range(2)):
        cofactor=v.restrict(zero,rep,value)
        v.verify(cert["double"][f"{rep},{value}"],cofactor,38,counts)
    pair_bounds={(i,t):38 for i in orbits for t in range(2)}
    v.first_gate(zero,41,pair_bounds)
    print("Edge 0 absent: >=41 signed binary gates; 12 certified pair orbits, 1860 signed first gates.")
    v.verify(cert["one"],v.restrict(root,0,1),40,counts)
    print("Edge 0 present: >=40 signed binary gates.")
    v.first_gate(root,43,[41,40])
    print("Cube: >=43 binary gates with free edge complements; 384 automorphisms, 1984 first gates.")
    vs=frozenset().union(*root)
    for i,t in product(vs,range(2)):
        v.demand(frozenset().union(*v.restrict(root,i,t))==vs-{i},"lost reuse premise")
    for x,y,z in product(range(2),repeat=3):
        g=x|y
        v.demand((x|g)==g and (x&g)==x,"absorption failed")
        g=x&y
        v.demand((x|g)==x and (x&g)==g,"absorption failed")
        v.demand(((x|y)&(x|z))==(x|(y&z)),"AND diamond replacement failed")
        v.demand(((x|y)|(x|z))==(x|(y|z)),"OR diamond replacement failed")
    v.demand(41+3>=44 and 40+4>=44,"positive lower bound arithmetic")
    v.demand(all(root) and root,"cover endpoint test failed")
    print("Together with the gate-counting and one-NOT lemmas in PROOF45.md: >=45 counted gates.")
    print("Proof tree nodes:",dict(counts))
    print("Certificate SHA-256:",sha256(data).hexdigest())

if __name__=="__main__":
    main()
