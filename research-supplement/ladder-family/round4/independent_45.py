"""Independently replay the cofactor premises of the 45-total-gate argument.

Run with python -B independent_45.py
"""
from collections import Counter
from functools import cache
from itertools import combinations, permutations, product
from pathlib import Path
import json


def members(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def bit_union(seq):
    value = 0
    for item in seq:
        value |= item
    return value


@cache
def residual(zero, one):
    assert not zero & one
    candidates = {star & ~zero for star in STARS if not star & one}
    return tuple(sorted(c for c in candidates if not any(d != c and d & c == d for d in candidates)))


def adjacency(rows):
    variables = tuple(members(bit_union(rows)))
    return {x: bit_union(c for c in rows if c & x) ^ x for x in variables}


def cheap(rows):
    adj = adjacency(rows)
    for x, y in combinations(adj, 2):
        if not (adj[x] & y):
            continue
        left = adj[x] & ~(adj[y] | y)
        right = adj[y] & ~(adj[x] | x)
        if any(right & ~adj[a] for a in members(left)):
            return len(adj)
    return max(0, len(adj) - 1)


def first_gate(zero, one, supplied=None):
    rows = residual(zero, one)
    vs = tuple(members(bit_union(rows)))
    assert len(vs) >= 3
    fields = {}
    for v in vs:
        for b in (0, 1):
            child = residual(zero, one | v) if b else residual(zero | v, one)
            score = cheap(child) if supplied is None else supplied[v, b]
            fields[v, b] = (bit_union(child), score)
    hist = Counter()
    for x, y in combinations(vs, 2):
        for a, b in product((0, 1), repeat=2):
            branch_requirements = []
            for u, v, stop, other in [(x, y, a, b), (y, x, b, a)]:
                consumers = 1 + bool(fields[v, other][0] & u)
                for value in (0, 1):
                    branch_requirements.append(fields[u, value][1] + consumers + (value == stop))
            hist[max(branch_requirements)] += 1
    return hist


def replay(tree, zero, one):
    rows = residual(zero, one)
    live = bit_union(rows)
    n = live.bit_count()
    if tree is True:
        return max(0, n - 1)
    if tree == ["g"]:
        return min(first_gate(zero, one))
    if tree[0] == "p":
        path = [1 << t for t in tree[1:]]
        assert len(path) == len(set(path)) == 4 and all(live & v for v in path)
        edges = {(i, j) for i, j in combinations(range(4), 2)
                 if any(r & path[i] and r & path[j] for r in rows)}
        assert edges == {(0, 1), (1, 2), (2, 3)}
        return n
    if tree[0] == "s":
        _, i, bit, child = tree
        v = 1 << i
        assert n >= 2 and live & v and bit in (0, 1)
        return 1 + (replay(child, zero, one | v) if bit else replay(child, zero | v, one))
    i, t0, t1 = tree
    v = 1 << i
    assert n >= 3 and live & v
    a = replay(t0, zero | v, one)
    b = replay(t1, zero, one | v)
    return min(max(1 + a, 2 + b), max(2 + a, 1 + b))


def read(path):
    return json.loads(path.read_text(encoding="ascii"))


if __name__ == "__main__":
    certificate = read(Path(__file__).with_name("certificate45.json"))
    # Reconstruct input order by the three fixed coordinates of each cube edge.
    edges = []
    for fixed in combinations(range(4), 3):
        omitted = next(i for i in range(4) if i not in fixed)
        for pattern in range(8):
            low = sum(((pattern >> j) & 1) << i for j, i in enumerate(fixed))
            edges.append((low, low ^ (1 << omitted)))
    STARS = tuple(sum(1 << e for e, endpoints in enumerate(edges) if v in endpoints) for v in range(16))
    assert len(set(edges)) == 32 and all(c.bit_count() == 4 for c in STARS)

    edge_to_id = {tuple(sorted(e)): i for i, e in enumerate(edges)}
    orbit = {i: set() for i in range(1, 32)}
    first_orbit = set()
    for perm in permutations(range(4)):
        permuted = [sum(((v >> i) & 1) << j for j, i in enumerate(perm)) for v in range(16)]
        for shift in range(16):
            image = [edge_to_id[tuple(sorted((permuted[u] ^ shift, permuted[v] ^ shift)))] for u, v in edges]
            assert len(set(image)) == 32
            assert {sum(1 << image[i] for i in range(32) if s >> i & 1) for s in STARS} == set(STARS)
            first_orbit.add(image[0])
            if image[0] == 0:
                for i in orbit:
                    orbit[i].add(image[i])
    assert len(first_orbit) == 32
    reps = {min(orbit[i]) for i in orbit}
    assert reps == {1, 3, 7, 8, 9, 11}
    second = {}
    for rep in sorted(reps):
        for value in (0, 1):
            v = 1 << rep
            tree = certificate["double"][f"{rep},{value}"]
            second[rep, value] = replay(tree, 1 | (0 if value else v), v if value else 0)
    assert all(b >= 38 for b in second.values())
    pair_bounds = {(1 << i, v): second[min(orbit[i]), v] for i in orbit for v in (0, 1)}
    absent = first_gate(1, 0, pair_bounds)
    present = replay(certificate["one"], 0, 1)
    assert sum(absent.values()) == 1860 and min(absent) >= 41 and present >= 40
    print("Two-edge cofactor certificates:", sorted(second.items()))
    print("Edge-absent cofactor first-gate cases:", dict(absent))
    print("Edge-present cofactor lower bound:", present)
