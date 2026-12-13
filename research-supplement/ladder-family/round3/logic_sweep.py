"""Search for smaller four-variable SAT circuits with aigverse 0.1.8.

Usage: python logic_sweep.py OUTPUT.json [--limit N]
Optional z3-solver is needed only to price topologies with fewer than 55 AND nodes.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import random

from aigverse import algorithms as opt
from aigverse.networks import Aig


def edge(vertex, axis):
    return 8 * (3 - axis) + ((vertex >> (axis + 1)) << axis) + (vertex & ((1 << axis) - 1))


def matchings(remaining):
    if not remaining:
        yield ()
        return
    low = remaining & -remaining
    first = low.bit_length() - 1
    for axis in range(4):
        other = first ^ (1 << axis)
        if remaining & (1 << other):
            for rest in matchings(remaining ^ low ^ (1 << other)):
                yield ((first, other, axis),) + rest


def tree(gate, wires, rng):
    wires = list(wires)
    rng.shuffle(wires)
    while len(wires) > 1:
        index = rng.randrange(len(wires) - 1)
        wires[index:index + 2] = [gate(wires[index], wires[index + 1])]
    return wires[0]


def make_network(pairs, seed):
    rng = random.Random(seed)
    net = Aig()
    inputs = [net.create_pi() for _ in range(32)]
    seen, components = set(), []
    for u, v, axis in pairs:
        left, right = [tree(net.create_or, [inputs[edge(x, a)] for a in range(4) if a != axis], rng)
                       for x in (u, v)]
        components.append(net.create_or(inputs[edge(u, axis)], net.create_and(left, right)))
        seen.update((u, v))
    for v in range(16):
        if v not in seen:
            components.append(tree(net.create_or, [inputs[edge(v, a)] for a in range(4)], rng))
    net.create_po(net.create_not(tree(net.create_and, components, rng)))
    return net


def topology(net):
    def lit(s):
        return 2 * net.node_to_index(net.get_node(s)) + int(net.is_complemented(s))
    inputs = list(net.pis())
    gates = list(net.gates())
    if inputs != list(range(1, 33)) or gates != list(range(33, 33 + len(gates))):
        raise RuntimeError("Expected a cleaned, densely numbered single-output AIG")
    return tuple(tuple(sorted(lit(x) for x in net.fanins(g))) for g in gates), lit(net.po_at(0))


def costed_candidate(topo, cap):
    # Each base AND may instead be emitted as the dual OR. Consumers that need
    # the opposite phase share one explicit NOT on that source.
    import z3
    gates, output = topo
    n = 33 + len(gates)
    phase = [z3.BoolVal(False)] * 33 + [z3.Bool(f"p{i}") for i in range(33, n)]
    dual = [z3.Bool(f"dual{i}") for i in range(n)]
    s = z3.Solver()
    for g, args in enumerate(gates, 33):
        for literal in args:
            child, parity = divmod(literal, 2)
            if child == 0:
                raise ValueError("Unexpected constant in a simplified, nonconstant topology")
            s.add(z3.Implies(phase[child] != z3.Xor(phase[g], bool(parity)), dual[child]))
    child, parity = divmod(output, 2)
    s.add(z3.Implies(phase[child] != bool(parity), dual[child]))
    s.add(z3.PbLe([(bit, 1) for bit in dual], cap - len(gates)))
    status = s.check()
    if status == z3.unsat:
        return None
    if status != z3.sat:
        raise RuntimeError(f"Phase assignment incomplete: {status}")
    model = s.model()
    chosen = [z3.is_true(model.eval(x, model_completion=True)) for x in phase]
    wires = {(i, False): i - 1 for i in range(1, 33)}
    result = []

    def gate(op, *args):
        result.append([op, *args])
        return 31 + len(result)

    def select(i, need):
        if (i, need) not in wires:
            wires[i, need] = gate("NOT", wires[i, not need])
        return wires[i, need]

    for i, args in enumerate(gates, 33):
        children = [select(lit // 2, bool(lit % 2) ^ chosen[i]) for lit in args]
        wires[i, chosen[i]] = gate("OR" if chosen[i] else "AND", *children)
    out = select(child, bool(parity))
    if len(result) > cap:
        raise AssertionError("Constructed circuit exceeds requested cap")
    return {"gates": result, "output": out}


def variants(net):
    yield "start", net
    balanced = opt.balancing(net)
    yield "balance", balanced
    rewritten = opt.aig_cut_rewriting(net, cut_limit=16, allow_zero_gain=True)
    yield "rewrite", rewritten
    factored = opt.sop_refactoring(net, max_pis=8, allow_zero_gain=True)
    yield "factor", factored
    resub = opt.aig_resubstitution(net, max_pis=8, max_inserts=3)
    yield "resubstitute", resub
    combined = opt.aig_resubstitution(opt.aig_cut_rewriting(balanced, allow_zero_gain=True))
    yield "balance-rewrite-resubstitute", combined
    combined = opt.aig_cut_rewriting(opt.balancing(factored), allow_zero_gain=True)
    yield "factor-balance-rewrite", combined
    yield "resubstitute-rewrite-factor", opt.sop_refactoring(
        opt.aig_cut_rewriting(resub, allow_zero_gain=True), max_pis=8, use_reconvergence_cut=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    perfect = list(matchings(65535))
    if len(perfect) != 272:
        raise RuntimeError("Unexpected matching count")
    starts = [("perfect", m) for m in perfect]
    for j in range(160):
        rng = random.Random(914 + j)
        m = list(rng.choice(perfect))
        rng.shuffle(m)
        starts.append(("partial", m[:1 + j % 7]))
    starts.extend(("direct", ()) for _ in range(32))
    starts = starts[:args.limit]
    counts, sizes, methods = Counter(), Counter(), Counter()
    topologies, priced = set(), {}
    best, witness = 56, None
    for seed, (family, pairs) in enumerate(starts):
        counts[family] += 1
        net = make_network(pairs, 10000 + seed)
        for method, result in variants(net):
            cleaned = opt.cleanup_dangling(result)
            binary = cleaned.num_gates
            methods[method] += 1
            sizes[binary] += 1
            topo = topology(cleaned)
            topologies.add(topo)
            # Nonmonotonicity requires at least one counted inversion.
            if binary + 1 >= best:
                continue
            if topo not in priced:
                priced[topo] = costed_candidate(topo, best - 1)
            candidate = priced[topo]
            if candidate and len(candidate["gates"]) < best:
                if opt.equivalence_checking(net, cleaned) is not True:
                    raise ValueError("AIG equivalence failed")
                witness = candidate
                best = len(witness["gates"])
    report = dict(starts=counts, passes=methods, binary_gate_histogram=dict(sorted(sizes.items())),
                  distinct_serialized_topologies=len(topologies), fully_priced_topologies=len(priced),
                  best_count=best, improvement=witness)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "improvement"}), flush=True)


if __name__ == "__main__":
    main()
