"""Verify serialized ladder witnesses over their entire domain using reduced ordered BDDs."""
import json
import sys
from functools import cache
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run this verifier with Python assertions enabled.")


def check(path):
    net = json.loads(path.read_bytes())
    k = net["rungs"]
    n = 5 * k - 2
    order = []
    for col in range(k):
        order.extend((2 * col, 2 * col + 1, 2 * k + col))
        if col != k - 1:
            order.extend((3 * k + 2 * col, 3 * k + 2 * col + 1))
    assert sorted(order) == list(range(n))
    nodes = [(n, 0, 0), (n, 1, 1)]

    @cache
    def intern(var, low, high):
        if low == high:
            return low
        nodes.append((var, low, high))
        return len(nodes) - 1

    @cache
    def combine(op, a, b):
        if a == b:
            return a
        if a > b:
            return combine(op, b, a)
        if a <= 1:
            if op == "AND":
                return b if a else 0
            return 1 if a else b
        var = min(nodes[a][0], nodes[b][0])
        la, ha = nodes[a][1:] if nodes[a][0] == var else (a, a)
        lb, hb = nodes[b][1:] if nodes[b][0] == var else (b, b)
        return intern(var, combine(op, la, lb), combine(op, ha, hb))

    inputs = [intern(order.index(i), 0, 1) for i in range(n)]
    assert net["external_vertex_or_inputs"] == list(range(2 * k))
    expected_edges = [[2 * i, 2 * i + 1] for i in range(k)]
    expected_edges += [[2 * i + s, 2 * i + 2 + s] for i in range(k - 1) for s in (0, 1)]
    assert net["internal_edges_in_wire_order"] == expected_edges
    assert len(net["gates"]) == 7 * k - 5
    oracle = 1
    for v in range(2 * k):
        col, side = divmod(v, 2)
        clause = combine("OR", inputs[v], inputs[2 * k + col])
        if col:
            clause = combine("OR", clause, inputs[3 * k + 2 * (col - 1) + side])
        if col + 1 < k:
            clause = combine("OR", clause, inputs[3 * k + 2 * col + side])
        oracle = combine("AND", oracle, clause)

    def evaluate(flip=None):
        wires = inputs.copy()
        for j, (op, a, b) in enumerate(net["gates"]):
            assert op in ("AND", "OR") and type(a) is int and type(b) is int
            assert 0 <= a < len(wires) and 0 <= b < len(wires)
            if j == flip:
                op = "AND" if op == "OR" else "OR"
            wires.append(combine(op, wires[a], wires[b]))
        out = net["output"]
        assert type(out) is int and 0 <= out < len(wires)
        return wires[out]

    @cache
    def models(idx):
        if idx <= 1:
            return idx
        v, a, b = nodes[idx]
        return sum(models(i) << (nodes[i][0] - v - 1) for i in (a, b))

    assert evaluate() == oracle
    assert all(evaluate(j) != oracle for j in range(len(net["gates"])))
    valid = models(oracle) << nodes[oracle][0]
    # Independently sum over successive two-bit rail masks. With a rung,
    # both exterior bits are free; without it, only rail-covered bits are.
    ways = [1, 0, 0, 0]
    for _ in range(k):
        ways = [sum(count * (4 + (1 << (left | right).bit_count()))
                    for left, count in enumerate(ways)) for right in range(4)]
    assert valid == ways[0]
    print(f"{k} rungs, {len(net['gates'])} gates: equal on {2**n} assignments, "
          f"{valid} covered, every single gate-type flip rejected.")


if __name__ == "__main__":
    for arg in sys.argv[1:] or ["ladder2x7.json", "ladder2x8.json"]:
        check(Path(arg))
