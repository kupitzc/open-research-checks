"""Build and independently check protected-pendant and nine-rung upper circuits."""
import argparse
import json
from functools import cache
from pathlib import Path


def geometry(shape):
    omitted = {"double": {0, 16}, "pendant": {0}, "ladder": set()}[shape]
    vertices = [v for v in range(18) if v not in omitted]
    edges = [(2 * j, 2 * j + 1) for j in range(9)]
    edges += [(2 * j + s, 2 * j + 2 + s) for j in range(8) for s in (0, 1)]
    return vertices, [(a, b) for a, b in edges if a in vertices and b in vertices]


def build(shape):
    vertices, edges = geometry(shape)
    n = len(vertices) + len(edges)
    gates = []
    def gate(op, a, b):
        gates.append([op, a, b])
        return n + len(gates) - 1
    def clause(v, excluded):
        signal = vertices.index(v)
        for j, edge in enumerate(edges):
            if j != excluded and v in edge:
                signal = gate("OR", signal, len(vertices) + j)
        return signal
    pairs = []
    for v in vertices:
        if (v ^ 1) not in vertices:
            pairs.append(clause(v, -1))
    for a, b in [(2*j, 2*j+1) for j in range(9) if 2*j in vertices and 2*j+1 in vertices]:
        j = edges.index((a, b))
        pairs.append(gate("OR", len(vertices) + j, gate("AND", clause(a, j), clause(b, j))))
    out = pairs[0]
    for q in pairs[1:]:
        out = gate("AND", out, q)
    return dict(vertices=vertices, edges=edges, gates=gates, output=out)


def check(doc, shape):
    vertices, edges = geometry(shape)
    assert doc["vertices"] == vertices and list(map(tuple, doc["edges"])) == edges
    n = len(vertices) + len(edges)
    order = []
    for j in range(9):
        order += [i for i, v in enumerate(vertices) if v//2 == j]
        order += [len(vertices)+i for i,(a,_) in enumerate(edges) if a//2 == j]
    assert sorted(order) == list(range(n))
    nodes = [(n,0,0),(n,1,1)]
    @cache
    def mk(v, lo, hi):
        if lo == hi:
            return lo
        nodes.append((v,lo,hi))
        return len(nodes)-1
    @cache
    def op(name, a, b):
        if a == b:
            return a
        if a > b:
            return op(name,b,a)
        if a < 2:
            return (b if a else 0) if name == "AND" else (1 if a else b)
        v = min(nodes[a][0],nodes[b][0])
        la,ha = nodes[a][1:] if nodes[a][0] == v else (a,a)
        lb,hb = nodes[b][1:] if nodes[b][0] == v else (b,b)
        return mk(v,op(name,la,lb),op(name,ha,hb))
    inputs = [mk(order.index(i),0,1) for i in range(n)]
    target = 1
    for i, v in enumerate(vertices):
        q = inputs[i]
        for j, endpoints in enumerate(edges):
            if v in endpoints:
                q = op("OR", q,inputs[len(vertices)+j])
        target = op("AND",target,q)
    def eval_circuit(flip):
        wires = inputs.copy()
        for i,(name,a,b) in enumerate(doc["gates"]):
            assert name in ("OR","AND") and type(a) is int and type(b) is int
            assert 0 <= a < len(wires) and 0 <= b < len(wires)
            if flip == i:
                name = "AND" if name == "OR" else "OR"
            wires.append(op(name,wires[a],wires[b]))
        out = doc["output"]
        assert type(out) is int and 0 <= out < len(wires)
        return wires[out]
    @cache
    def count(idx):
        if idx < 2:
            return idx
        v,a,b = nodes[idx]
        return sum(count(q) << (nodes[q][0]-v-1) for q in (a,b))
    assert len(doc["gates"]) == {"double": 50, "pendant": 54, "ladder": 58}[shape]
    assert eval_circuit(None) == target
    assert all(eval_circuit(j) != target for j in range(len(doc["gates"])))
    print(len(doc["gates"]), "gates,", 1 << n, "assignments,", count(target) << nodes[target][0], "positives")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--emit",action="store_true")
    args=ap.parse_args()
    for flag,name in [("double","double7.json"),("pendant","pendant8.json"),("ladder","ladder9.json")]:
        f=Path(__file__).with_name(name)
        if args.emit:
            f.write_bytes((json.dumps(build(flag),indent=2)+"\n").encode("ascii"))
        check(json.loads(f.read_bytes()),flag)
