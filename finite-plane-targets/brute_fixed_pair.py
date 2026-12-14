"""Second, independent check: brute force over every (q+1)-set containing (0,0) and (1,0).
AGL(2,q) is 2-transitive on points, so every (q+1)-set is equivalent to one containing these two points;
the set of attained target counts is therefore exact. A point x is a target of S iff the directions from x
to the q+1 points of S are pairwise distinct, i.e. the OR of one-hot direction bits is all ones
(x in S contributes no bit, so such x can never qualify).
"""
import sys, itertools, numpy as np
from collections import Counter
q = int(sys.argv[1])
pts = [(a, b) for a in range(q) for b in range(q)]
idx = {p: i for i, p in enumerate(pts)}
def d(a, b):
    dx, dy = (b[0]-a[0]) % q, (b[1]-a[1]) % q
    if dx == 0 and dy == 0: return None
    return q if dx == 0 else dy * pow(dx, q-2, q) % q
dt = np.uint16 if q+1 > 8 else np.uint8
D = np.zeros((len(pts), len(pts)), dtype=np.uint16)
for i, a in enumerate(pts):
    for j, b in enumerate(pts):
        k = d(a, b)
        if k is not None: D[i, j] = 1 << k
full = (1 << (q+1)) - 1
base = [idx[(0, 0)], idx[(1, 0)]]
rest = [i for i in range(len(pts)) if i not in base]
cnt = Counter(); total = 0
it = itertools.combinations(rest, q-1)
CH = 500_000
while True:
    chunk = list(itertools.islice(it, CH))
    if not chunk: break
    E = np.array(chunk, dtype=np.int64)                  # N x (q-1)
    acc = np.bitwise_or(D[:, base[0]], D[:, base[1]])[None, :].repeat(len(E), 0)  # N x 49
    for c in range(E.shape[1]):
        acc |= D[:, E[:, c]].T
    t = (acc == full).sum(axis=1)
    cnt.update(Counter(t.tolist())); total += len(E)
print(f"q={q}: {total} sets containing (0,0),(1,0); attained target counts {dict(sorted(cnt.items()))}")
