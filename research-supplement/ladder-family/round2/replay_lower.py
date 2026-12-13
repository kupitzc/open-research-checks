"""Replay a restriction certificate for the four-variable SAT circuit lower bound."""

import argparse
import itertools
import json
from collections import Counter
from pathlib import Path


def initial_clauses():
    # Derive the 16 coverage constraints directly by evaluating signed clauses.
    signed = []
    for triple in itertools.combinations(range(1, 5), 3):
        for pattern in range(8):
            signed.append(tuple(-v if pattern & (1 << i) else v for i, v in enumerate(triple)))
    rows = []
    for assignment in itertools.product((False, True), repeat=4):
        false_at = frozenset(i for i, clause in enumerate(signed)
                             if all(assignment[abs(v) - 1] != (v > 0) for v in clause))
        rows.append(false_at)
    return frozenset(rows)


def restrict(rows, v, value):
    new = {row for row in rows if v not in row} if value else {row - {v} for row in rows}
    return frozenset(row for row in new if not any(other < row for other in new))


def live_input(v, support):
    if type(v) is not int or v not in support:
        raise ValueError(f"Certificate split or witness names an inessential input: {v!r}")


def replay(rows, node, census):
    support = frozenset().union(*rows)
    floor = max(0, len(support) - 1)
    if node is True:
        census["support leaf"] += 1
        return floor
    if not isinstance(node, list) or not node:
        raise ValueError("Invalid certificate node")
    if node[0] == "p" and len(node) == 5:
        path = node[1:]
        for v in path:
            live_input(v, support)
        if len(set(path)) != 4:
            raise ValueError("P4 witness repeats vertices")
        for i, j in itertools.combinations(range(4), 2):
            linked = any(path[i] in row and path[j] in row for row in rows)
            if linked != (j == i + 1):
                raise ValueError("Claimed induced P4 disagrees with the minimal CNF")
        census["P4 leaf"] += 1
        return floor + 1
    if node[0] == "s" and len(node) == 4:
        _, v, bit, child = node
        live_input(v, support)
        if type(bit) is not int or bit not in (0, 1) or len(support) < 2:
            raise ValueError("Invalid one-branch restriction")
        census["single restriction"] += 1
        return max(floor, 1 + replay(restrict(rows, v, bit), child, census))
    if len(node) != 3 or len(support) < 3:
        raise ValueError("Invalid two-branch restriction")
    v, zero, one = node
    live_input(v, support)
    left = replay(restrict(rows, v, 0), zero, census)
    right = replay(restrict(rows, v, 1), one, census)
    census["double restriction"] += 1
    return max(floor, 2 + min(left, right), 1 + max(left, right))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("certificate", type=Path)
    args = p.parse_args()
    tree = json.loads(args.certificate.read_text(encoding="ascii"))
    rows = initial_clauses()
    if len(rows) != 16 or any(len(row) != 4 for row in rows):
        raise ValueError("Unexpected SAT clause encoding")
    census = Counter()
    lower = replay(rows, tree, census)
    print(f"{dict(census)}")
    print(f"At least {lower} binary gates even with free inversions.")
    print(f"At least {lower + 1} total gates for the decreasing SAT output with counted NOT.")


if __name__ == "__main__":
    main()
