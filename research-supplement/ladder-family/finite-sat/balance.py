"""Finite checks for the local tables and NAE reduction in the R34 note."""
from itertools import product, combinations
from collections import Counter
import json

def flat(rows, degree):
    for coords in combinations(range(3), degree):
        counts = Counter(tuple(x[i] for i in coords) for x in rows)
        if any(2**degree * counts[x] != len(rows) for x in product(range(2), repeat=degree)):
            return False
    return True

def nae(*bits):
    return len(set(bits)) > 1

def run():
    cube = list(product((0, 1), repeat=3))
    singles, pairs = [], []
    for mask in range(256):
        rows = [x for i,x in enumerate(cube) if (mask >> i) & 1]
        if flat(rows,1):
            singles.append(mask)
        if flat(rows,2):
            pairs.append(mask)
    if pairs != [0, 105, 150, 255]:
        raise ValueError(pairs)
    for a,b,c,f in product((0,1),repeat=4):
        holds = any(nae(a,b,z) and nae(1-z,c,f) for z in (0,1))
        if holds != nae(a,b,c,f) or (f == 0 and holds != bool(a or b or c)):
            raise ValueError((a,b,c,f))
    return {"tables":256, "balanced_singletons":len(singles),
            "flat_pair_masks":pairs, "four_literal_cases":16}

if __name__ == '__main__':
    print(json.dumps(run(),sort_keys=True))
