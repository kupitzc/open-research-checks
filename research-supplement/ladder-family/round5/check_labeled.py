"""Check the signed lower bound using labeled CNFs and threshold queries.

No vertex isomorphism or data from the construction or main prover is used.
In a positive CNF, variables occurring in the same clauses enter via their OR.
Fixing one of them false preserves its twin and removes at least one binary gate
from a reduced free-complement circuit. This accounts for the offset below.
"""
from functools import cache
from itertools import combinations, product
from operator import or_
from functools import reduce


def variables(mask):
    while mask:
        x = mask & -mask
        yield x
        mask -= x


def minimal(clauses):
    result = []
    for clause in sorted(set(clauses), key=lambda c: (c.bit_count(), c)):
        if all(c & clause != c for c in result):
            result.append(clause)
    return tuple(result)


@cache
def children(clauses, var):
    return (minimal(c & ~var for c in clauses),
            minimal(c for c in clauses if not c & var))


@cache
def support(clauses):
    return reduce(or_, clauses, 0)


@cache
def prove(clauses, target):
    inputs = tuple(variables(support(clauses)))
    n = len(inputs)
    if target <= max(0, n - 1):
        return True
    if n < 3:
        return False

    # Keep original variable labels throughout. Removing equivalent columns
    # only shortens an OR, so the lower bound increases by one per extra copy.
    incidences = set()
    redundant = 0
    for x in inputs:
        signature = tuple(i for i, c in enumerate(clauses) if c & x)
        if signature in incidences:
            redundant |= x
        incidences.add(signature)
    if redundant:
        reduced = minimal(c & ~redundant for c in clauses)
        return prove(reduced, target - redundant.bit_count())

    # Equality at n-1 forces a read-once formula. Its clause co-occurrence
    # graph is built by union and join. A four-vertex induced path excludes it.
    if target == n:
        neighbours = {x: support(tuple(c for c in clauses if x & c)) ^ x for x in inputs}
        for middle in inputs:
            for other in variables(neighbours[middle]):
                left = neighbours[middle] & ~(neighbours[other] | other)
                right = neighbours[other] & ~(neighbours[middle] | middle)
                if any(right & ~neighbours[a] for a in variables(left)):
                    return True

    branches = {x: children(clauses, x) for x in inputs}
    for zero, one in branches.values():
        if prove(zero, target - 1) or prove(one, target - 1):
            return True
        if prove(zero, target - 2) and prove(one, target - 2):
            return True

    def witness(x, y, cx, cy):
        surviving = support(branches[y][cy])
        direct = 2 if surviving & x else 1
        return (prove(branches[x][cx], target - direct - 1)
                or prove(branches[x][1 - cx], target - direct))

    for x, y in combinations(inputs, 2):
        for cx, cy in product(range(2), repeat=2):
            if not (witness(x, y, cx, cy) or witness(y, x, cy, cx)):
                return False
    return True


def ladder(columns):
    # Top rail, bottom rail, then rungs; one private input per vertex.
    clauses = [1 << i for i in range(2 * columns)]
    edges = [(i, i+1) for i in range(2*columns - 1) if i != columns-1]
    edges.extend((i, i+columns) for i in range(columns))
    for j, (a, b) in enumerate(edges, 2 * columns):
        clauses[a] |= 1 << j
        clauses[b] |= 1 << j
    return minimal(clauses)


if __name__ == "__main__":
    for k, size in ((2, 9), (3, 16), (4, 23)):
        formula = ladder(k)
        if not prove(formula, size):
            raise ValueError(f"failed to certify {size} on 2x{k}")
        print(f"2x{k}: signed binary lower bound {size}", flush=True)
