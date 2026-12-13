"""Compare a serialized circuit with signed-clause SAT on all 2**32 masks.

For each fixed choice of the top 14 inputs, a Python integer holds the outcomes
for every choice of the lower 18 inputs. The oracle evaluates the signed
clauses on each of the 16 assignments, independently of the cube construction.
"""

import argparse
import itertools
import json
import time
from collections import Counter
from pathlib import Path


def low_bit_planes(low_count):
    size = 1 << low_count
    planes = []
    for bit in range(low_count):
        half = 1 << bit
        pattern = ((1 << half) - 1) << half
        period = 2 * half
        while period < size:
            pattern |= pattern << period
            period *= 2
        planes.append(pattern)
    return planes


def check_every_mask(clauses, gates, output):
    start = time.perf_counter()
    low_count = 18
    size = 1 << low_count
    ones = (1 << size) - 1
    low_planes = low_bit_planes(low_count)
    assignment_tests = []
    for assignment in itertools.product((False, True), repeat=4):
        bad_high = 0
        good_low = ones
        for bit, clause in enumerate(clauses):
            if any(assignment[abs(lit) - 1] == (lit > 0) for lit in clause):
                continue
            if bit < low_count:
                good_low &= ones ^ low_planes[bit]
            else:
                bad_high |= 1 << (bit - low_count)
        assignment_tests.append((bad_high, good_low))

    sat_count = 0
    for high in range(1 << (32 - low_count)):
        expected = 0
        for bad_high, good_low in assignment_tests:
            if high & bad_high == 0:
                expected |= good_low
        wires = low_planes + [ones if high & (1 << i) else 0 for i in range(32 - low_count)]
        for op, a, b in gates:
            if op == 'AND':
                value = wires[a] & wires[b]
            elif op == 'OR':
                value = wires[a] | wires[b]
            elif op == 'NOT':
                value = ones ^ wires[a]
            else:
                raise ValueError(op)
            wires.append(value)
        actual = wires[output]
        diff = actual ^ expected
        if diff:
            bit = (diff & -diff).bit_length() - 1
            mask = (high << low_count) | bit
            raise ValueError(f"disagreement at 0x{mask:08x}, expected {(expected >> bit) & 1}")
        sat_count += expected.bit_count()
    total = 1 << 32
    print(f"{total:,} masks, {sat_count:,} SAT, {total - sat_count:,} UNSAT, "
          f"0 disagreements, {len(gates)} gates, {time.perf_counter() - start:.1f} s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("circuit", type=Path)
    parser.add_argument("--netlist", default="candidate_56", help="netlist key in circuit.json")
    args = parser.parse_args()
    data = json.loads(args.circuit.read_text(encoding="utf-8"))
    clauses = []
    for triple in itertools.combinations((1, 2, 3, 4), 3):
        for pattern in range(8):
            clauses.append(tuple(-v if pattern & (1 << i) else v for i, v in enumerate(triple)))
    if clauses != [tuple(c) for c in data["input_clauses"]]:
        raise ValueError("Input clauses differ from the registered signed-clause order")

    circuit = data[args.netlist]
    gates = []
    for gate_id, gate in enumerate(circuit["gates"], start=32):
        op, *inputs = gate
        if op not in ("NOT", "OR", "AND") or len(inputs) != (1 if op == "NOT" else 2):
            raise ValueError(f"Illegal gate at wire {gate_id}")
        if any(type(wire) is not int or not 0 <= wire < gate_id for wire in inputs):
            raise ValueError(f"Invalid wire reference at gate {gate_id}")
        gates.append((op, inputs[0], inputs[-1]))
    if type(circuit["output"]) is not int or not 0 <= circuit["output"] < 32 + len(gates):
        raise ValueError("Invalid output wire")
    print(dict(Counter(gate[0] for gate in gates)))
    check_every_mask(clauses, gates, circuit["output"])


if __name__ == "__main__":
    main()
