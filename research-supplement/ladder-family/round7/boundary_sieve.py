"""Boundary restrictions and first-gate sieve for protected 2-by-n ladders.

Standard-library replay: python -B boundary_sieve.py
Each vertex has a private Boolean input, in addition to its incident edges.
Gate counts in the equality sieve count binary AND/OR with free complements.
"""

from collections import Counter
from itertools import combinations, permutations, product


def check(condition, message):
    if not condition:
        raise ValueError(message)


def private(col, side):
    return ("private", col, side)


def rung(col):
    return ("rung", col)


def rail(col, side):
    return ("rail", col, side)


def ladder(n):
    """Minimal positive clauses, labeled by graph geometry."""
    result = set()
    for c in range(n):
        for side in range(2):
            clause = {private(c, side), rung(c)}
            if c:
                clause.add(rail(c - 1, side))
            if c < n - 1:
                clause.add(rail(c, side))
            result.add(frozenset(clause))
    return frozenset(result)


def support(rows):
    return frozenset().union(*rows)


def fix(rows, x, value):
    candidates = {r - {x} for r in rows if not (value and x in r)}
    return frozenset(r for r in candidates if not any(s < r for s in candidates))


def paid(rows, x, value, split=False):
    live = support(rows)
    check(x in live and len(live) >= (3 if split else 2),
          f"Cannot charge this restriction: {x}, {value}, split={split}")
    return fix(rows, x, value)


def substitute(rows, mapping):
    return frozenset(frozenset(mapping.get(x, x) for x in r) for r in rows)


def triples(n):
    """One-rung proof's three specified zero pins, at either end and either side."""
    for end, inner in ((0, 1), (n - 1, n - 2)):
        for s in (0, 1):
            yield (rail(min(end, inner), s), private(end, 1-s), private(inner, 1-s))


def check_one(n):
    """All orders, ends, side choices and both residual branches on a complete ladder."""
    original = ladder(n)
    count = 0
    for end, inner in ((0, 1), (n-1, n-2)):
        for s in (0, 1):
            joint = min(end, inner)
            t = (rail(joint, s), private(end, 1-s), private(inner, 1-s))
            shift = int(end == 0)
            mapping = {private(i, j): private(i+shift,j) for i in range(n-1) for j in range(2)}
            mapping.update({rung(i): rung(i+shift) for i in range(n-1)})
            mapping.update({rail(i, j): rail(i+shift,j) for i in range(n-2) for j in range(2)})
            mapping[private(inner-shift, 1-s)] = rail(joint,1-s)
            wanted = substitute(ladder(n-1), mapping)
            for order in permutations(t):
                rows = original
                for x in order:
                    rows = paid(rows,x,0)
                for b in (0,1):
                    child = paid(rows, private(end,s), b, split=True)
                    check(paid(child,rung(end),1) == wanted, "One-rung leaf differs")
                    count += 1
    return count


def two_pins(n, end, side):
    step = 1 if end == 0 else -1
    mid, old = end+step, end+2*step
    return (private(old,0), private(old,1), private(mid,0), private(mid,1),
            private(end,side))


def check_two(k, end, side):
    n = k+2
    initial = ladder(n)
    step = 1 if end == 0 else -1
    mid, old = end+step, end+2*step
    first_pins = two_pins(n,end,side)
    rows = initial
    for x in first_pins:
        rows = paid(rows,x,0)
    # Pins commute as restrictions, but their gate charges need essential inputs.
    # Test this separately in every order before testing the eight shared leaves.
    for order in permutations(first_pins):
        h = initial
        for x in order:
            h = paid(h,x,0)
        check(h==rows, "Reordered two-rung prefix differs")
    shift = 2 if end == 0 else 0
    mapping = {private(i,j): private(i+shift,j) for i in range(k) for j in (0,1)}
    mapping.update({rung(i): rung(i+shift) for i in range(k)})
    mapping.update({rail(i,j): rail(i+shift,j) for i in range(k-1) for j in (0,1)})
    mapping.update({private(old-shift,j): rail(min(old,mid),j) for j in (0,1)})
    wanted = substitute(ladder(k), mapping)
    count = 0
    for b in (0,1):
        child = paid(rows,private(end,1-side),b,split=True)
        x,y = rail(min(mid,end),side^b),rail(min(mid,end),1^(side^b))
        for c in (0,1):
            grandchild = paid(child,x,c,split=True)
            first, split, last = ((rung(end), y, rung(mid)) if c == 0
                                  else (rung(mid), rung(end), y))
            grandchild = paid(grandchild,first,1-c)
            for d in (0,1):
                leaf = paid(paid(grandchild,split,d,split=True),last,1)
                check(leaf == wanted, "Two-rung leaf differs")
                count += 1
    return count


def structural(n, use_two_rung=False):
    rows = ladder(n)
    live = sorted(support(rows))
    rigid = set().union(*triples(n))
    if use_two_rung:
        check(n >= 3, "Two-rung improvement needs an untouched rung")
        for end, side in product((0,n-1),(0,1)):
            rigid.update(two_pins(n,end,side))
    after = {(x,b): support(fix(rows,x,b)) for x in live for b in (0,1)}
    counts = Counter()
    survivors = []
    # A signed binary AND/OR up to its output sign is specified by its two
    # distinct arguments and the independently chosen controlling bits.
    for x,y in combinations(live,2):
        for a,b in product((0,1),repeat=2):
            if any(u in rigid and (c != 1 or u in after[v,d])
                   for u,v,c,d in ((x,y,a,b),(y,x,b,a))):
                continue
            survivors.append((x,y,a,b))
            if x in rigid or y in rigid:
                special,other = (x,y) if x in rigid else (y,x)
                check(special[0] == "private" and other[0] != "private"
                      and (a,b) == (1,1)
                      and any(special in r and other in r for r in rows),
                      "Unexpected rigid first gate")
                counts["private OR incident selector"] += 1
            else:
                counts["two unrestricted inputs"] += 1
    return survivors, counts


def followup_controls():
    # Exact 3-input truth tables; f=t OR (x AND y). At t=0 its size is 1,
    # at t=1 it is 0, while the original needs 2 (all three inputs essential).
    # The first gate uses x,y and survives the tight pin only.
    x,y,t = (sum(((i >> j) & 1) << i for i in range(8)) for j in range(3))
    g = x & y
    f = t | g
    def ev(table, assignment):
        return table >> assignment & 1
    check(all(any(ev(f,i) != ev(f,i^(1<<j)) for i in range(8)) for j in range(3)),
          "Control function lost an input")
    check(all(ev(f,i)==ev(g,i) for i in range(4)) and
          all(ev(f,i)==1 for i in range(4,8)), "Unexpected control cofactors")
    # A distinct endpoint of a first gate is also necessary when propagating.
    # Pinning x=1 removes g and leaves the 1-gate t OR y: the loss is exactly 1.
    check(all(ev(f,i)==ev(t|y,i) for i in range(8) if i&1),
          "Unexpected overlapping-operand cofactor")


if __name__ == "__main__":
    one = sum(check_one(n) for n in range(2,11))
    two = sum(check_two(k, end, side) for k in range(1,11)
              for end, side in product((0,k+1),(0,1)))
    survivors, census = structural(6)
    check(census == {"two unrestricted inputs":480,"private OR incident selector":12}
          and len(survivors)==492, "Structural sieve mismatch")
    strengthened, combined = structural(6, use_two_rung=True)
    check(combined == {"two unrestricted inputs":264,"private OR incident selector":24}
          and len(strengthened)==288 and set(strengthened) <= set(survivors),
          "Combined one-/two-rung structural sieve mismatch")
    followup_controls()
    print(f"{one} one-rung leaf checks; {two} two-rung leaf checks.")
    print(f"F(6) structural first-gate cases: {dict(census)}; 492 of 1512.")
    print(f"F(6) after two-rung equality constraints: {dict(combined)}; 288 of 1512.")
    print("Tight-pin continuation and its two negative controls passed.")
