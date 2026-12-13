"""Assemble all cube partitions consisting of hard-wired ladder cores and edges."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations, permutations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def edge(a, b):
    diff = a ^ b
    if diff.bit_count() != 1:
        raise ValueError("Not an edge of the four-cube")
    axis = diff.bit_length() - 1
    return 8 * (3 - axis) + ((a >> (axis + 1)) << axis) + (a & ((1 << axis) - 1))


def incident(v):
    return [edge(v, v ^ (1 << axis)) for axis in range(4)]


def mask(group):
    return sum(1 << i for i in group)


def placements():
    # The two squares share one unique cube edge. Each of the edge's other
    # three axes selects one square; two different axes make the ladder.
    shapes = defaultdict(set)
    original = (0, 1, 2, 4, 3, 5)
    for axes in permutations(range(4)):
        def move(v):
            return sum(((v >> j) & 1) << a for j, a in enumerate(axes))
        for translate in range(16):
            group = tuple(move(v) ^ translate for v in original)
            shapes[mask(group)].add(group)
    if len(shapes) != 96 or {len(labels) for labels in shapes.values()} != {4}:
        raise ValueError("Ladder embedding census failed")
    for v in range(16):
        for axis in range(4):
            w = v ^ (1 << axis)
            if v < w:
                shapes[mask((v,w))].add((v,w))
    return shapes


class Circuit:
    def __init__(self):
        self.gates = []
        self.index = {}

    def gate(self, op, *args):
        key = (op, *sorted(args))
        if key not in self.index:
            self.index[key] = 32 + len(self.gates)
            self.gates.append(list(key))
        return self.index[key]

    def fold(self, op, args):
        value, *tail = args
        for arg in tail:
            value = self.gate(op, value, arg)
        return value


def assemble(groups, core):
    dag = Circuit()
    outputs = []
    for group in groups:
        if len(group) == 2:
            a,b = group
            e = edge(a,b)
            other = [dag.fold("OR", [s for s in incident(v) if s != e]) for v in group]
            outputs.append(dag.gate("OR", e, dag.gate("AND", *other)))
        else:
            wires = [dag.fold("OR", [edge(v,v ^ (1 << axis)) for axis in range(4)
                                    if v ^ (1 << axis) not in group]) for v in group]
            wires.extend(edge(group[a],group[b]) for a,b in core["internal_edges_in_wire_order"])
            for op, *sources in core["gates"]:
                wires.append(dag.gate(op, *(wires[i] for i in sources)))
            outputs.append(wires[core["output"]])
    out = dag.gate("NOT", dag.fold("AND", outputs))
    return {"gates":dag.gates, "output":out}


def enumerate_partitions(options, todo=65535, chosen=()):
    if not todo:
        yield chosen
        return
    low = todo & -todo
    for m, labels in options[low]:
        if m & todo == m:
            for group in labels:
                yield from enumerate_partitions(options, todo ^ m, chosen + (group,))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ladder", type=Path, default=HERE/"ladder16.json")
    p.add_argument("--write", type=Path, help="write the explicit two-ladder netlist")
    args = p.parse_args()
    core = json.loads(args.ladder.read_bytes())
    opts = defaultdict(list)
    for m,labels in placements().items():
        opts[m & -m].append((m,sorted(labels)))
    physical = defaultdict(set)
    histogram = Counter()
    for groups in enumerate_partitions(opts):
        ladders = sum(len(g)==6 for g in groups)
        physical[ladders].add(tuple(mask(g) for g in groups))
        histogram[ladders,len(assemble(groups,core)["gates"])] += 1
    for k in sorted(physical):
        counts = {g:n for (l,g),n in sorted(histogram.items()) if l==k}
        print(f"{k} ladder(s): {len(physical[k])} partitions; labeled netlist sizes {counts}")
    if histogram != {(0, 56): 272, (1, 56): 4608, (2, 56): 13056}:
        raise ValueError("Unexpected distribution of assembly sizes")
    if {n: len(p) for n, p in physical.items()} != {0: 272, 1: 1152, 2: 816}:
        raise ValueError("Unexpected partition census")
    groups = [(0,1,2,4,3,5),(8,9,10,12,11,13),(6,7),(14,15)]
    net = assemble(groups, core)
    if len(net["gates"]) != 56:
        raise ValueError("Unexpected reference assembly size")
    if not args.write and net != json.loads((HERE / "cube_ladder.json").read_bytes())["candidate"]:
        raise ValueError("Rebuilt witness differs from the supplied circuit")
    if args.write:
        clauses = [[-v if (j >> i)&1 else v for i,v in enumerate(t)]
                   for t in combinations(range(1,5),3) for j in range(8)]
        args.write.write_text(json.dumps({"input_clauses":clauses, "candidate":net},indent=2)+"\n",
                              encoding="utf-8", newline="\n")
    print("Explicit two-ladder assembly:",dict(Counter(g[0] for g in net["gates"])))


if __name__ == "__main__":
    main()
