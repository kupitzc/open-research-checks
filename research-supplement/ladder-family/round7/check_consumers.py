"""Check the extra cofactor identities and finite controls; standard library only."""
from itertools import permutations, product
from boundary_sieve import check, fix, ladder, paid, private, rail, rung, substitute


def normalize(rows):
    return frozenset(r for r in rows if not any(s < r for s in rows))


def check_end(k):
    old = ladder(k)
    full = ladder(k+1)
    a,b = rail(k-1,0),rail(k-1,1)
    p,q = private(k-1,0),private(k-1,1)
    u,v = private(k,0),private(k,1)
    r = rung(k)
    target = substitute(old,{q:b})
    # Place u=1 first and test all provided zero-pin orders.
    for order in permutations((a,q,v)):
        rows = fix(full,u,1)
        for x in order:
            rows = paid(rows,x,0)
        check(paid(rows,r,1)==target, "Terminal-private cofactor proof failed")
    # Turning on the terminal rung creates two OR-twin columns.
    twins = frozenset(row | ({a} if p in row else set()) |
                      ({b} if q in row else set()) for row in old)
    check(fix(full,r,1)==twins, "Terminal-rung cofactor differs")
    check(paid(paid(twins,a,0),b,0)==old, "Twin restriction differs")
    if k<2:
        return
    # After a=1 the old prefix of length k-1 survives with two port ORs.
    m = k-1
    left = ladder(k-1)
    port_top,port_bottom = private(m-1,0),private(m-1,1)
    top_in,bottom_in = rail(m-1,0),rail(m-1,1)
    left = frozenset(row | ({top_in} if port_top in row else set()) |
                     ({bottom_in} if port_bottom in row else set()) for row in left)
    rest = left | {frozenset((q,rung(m),bottom_in,b)),frozenset((v,r,b))}
    check(fix(full,a,1)==normalize(rest), "Eight-gate tail identity differs")


def controls():
    # The forced mixed-polarity two-input table cannot be made increasing by
    # choosing whether the output forwards or inverts the downstream bit.
    pairs = list(product((0,1), repeat=2))
    for invert in (0,1):
        mixed = {(u,t): (t | (1-u)) ^ invert for u,t in pairs}
        check(any(u<=w and t<=v and mixed[u,t]>mixed[w,v]
                  for u,t in pairs for w,v in pairs), "Mixed-polarity control failed")
    # Distinct direct gates for the OR twins p,a in a support-optimal circuit.
    for p,a,b,c,d,e in product((0,1),repeat=6):
        g1=b&c
        g2=d&e
        g3=p|g1
        g4=a|g2
        g5=g3|g4
        check(g5==(p|a|(b&c)|(d&e)), "Twin counterexample mismatch")
    for h in range(6):
        def val(bits):
            p,a,b,c,d,e = bits
            return p|a|(b&c)|(d&e)
        check(any(val(row)!=val(row[:h]+(1-row[h],)+row[h+1:])
                  for row in product((0,1),repeat=6)), "Counterexample variable inessential")


if __name__=="__main__":
    for length in range(1,15):
        check_end(length)
    controls()
    print("Terminal-private, terminal-rung, and cut-rail identities verified for starting lengths 1-14.")
    print("Both mixed signs violate monotonicity; six-input incomparable-twin optimum passes 64 assignments.")
