"""Relative restriction bounds for appending one rung, in the signed-wire model.

The prefix is arbitrary. Its two old boundary vertices see incoming signals A
and B. Old boundary privates, the old rung and five added bits are local.
"""
from functools import cache
from itertools import permutations

P, Q, Z, TOP, BOTTOM, U, V, R, A, B = (1 << i for i in range(10))
LOCAL = (P, Q, Z, TOP, BOTTOM, U, V, R)


def reduce_clauses(rows):
    unique = set(rows)
    return tuple(sorted(r for r in unique if not any(s != r and s & r == s for s in unique)))


START = reduce_clauses((A | P | Z | TOP, B | Q | Z | BOTTOM, U | TOP | R, V | BOTTOM | R))
OLD = {reduce_clauses((A | p | z, B | q | z)) for p, q, z in permutations(LOCAL, 3)}


@cache
def fixed(rows, bit, val):
    if val:
        return reduce_clauses(r for r in rows if not r & bit)
    return reduce_clauses(r & ~bit for r in rows)


@cache
def relative(rows):
    """None means no bound found relative to the old ladder."""
    best = 0 if rows in OLD else None
    for bit in LOCAL:
        if not any(r & bit for r in rows):
            continue
        bounds = [relative(fixed(rows, bit, value)) for value in (0, 1)]
        options = [b + 1 for b in bounds if b is not None]
        if None not in bounds:
            # At least one setting removes two gates when ≥3 inputs are essential.
            # Two successful children each contain a minor with three local inputs.
            options.append(2 + min(bounds))
        if options:
            best = max(options) if best is None else max(best, *options)
    return best


if __name__ == "__main__":
    print("Certified increment using the two-cofactor restriction rules:", relative(START))
    print("For each initial bit, lower increments after fixing it to 0 or 1:")
    for name, bit in zip(("p", "q", "z", "top", "bottom", "u", "v", "r"), LOCAL):
        print(name, [relative(fixed(START, bit, value)) for value in (0, 1)])
