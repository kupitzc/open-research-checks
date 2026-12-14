"""Targets (affine nuclei) of (q+1)-point sets in AG(2,p), p prime.

A target of S is a point x not in S such that every one of the p+1 lines through x meets S,
hence exactly once (the p+1 lines through x partition the plane minus x, and |S| = p+1).

brute(p):      full distribution N_t over all (p+1)-subsets (feasible for p <= 5).
exists(p, t):  decide whether some S has exactly t targets, by exact cover:
               fix a t-set T of required targets containing (0,0) and (1,0) (AGL(2,p) is
               2-transitive on points), find every S of size p+1 that meets each line through
               each point of T exactly once, and record the true target count of each S.
"""
import itertools
import sys
from collections import Counter


def slope(a, b, p):
    """Index of the line through a and b within a's pencil: 0..p-1 for slopes, p for vertical."""
    dx, dy = (b[0] - a[0]) % p, (b[1] - a[1]) % p
    if dx == 0:
        return p
    return dy * pow(dx, p - 2, p) % p


def targets(S, p, pts):
    Sset = set(S)
    out = 0
    for x in pts:
        if x in Sset:
            continue
        if len({slope(x, s, p) for s in S}) == p + 1:
            out += 1
    return out


def brute(p):
    pts = [(a, b) for a in range(p) for b in range(p)]
    return Counter(targets(S, p, pts) for S in itertools.combinations(pts, p + 1))


def exact_covers(T, p, pts):
    """All (p+1)-sets S, disjoint from T, meeting every line through every point of T exactly once."""
    k = len(T)
    full = (1 << (k * (p + 1))) - 1
    Tset = set(T)
    cand = []
    for c in pts:
        if c in Tset:
            continue
        m = 0
        for i, x in enumerate(T):
            m |= 1 << (i * (p + 1) + slope(x, c, p))
        cand.append((c, m))
    by_bit = {b: [cm for cm in cand if cm[1] >> b & 1] for b in range(k * (p + 1))}
    sols = []

    def rec(covered, chosen):
        if covered == full:
            sols.append(tuple(chosen))
            return
        best, best_opts = None, None
        for b in range(k * (p + 1)):
            if covered >> b & 1:
                continue
            opts = [cm for cm in by_bit[b] if not (cm[1] & covered)]
            if best_opts is None or len(opts) < len(best_opts):
                best, best_opts = b, opts
                if not opts:
                    return
        for c, m in best_opts:
            chosen.append(c)
            rec(covered | m, chosen)
            chosen.pop()

    rec(0, [])
    return sols


def exists(p, t):
    pts = [(a, b) for a in range(p) for b in range(p)]
    rest = [q for q in pts if q not in ((0, 0), (1, 0))]
    seen_t = Counter()
    instances = 0
    for extra in itertools.combinations(rest, t - 2):
        T = ((0, 0), (1, 0)) + extra
        instances += 1
        for S in exact_covers(T, p, pts):
            seen_t[targets(S, p, pts)] += 1
    return instances, seen_t


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "brute":
        p = int(sys.argv[2])
        print(f"p={p} brute N_t:", dict(sorted(brute(p).items())))
    else:
        p, t = int(sys.argv[2]), int(sys.argv[3])
        n, seen = exists(p, t)
        print(f"p={p} require>={t} targets: {n} target sets; solutions by true target count: {dict(sorted(seen.items()))}")
        print(f"exactly {t} targets possible: {seen.get(t, 0) > 0}")
