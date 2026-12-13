"""Enumerate two neutral gate insertions on fixed coverage DAGs."""
from collections import defaultdict
from functools import cache
from hashlib import sha256
from itertools import combinations
import argparse
import json
from pathlib import Path
from time import perf_counter


def insertions(gates, output, fresh_input, new_gate, shared):
    """Literals are signed one-based wire numbers. The graph stays topological."""
    uses = defaultdict(list)
    for i, (_, _, a, b) in enumerate(gates):
        uses[abs(a)].append((i, 2))
        uses[abs(b)].append((i, 3))
    uses[abs(output)].append((len(gates), 0))
    for wire, positions in uses.items():
        for mask in range(1, 1 << len(positions)):
            selected = [p for j, p in enumerate(positions) if (mask >> j) & 1]
            rewired, out = gates.copy(), output
            for i, idx in selected:
                if i == len(gates):
                    out = new_gate if out > 0 else -new_gate
                else:
                    row = list(rewired[i])
                    row[idx] = new_gate if row[idx] > 0 else -new_gate
                    rewired[i] = tuple(row)
            # b=0 and v=1 are neutral. Either phase gives the identity on wire.
            choices = (("OR", fresh_input), ("AND", -fresh_input)) if shared else (
                ("AND", fresh_input), ("OR", -fresh_input))
            earliest = selected[0][0]
            for op, lit in choices:
                new = rewired[:earliest] + [(new_gate, op, wire, lit)] + rewired[earliest:]
                yield new, out, (wire, mask, op, lit)


class BDD:
    def __init__(self, order):
        self.nodes = [(len(order), 0, 0), (len(order), 1, 1)]
        self.inputs = {x: self.intern(i, 0, 1) for i, x in enumerate(order)}

    @cache
    def intern(self, var, lo, hi):
        if lo == hi:
            return lo
        self.nodes.append((var, lo, hi))
        return len(self.nodes) - 1

    @cache
    def neg(self, node):
        if node <= 1:
            return 1 - node
        var, lo, hi = self.nodes[node]
        return self.intern(var, self.neg(lo), self.neg(hi))

    @cache
    def op(self, kind, a, b):
        if a == b:
            return a
        if a > b:
            return self.op(kind, b, a)
        if a <= 1:
            return (b if a else 0) if kind == "AND" else (1 if a else b)
        v = min(self.nodes[a][0], self.nodes[b][0])
        a0, a1 = self.nodes[a][1:] if self.nodes[a][0] == v else (a, a)
        b0, b1 = self.nodes[b][1:] if self.nodes[b][0] == v else (b, b)
        return self.intern(v, self.op(kind, a0, b0), self.op(kind, a1, b1))


def oracle(terms, b, v, attach, vertices, edges, op):
    covered = op("OR", terms[b], terms[v])
    for x in range(vertices):
        clause = terms[1 + x]
        for j, e in enumerate(edges):
            if x in e:
                clause = op("OR", clause, terms[1 + vertices + j])
        if x == attach:
            clause = op("OR", clause, terms[b])
        covered = op("AND", covered, clause)
    return covered


def samples(vertices, edges):
    # Nearly covered old instances, including the cases where only the new
    # edge can rescue the attachment vertex. Check both new inputs throughout.
    n = vertices + len(edges)
    ext = (1 << vertices) - 1
    old = {0, (1 << n) - 1, ((1 << len(edges)) - 1) << vertices}
    missing_sets = [()] + [(i,) for i in range(vertices)] + list(edges)
    for missing in missing_sets:
        base = ext ^ sum(1 << i for i in missing)
        incident = [vertices + j for j, edge in enumerate(edges) if any(v in edge for v in missing)]
        for r in (0, 1, 2):
            for active in combinations(incident, r):
                old.add(base | sum(1 << j for j in active))
    return sorted(a | (uv << n) for a in old for uv in range(4))


def run(name, vertices, edges, net, out, corners, digest=None, mask_sets=None):
    start = perf_counter()
    n = vertices + len(edges)
    gates = [(n + j + 1, op, a + 1, d + 1) for j, (op, a, d) in enumerate(net)]
    b, v = n + len(gates) + 1, n + len(gates) + 2
    g1, g2 = v + 1, v + 2
    masks = samples(vertices, edges) if mask_sets is None else mask_sets[name]
    full = (1 << len(masks)) - 1
    wire_ids = list(range(1, n + 1)) + [b, v]
    sig = [0] * (g2 + 1)
    for j, raw in enumerate(wire_ids):
        sig[raw] = sum(1 << i for i, m in enumerate(masks) if m & (1 << j))
    def bit_op(op, a, d):
        return a & d if op == "AND" else a | d
    targets = defaultdict(list)
    for target in corners:
        targets[oracle(sig, b, v, target, vertices, edges, bit_op)].append(target)
    assert len(targets) == len(corners)
    if name == "path3":
        order = [1, 4, 2, 5, 3]
    else:
        k = vertices // 2
        order = []
        for j in range(k):
            order.extend((2*j+1, 2*j+2, 2*k+j+1))
            if j < k-1:
                order.extend((3*k+2*j+1, 3*k+2*j+2))
    bdd = BDD([b, v] + order)
    exact = {t: oracle(bdd.inputs, b, v, t, vertices, edges, bdd.op) for t in corners}
    stats = {}
    signatures = set()
    for tag, a, d, shared in (("b_then_v", b, v, True), ("v_then_b", v, b, False)):
        counts = dict(first=0, tested=0, concrete_survivors=0, exact={t: 0 for t in corners}, witnesses={})
        for first, o1, first_spec in insertions(gates, out + 1, a, g1, shared):
            counts["first"] += 1
            for second, o2, second_spec in insertions(first, o1, d, g2, not shared):
                counts["tested"] += 1
                for i, op, left, right in second:
                    x = sig[left] if left > 0 else full ^ sig[-left]
                    y = sig[right] if right > 0 else full ^ sig[-right]
                    sig[i] = x & y if op == "AND" else x | y
                word = sig[o2] if o2 > 0 else sig[-o2] ^ full
                signatures.add(word)
                if word not in targets:
                    continue
                counts["concrete_survivors"] += 1
                vals = dict(bdd.inputs)
                for i, op, left, right in second:
                    x = vals[left] if left > 0 else bdd.neg(vals[-left])
                    y = vals[right] if right > 0 else bdd.neg(vals[-right])
                    vals[i] = bdd.op(op, x, y)
                result = vals[o2] if o2 > 0 else bdd.neg(vals[-o2])
                for t in targets[word]:
                    if result == exact[t]:
                        counts["exact"][t] += 1
                        counts["witnesses"].setdefault(t, [first_spec, second_spec])
        stats[tag] = counts
    # Compute an explicit, shared list of counterexample assignments for all
    # rejected candidate/corner comparisons. Duplicate truth signatures carry
    # the same constraints. This greedy list need not have minimum size.
    differences = {word ^ target for word in signatures for target in targets if word != target}
    pending = differences.copy()
    selected = []
    while pending:
        small = min(pending, key=lambda x: (x.bit_count(), x))
        choices = []
        while small:
            bit = small & -small
            small ^= bit
            choices.append(bit)
        choice = max(choices, key=lambda x: sum(bool(d & x) for d in pending))
        selected.append(choice)
        pending = {d for d in pending if not d & choice}
    for choice in selected.copy():
        others = sum(selected) ^ choice
        if all(d & others for d in differences):
            selected.remove(choice)
    assert all(d & sum(selected) for d in differences)
    counterexamples = [masks[x.bit_length() - 1] for x in selected]
    return dict(name=name, old_inputs=n, old_gates=len(gates), sha256=digest, corners=corners,
                concrete_assignments=len(masks), full_domain=1 << (n+2), orders=stats,
                distinct_concrete_outputs=len(signatures), counterexample_masks=counterexamples,
                seconds=round(perf_counter()-start, 3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("netlists", nargs="+", type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--witnesses", type=Path, help="use only the listed counterexample masks")
    args = ap.parse_args()
    mask_sets = None if args.witnesses is None else {
        row["name"]: row["counterexample_masks"] for row in json.loads(args.witnesses.read_bytes())
    }
    # Match the rightmost edge in P3. The other endpoint then accepts a new
    # matched pendant using just two gates on its unmatched vertex clause.
    results = [run("path3", 3, [(0, 1), (1, 2)],
                   [("OR", 0, 3), ("OR", 1, 3), ("AND", 6, 2),
                    ("OR", 4, 7), ("AND", 5, 8)], 9, [0, 2], mask_sets=mask_sets)]
    for path in args.netlists:
        raw = path.read_bytes()
        data = json.loads(raw)
        k = data["rungs"]
        assert data["external_vertex_or_inputs"] == list(range(2*k))
        results.append(run(f"ladder{k}", 2*k, data["internal_edges_in_wire_order"], data["gates"],
                           data["output"], [0, 1, 2*k-2, 2*k-1], sha256(raw).hexdigest(),mask_sets))
    assert all(order["exact"][0] for order in results[0]["orders"].values())
    output = json.dumps(results, indent=2) + "\n"
    if args.output:
        args.output.write_bytes(output.encode("ascii"))
    print(output)
