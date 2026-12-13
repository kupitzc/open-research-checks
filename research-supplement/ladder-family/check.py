"""Build and check the two R34 four-cube netlists. Run with Python 3.10+."""
import argparse
import hashlib
import json
import platform
from collections import Counter
from itertools import combinations
from pathlib import Path
from time import perf_counter

HERE = Path(__file__).resolve().parent
SCHEMA = "r34.four-cube.netlist.v1"
VERSION = "1.0"
HOLDOUT_TAG = "R34-four-cube-round1-holdout-v1"
INPUT_COUNT = 32


def require(condition, message):
    if not condition:
        raise ValueError(message)


def signed_clauses(n):
    """Pattern bit j specifies the unique false value of literal j."""
    clauses = []
    for triple in combinations(range(1, n + 1), 3):
        for pattern in range(8):
            clauses.append([(-var if (pattern >> j) & 1 else var)
                            for j, var in enumerate(triple)])
    return clauses


def oracle_rows(clauses, n):
    """For each assignment, evaluate the literal OR for every possible clause."""
    rows = []
    for assignment in range(1 << n):
        violated = 0
        for i, clause in enumerate(clauses):
            def literal_value(literal):
                value = (assignment >> (abs(literal) - 1)) & 1
                return bool(value) if literal > 0 else not value
            if not any(literal_value(literal) for literal in clause):
                violated |= 1 << i
        rows.append(violated)
    return rows


def witnesses(mask, rows):
    return [a for a, violated in enumerate(rows) if not (mask & violated)]


def cube_edge(vertex, axis):
    """Drop the free axis and use the bits of the three fixed coordinates."""
    low = vertex & ((1 << axis) - 1)
    high = vertex >> (axis + 1)
    return 8 * (3 - axis) + ((high << axis) | low)


def incident(vertex):
    return [cube_edge(vertex, axis) for axis in range(4)]


class Builder:
    def __init__(self):
        self.gates = []

    def gate(self, op, *args):
        wire = INPUT_COUNT + len(self.gates)
        self.gates.append([op, *args])
        return wire

    def chain(self, op, wires):
        nodes = iter(wires)
        out = next(nodes)
        for node in nodes:
            out = self.gate(op, out, node)
        return out

    def finish(self, tests):
        output = self.gate("NOT", self.chain("AND", tests))
        return {"gates": self.gates, "output": output}


def direct():
    b = Builder()
    tests = [b.chain("OR", incident(v)) for v in range(16)]
    return b.finish(tests)


def adjacent(axis):
    b = Builder()
    tests = []
    for v in range(16):
        if (v >> axis) & 1:
            continue
        w = v ^ (1 << axis)
        shared = cube_edge(v, axis)
        a, c = (b.chain("OR", [edge for edge in incident(u) if edge != shared])
                for u in (v, w))
        tests.append(b.gate("OR", shared, b.gate("AND", a, c)))
    return b.finish(tests)


def document():
    return {
        "schema": SCHEMA,
        "variables": [1, 2, 3, 4],
        "input_clauses": signed_clauses(4),
        "encoding": "Bit i of mask selects input_clauses[i]. Positive/negative signed integers denote literals. Assignment bit j gives variable j+1.",
        "wires": "IDs 0..31 are mask input bits. gates[i] produces wire 32+i; each gate lists its operation then its input wire IDs. Output 1 means SAT.",
        "reference_64": direct(),
        "candidate_56": adjacent(0),
    }


def validate(net):
    gates, output = net["gates"], net["output"]
    require(type(gates) is list and type(output) is int, "bad netlist fields")
    require(0 <= output < INPUT_COUNT + len(gates), "invalid output wire")
    arity = {"AND": 2, "OR": 2, "NOT": 1}
    for i, gate in enumerate(gates, INPUT_COUNT):
        require(type(gate) is list and gate and gate[0] in arity, f"bad gate at {i}")
        require(len(gate) == arity[gate[0]] + 1, f"bad arity at {i}")
        require(all(type(x) is int and 0 <= x < i for x in gate[1:]),
                f"bad or non-topological operand at {i}")
    live = {output}
    for i in reversed(range(INPUT_COUNT, INPUT_COUNT + len(gates))):
        if i in live:
            live.update(gates[i - INPUT_COUNT][1:])
    require(live == set(range(INPUT_COUNT + len(gates))), "dead gate or unused input")
    return Counter(g[0] for g in gates)


def evaluate(net, mask):
    wires = [bool((mask >> i) & 1) for i in range(INPUT_COUNT)]
    for op, *args in net["gates"]:
        if op == "NOT":
            value = not wires[args[0]]
        elif op == "OR":
            value = wires[args[0]] or wires[args[1]]
        else:
            value = wires[args[0]] and wires[args[1]]
        wires.append(value)
    return wires[net["output"]]


def irredundant(cnf):
    """A clause containing a smaller clause is redundant in a conjunction."""
    return frozenset(a for a in cnf if not any(b != a and (b & a) == b for b in cnf))


def all_mask_certificate(net, oracle):
    """Expand the positive wire before output NOT to CNF over mask variables."""
    validate(net)
    gates = net["gates"]
    require(net["output"] == INPUT_COUNT + len(gates) - 1 and gates[-1][0] == "NOT",
            "certificate expects terminal negation")
    cnfs = [frozenset({1 << i}) for i in range(INPUT_COUNT)]
    for op, *args in gates[:-1]:
        require(op in {"OR", "AND"}, "certificate expects positive interior")
        left, right = (cnfs[i] for i in args)
        if op == "AND":
            combined = left | right
        else:
            combined = {a | b for a in left for b in right}
        cnfs.append(irredundant(combined))
    expected = frozenset(oracle)
    require(len(expected) == 16 and all(x.bit_count() == 4 for x in expected),
            "oracle assignment table has unexpected shape")
    require(cnfs[gates[-1][1]] == expected, "all-mask CNF certificate mismatch")


def check_three_variables():
    rows = oracle_rows(signed_clauses(3), 3)
    for mask in range(256):
        sats = witnesses(mask, rows)
        require(bool(sats) == (mask != 255), f"S3 mismatch at {mask:#04x}")
    for a in range(8):
        require(witnesses(255 ^ (1 << a), rows) == [a], "S3 pattern/witness order")


def fixed_cases(rows):
    full = (1 << 32) - 1
    cases = {0: True, full: False}
    for block in range(4):
        matching = 255 << (8 * block)
        cases[matching] = False
        for i in range(8 * block, 8 * block + 8):
            mask = matching ^ (1 << i)
            cases[mask] = True
            require(len(witnesses(mask, rows)) == 2 and not witnesses(matching, rows),
                    f"essential-input witness failed at bit {i}")
    return cases


def check_masks(nets, masks, rows):
    sat_count = 0
    for mask in masks:
        sats = witnesses(mask, rows)
        sat_count += bool(sats)
        for name, net in nets.items():
            actual = evaluate(net, mask)
            require(actual == bool(sats),
                    f"{name}: mask={mask:#010x} predicted={actual} witnesses={sats}")
    return sat_count


def search_direct_pairs():
    pairs = Counter()
    for v in range(16):
        pairs.update(combinations(sorted(incident(v)), 2))
    require(sum(pairs.values()) == 96 and len(pairs) == 96, "unexpected sharing")
    return sum(pairs.values()), len(pairs), max(pairs.values())


def negative_controls(candidate, rows):
    bad = json.loads(json.dumps(candidate))
    gate = bad["gates"][0]
    gate[1] = INPUT_COUNT
    try:
        validate(bad)
    except ValueError as exc:
        require("non-topological" in str(exc), "wrong structural rejection")
    else:
        raise ValueError("self-reference accepted")

    bad = json.loads(json.dumps(candidate))
    # Replace the output inversion by identity OR(parent,parent).
    parent = bad["gates"][-1][1]
    bad["gates"][-1] = ["OR", parent, parent]
    validate(bad)
    for mask in [0, (1 << 32) - 1]:
        sats = witnesses(mask, rows)
        predicted = evaluate(bad, mask)
        require(predicted != bool(sats), "broken polarity unexpectedly agrees")
        print(f"negative mask={mask:#010x} predicted={int(predicted)} actual={int(bool(sats))} "
              f"witness={sats[0] if sats else None} assignments_checked={len(rows)}")

    # Preserve the proof's expected gate shape but flip the inner AND to OR.
    bad = json.loads(json.dumps(candidate))
    i = next(i for i,g in enumerate(bad["gates"]) if g[0] == "AND")
    bad["gates"][i][0] = "OR"
    validate(bad)
    try:
        all_mask_certificate(bad, rows)
    except ValueError as exc:
        require("CNF certificate mismatch" in str(exc), "wrong proof rejection")
    else:
        raise ValueError("incorrect vertex-pair operation accepted")
    # Vertex zero alone remains uncovered; the weakened pair condition misses it.
    mask = ((1 << 32) - 1) ^ rows[0]
    sats = witnesses(mask, rows)
    require(sats == [0] and not evaluate(bad, mask), "missing local mutation witness")
    print(f"negative wire={INPUT_COUNT+i} AND->OR mask={mask:#010x} "
          f"predicted={int(evaluate(bad,mask))} actual={int(bool(sats))} "
          f"witness={sats[0] if sats else None}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true", help="regenerate circuit.json, then replay")
    parser.add_argument("--explain", type=lambda text: int(text, 0), metavar="MASK",
                        help="also show a SAT witness or a failed clause per assignment")
    args = parser.parse_args()
    path = HERE / "circuit.json"
    expected = document()
    if args.emit:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(expected, f, indent=2)
            f.write("\n")
    got = json.loads(path.read_text(encoding="utf-8"))
    require(got == expected, "stored circuit or encoding differs from deterministic build")
    nets = {k: got[k] for k in ("reference_64", "candidate_56")}
    print(f"checker {VERSION}; Python {platform.python_version()}")
    rows = oracle_rows(got["input_clauses"], 4)
    check_three_variables()
    cases = fixed_cases(rows)
    require(all(bool(witnesses(m, rows)) == answer for m, answer in cases.items()),
            "oracle disagrees with a labeled case")
    check_masks(nets, cases, rows)
    counts = [Counter({"OR":48,"AND":15,"NOT":1}), Counter({"OR":40,"AND":15,"NOT":1})]
    for (name, net), count in zip(nets.items(), counts):
        require(validate(net) == count, f"unexpected gate census for {name}")
        all_mask_certificate(net, rows)
        print(f"{name}: {sum(count.values())} gates {dict(count)}; CNF equals all 16 oracle rows")

    start = perf_counter()
    print("direct OR pair occurrences / distinct / maximum multiplicity:", search_direct_pairs())
    trial = adjacent(0)
    require(trial == nets["candidate_56"], "search returned different circuit")
    all_mask_certificate(trial, rows)
    print(f"axis-0 adjacent factoring: 1 matching / 8 pairs, "
          f"{len(trial['gates'])} gates; search+certificate {perf_counter()-start:.6f}s")
    negative_controls(trial, rows)
    held = [int.from_bytes(hashlib.sha256(f"{HOLDOUT_TAG}/{i}".encode("ascii")).digest()[:4],
                           "big") for i in range(256)]
    require(len(set(held)) == len(held) and not set(held).intersection(cases),
            "holdout duplicate or boundary overlap")
    sat = check_masks(nets, held, rows)
    digest = hashlib.sha256(b"".join(m.to_bytes(4, "big") for m in held)).hexdigest()
    print(f"S3 256/256; S4 {len(cases)} boundary + {len(held)} holdout masks, "
          f"{sat} holdout SAT, {len(held)-sat} UNSAT; disagreements=0")
    print(f"holdout SHA-256={digest}")
    for p in [path, HERE / "check.py"]:
        data = p.read_bytes().replace(b"\r\n", b"\n")
        print(f"{p.name} SHA-256 (LF)={hashlib.sha256(data).hexdigest()}")
    if args.explain is not None:
        mask = args.explain
        require(0 <= mask < (1 << 32), "mask must fit an unsigned 32-bit word")
        check_masks(nets, [mask], rows)
        sats = witnesses(mask, rows)
        if sats:
            print(f"mask={mask:#010x} SAT witness (assignment integer)={sats[0]}")
        else:
            # Choose the lowest selected falsified clause at each assignment.
            refutation = [((mask & row) & -(mask & row)).bit_length() - 1 for row in rows]
            print(f"mask={mask:#010x} UNSAT falsified clause IDs for assignments 0..15: "
                  f"{refutation}")


if __name__ == "__main__":
    main()
