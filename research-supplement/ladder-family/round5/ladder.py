"""Build the rung-paired circuit and replay it against a vertex-coverage oracle."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter


def edges(k):
    rungs = [(2*i,2*i+1) for i in range(k)]
    rails = [(2*i+side,2*i+2+side) for i in range(k-1) for side in (0,1)]
    return rungs + rails


def netlist(k):
    graph = edges(k)
    n = 2*k+len(graph)
    gates = []
    def gate(op,a,b):
        gates.append([op,a,b])
        return n+len(gates)-1
    def outer(v,rung):
        acc = v
        for j, edge in enumerate(graph):
            if j != rung and v in edge:
                acc = gate("OR",acc,2*k+j)
        return acc
    pairs = []
    for i in range(k):
        left = outer(2*i,i)
        right = outer(2*i+1,i)
        pairs.append(gate("OR",2*k+i,gate("AND",left,right)))
    result = pairs[0]
    for pair in pairs[1:]:
        result = gate("AND",result,pair)
    return {"rungs":k, "external_vertex_or_inputs":list(range(2*k)),
            "internal_edges_in_wire_order":graph, "gates":gates, "output":result}


def verify(net):
    k = net["rungs"]
    graph = edges(k)
    n = 2*k+len(graph)
    if k not in (2,3,4) or len(net["gates"])!=7*k-5:
        raise ValueError("unexpected witness size")
    if net["external_vertex_or_inputs"]!=list(range(2*k)):
        raise ValueError("unexpected exterior input encoding")
    if [tuple(e) for e in net["internal_edges_in_wire_order"]]!=graph:
        raise ValueError("unexpected graph")
    for i,(op,a,b) in enumerate(net["gates"],n):
        if not (op in ("AND","OR") and type(a) is type(b) is int and 0<=a<i and 0<=b<i):
            raise ValueError("invalid binary gate")
    if not (type(net["output"]) is int and 0<=net["output"]<n+len(net["gates"])):
        raise ValueError("invalid output")
    full = (1<<(2*k))-1
    positive = 0
    edge_vertices = [(1<<v)|(1<<w) for v,w in graph]
    for mask in range(1<<n):
        wires = [(mask>>i)&1 for i in range(n)]
        for op,a,b in net["gates"]:
            wires.append(wires[a]&wires[b] if op=="AND" else wires[a]|wires[b])
        covered = mask&full
        for j,incident in enumerate(edge_vertices,2*k):
            if mask&(1<<j):
                covered |= incident
        expected = covered==full
        if wires[net["output"]]!=expected:
            raise ValueError(f"wrong output at mask {mask}")
        positive += expected
    return positive


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit",action="store_true")
    args=parser.parse_args()
    for k in (2,3,4):
        start=perf_counter()
        path=Path(__file__).with_name(f"ladder2x{k}.json")
        if args.emit:
            path.write_bytes((json.dumps(netlist(k),indent=2)+"\n").encode("ascii"))
        raw=path.read_bytes()
        net=json.loads(raw)
        positive=verify(net)
        n=2*k+len(edges(k))
        print(f"2x{k}: {len(net['gates'])} gates; {positive}/{1<<n} positives; "
              f"all masks verified in {perf_counter()-start:.3f}s; {sha256(raw).hexdigest()}")
