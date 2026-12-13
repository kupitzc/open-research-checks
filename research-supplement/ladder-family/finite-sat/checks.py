"""R34. Small controls for claims about explicit SAT. Python 3.9+, standard library."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json
from math import factorial
from pathlib import Path
from random import Random
from zipfile import ZipFile

if not __debug__:
    raise SystemExit("Rerun without -O. These checks use assertions.")


def validate(n, formula):
    for c in formula:
        assert len(c) == len(set(map(abs, c))) == 3
        assert all(1 <= abs(lit) <= n for lit in c)
    assert len({tuple(sorted(c)) for c in formula}) == len(formula)


def forbidden(scope, bits):
    # A positive literal is false on zero, a negative literal on one.
    return tuple(-i if bit else i for i, bit in zip(scope, bits))


def cost(formula, x):
    return sum(not any(x[abs(lit) - 1] == (lit > 0) for lit in c) for c in formula)


def majority(n, formula):
    """Return one candidate and signed occurrence counts. No SAT verdict."""
    d = [0] * n
    for clause in formula:
        for lit in clause:
            d[abs(lit) - 1] += 1 if lit > 0 else -1
    return tuple(int(v > 0) for v in d), d


def build(n, side, reserve):
    """R30 near-threshold formulas. reserve=True uses q=(n-2)^2-1."""
    assert n >= 4 and side in ('F', 'G')
    rest = range(3, n + 1)
    high = int(side == 'F')
    out = []
    for i in (1, 2):
        for j, k in combinations(rest, 2):
            for u, v in product((0, 1), repeat=2):
                out.append(forbidden((i, j, k), (high, u, v)))
    for j in rest:
        for a, b, u in product((0, 1), repeat=3):
            bad = (a or b) if reserve and j == n else (a == b == high)
            if bad:
                out.append(forbidden((1, 2, j), (a, b, u)))
    validate(n, out)
    return out


def canonical(formula):
    return sorted(tuple(sorted(c, key=abs)) for c in formula)


def fingerprint(formula):
    rows = ''.join('%d %d %d 0\n' % c for c in canonical(formula))
    return sha256(rows.encode('ascii')).hexdigest()


def compare_archive(path, label, formula):
    with ZipFile(path) as arc:
        raw = arc.read('replay/q' + label[1:] + '_' + label[0] + '.cnf')
    header, *lines = raw.decode('ascii').splitlines()
    assert header.split() == ['p', 'cnf', '10', str(len(formula))]
    rows = [list(map(int, line.split())) for line in lines]
    assert all(c[-1] == 0 for c in rows)
    assert canonical([c[:-1] for c in rows]) == canonical(formula)


def table_two(path):
    expected = {'F63': [0, 29, 29, 64], 'G63': [63, 29, 29, 1],
                'F64': [0, 28, 28, 64], 'G64': [64, 28, 28, 0]}
    results = {}
    for q in (63, 64):
        a, b = (build(10, side, q == 63) for side in 'FG')
        assert Counter(tuple(map(abs, c)) for c in a) == Counter(tuple(map(abs, c)) for c in b)
        assert (1, 3, 4) not in a and (1, 3, 4) in b
        readouts, solutions = [], []
        for side, f in zip('FG', (a, b)):
            label = side + str(q)
            if path:
                compare_archive(path, label, f)
            counts = [cost(f, x) for x in product((0, 1), repeat=10)]
            assert counts == [v for v in expected[label] for _ in range(256)]
            readouts.append([v % q for v in counts])
            solutions.append({i for i, v in enumerate(counts) if v == 0})
            candidate, d = majority(10, f)
            results[label] = dict(clauses=len(f), canonical_sha256=fingerprint(f),
                                  cost_by_prefix=counts[::256], solutions=counts.count(0),
                                  signed_counts=d, candidate_cost=cost(f, candidate),
                                  discriminator_present=(1, 3, 4) in f)
        assert len(readouts[0]) == 1024 and readouts[0] == readouts[1]
        assert solutions[0].isdisjoint(solutions[1])
        assert [len(s) for s in solutions] == [256, 0 if q == 63 else 256]
        if q == 64:
            # Unlabeled F64 and G64 are interchanged by flipping both selectors.
            assert canonical(relabel(a, [-1, -2] + list(range(3, 11)))) == canonical(b)
    return results


def relabel(f, mapping):
    return [tuple(mapping[abs(lit)-1] * (1 if lit > 0 else -1) for lit in c) for c in f]


def transformations():
    rng = Random(3401)
    tested = {}
    for n, repeats in ((10, 64), (18, 8), (34, 8), (66, 8)):
        k = n - 2
        h = k * k
        for reserve, side in product((True, False), 'FG'):
            f = build(n, side, reserve)
            assert len(f) == 4*h - 2*k + 4*reserve
            bias = -2*h if side == 'F' else 2*h - 4*reserve
            assert majority(n, f)[1] == [bias, bias] + [0]*(n-2)
            for _ in range(repeats):
                mapping = [i * rng.choice((-1, 1)) for i in range(1, n+1)]
                rng.shuffle(mapping)
                g = relabel(f, mapping)
                rng.shuffle(g)
                candidate, d = majority(n, g)  # No mapping or label supplied.
                assert sorted(map(abs, d)) == [0]*(n-2) + [abs(bias)]*2
                assert cost(g, candidate) == int(reserve and side == 'G')
        tested[n] = dict(q=[h-1, h], formulas_checked=4*repeats,
                         sat_witnesses=3*repeats, known_unsat_with_cost_one=repeats)
    return tested


def majority_failure():
    # First four clauses force x1=1. The last five can all use x4=1.
    f = [(1, i, j) for i in (-2, 2) for j in (-3, 3)]
    f += [(-1, 4, k) for k in (-2, 2, -3, 3, 5)]
    validate(5, f)
    x, d = majority(5, f)
    assert d[0] == -1 and cost(f, x) == 1
    assert cost(f, (1, 0, 0, 1, 0)) == 0
    return dict(clauses=len(f), signed_counts=d, candidate_cost=1, witness='10010')


def parity_control(scopes):
    # Variables are graph edges. Each vertex gets a parity check on three edges.
    v = len(scopes)
    n = 3*v//2
    assert Counter(i for s in scopes for i in s) == {i: 2 for i in range(1, n+1)}
    histograms, signatures, moments = [], [], []
    for flip in (0, 1):
        f = []
        signature = []
        recovered = []
        for j, scope in enumerate(scopes):
            charge = flip if j == 0 else 0
            rows = [forbidden(scope, x) for x in product((0, 1), repeat=3)
                    if sum(x) % 2 != charge]
            signature.append(Counter(t for row in rows for length in (1, 2)
                                     for t in combinations(row, length)))
            recovered.append(1 ^ (sum(lit < 0 for lit in rows[0]) % 2))
            f.extend(rows)
        validate(n, f)
        signatures.append(signature)
        assert sum(recovered) % 2 == flip and len(f) == 4*v
        counts = [cost(f, x) for x in product((0, 1), repeat=n)]
        assert counts.count(0) == (0 if flip else 2**(n-v+1))
        histograms.append([counts.count(k) for k in range(v+1)])
        moments.append([Fraction(sum(t**k for t in counts), 2**n) for k in range(v+1)])
    assert signatures[0] == signatures[1]
    assert moments[0][:v] == moments[1][:v]
    gap = moments[0][v] - moments[1][v]
    assert gap == Fraction(factorial(v), 2**(v-1))
    return dict(scopes=scopes, variables=n, clauses=4*v, histograms=histograms,
                uniform_raw_moments=[[str(x) for x in row] for row in moments],
                first_different_order=v, normalized_gap=str(gap))


def run(archive):
    return dict(table_two=table_two(archive), signed_permutations=transformations(),
                majority_false_negative=majority_failure(),
                K4=parity_control([(1, 2, 3), (1, 4, 5), (2, 4, 6), (3, 5, 6)]),
                K33=parity_control([(1, 2, 3), (4, 5, 6), (7, 8, 9),
                                    (1, 4, 7), (2, 5, 8), (3, 6, 9)]))


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--r30', type=Path, help='Also check clause equality with the R30 zip')
    args = cli.parse_args()
    result = json.dumps(run(args.r30), indent=2, sort_keys=True) + '\n'
    reference = Path(__file__).with_name('results.json')
    if reference.exists():
        assert result == reference.read_text(encoding='utf-8'), 'Results changed'
    print(result, end='')
