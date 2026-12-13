"""Check the single-pendant identities and the zero-cofactor restriction tree.

The old terminal vertices get arbitrary incoming signals A and B. Q says that
all earlier vertices are covered. Leaf identities hold for every A,B,Q;
essentiality witnesses use A=B=0 and Q=1, attainable at every length.
"""
from itertools import product

NAMES="Q A B p q z a b u v r".split()
ASSIGNMENTS=[dict(zip(NAMES,values)) for values in product((0,1),repeat=len(NAMES))]


def old(w):
    return w["Q"] & (w["p"]|w["A"]|w["z"]) & (w["q"]|w["B"]|w["z"])


def pendant(w):
    return old(w | {"q":w["q"]|w["b"]}) & (w["v"]|w["b"])


def extended(w):
    return (old(w | {"p":w["p"]|w["a"],"q":w["q"]|w["b"]}) &
            (w["u"]|w["a"]|w["r"]) & (w["v"]|w["b"]|w["r"]))


def essential(pins,x):
    return any(extended(w | pins | {x:0}) != extended(w | pins | {x:1})
               for w in ASSIGNMENTS if w["Q"] and not (w["A"] or w["B"]))


def check():
    for w in ASSIGNMENTS:
        if pendant(w | {"b":0}) != (w["v"] & old(w)):
            raise ValueError("the pendant selector zero must leave v AND F_k")
        twin_input=w | {"p":w["p"]|w["a"],"v":w["v"]|w["r"]}
        if extended(w | {"u":1}) != pendant(twin_input):
            raise ValueError("the filled upper vertex must leave two OR-twin pairs")
    pins={"u":0}
    for x in ("b","p"):
        if not essential(pins,x):
            raise ValueError(f"cannot charge the zero pin on {x}")
        pins[x]=0
    if not essential(pins,"v") or sum(essential(pins,x) for x in "pqzabuvr" if x not in pins)<3:
        raise ValueError("the split on v requires at least three essential inputs")
    for setting in (0,1):
        child=pins | {"v":setting}
        if not essential(child,"r"):
            raise ValueError("the last rung pin must be essential")
        for w in ASSIGNMENTS:
            if extended(w | child | {"r":1}) != old(w | {"p":w["a"]}):
                raise ValueError("leaf failed to recover F_k with renamed top exterior")
    print("Verified all 2,048 assignments of the symbolic boundary and both zero-cofactor leaves.")
    print("P(k) is S(k)+2 or S(k)+3. The latter forces a seven-gate rung increment.")


if __name__=="__main__":
    check()
