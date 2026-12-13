"""Recompute the five-rung lower bound with the round-5 labeled threshold checker.

Only speed-up: rewrite each input as its incidence column in an ordered list
of clauses. Equal cache keys thus describe the same CNF up to renaming.
"""
from functools import lru_cache
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "round5"))
import check_labeled as labeled


@lru_cache(maxsize=400000)
def renumber(rows):
    if len(rows) <= 1:
        return tuple((1 << r.bit_count()) - 1 for r in rows)
    # Refine row classes using their lengths and the rows they intersect.
    # Ties can be broken arbitrarily. That can only miss cache hits.
    neighbors = [[j for j, s in enumerate(rows) if i != j and r & s]
                 for i, r in enumerate(rows)]
    colors = [r.bit_count() for r in rows]
    for _ in rows:
        signatures = [(c, tuple(sorted(colors[j] for j in ns))) for c, ns in zip(colors, neighbors)]
        ranks = {s: i for i, s in enumerate(sorted(set(signatures)))}
        next_colors = [ranks[s] for s in signatures]
        if len(set(next_colors)) == len(set(colors)):
            colors = next_colors
            break
        colors = next_colors
    order = sorted(range(len(rows)), key=colors.__getitem__)
    columns = {}
    for i, old in enumerate(order):
        for v in labeled.variables(rows[old]):
            columns[v] = columns.get(v, 0) | (1 << i)
    rebuilt = [0] * len(rows)
    for j, col in enumerate(sorted(columns.values())):
        for row in labeled.variables(col):
            rebuilt[row.bit_length() - 1] |= 1 << j
    return tuple(sorted(rebuilt, key=lambda c: (c.bit_count(), c)))


def main():
    original = labeled.prove
    try:
        labeled.prove = lambda rows, needed: original(renumber(rows), needed)
        for k, size in ((2, 9), (3, 16), (4, 23), (5, 30)):
            start = perf_counter()
            if not labeled.prove(labeled.ladder(k), size):
                raise ValueError(f"Threshold {size} not certified on {k} rungs")
            print(f"{k} rungs: >= {size} signed binary gates ({perf_counter()-start:.2f} s)", flush=True)
    finally:
        labeled.prove = original


if __name__ == "__main__":
    main()
