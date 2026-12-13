"""Verify the paired-rung 2x5 netlist against coverage on every boundary mask."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

HERE=Path(__file__).resolve().parent


def rails_and_rungs(k):
    return [(2*i,2*i+1) for i in range(k)]+[(2*i+s,2*i+2+s)
                                             for i in range(k-1) for s in (0,1)]


def netlist(k):
    edges=rails_and_rungs(k)
    n=2*k+len(edges)
    gates=[]
    def add(op,x,y):
        gates.append([op,x,y])
        return n+len(gates)-1
    paired=[]
    for j in range(k):
        ends=[]
        for v in (2*j,2*j+1):
            term=v
            for edge_id,e in enumerate(edges[k:],k):
                if v in e:
                    term=add("OR",term,2*k+edge_id)
            ends.append(term)
        paired.append(add("OR",2*k+j,add("AND",*ends)))
    out=paired[0]
    for piece in paired[1:]:
        out=add("AND",out,piece)
    return {"rungs":k,"external_vertex_or_inputs":list(range(2*k)),
            "internal_edges_in_wire_order":edges,"gates":gates,"output":out}


def check(net):
    k=net["rungs"]
    edges=rails_and_rungs(k)
    n=2*k+len(edges)
    if (net["external_vertex_or_inputs"]!=list(range(2*k)) or
        [tuple(e) for e in net["internal_edges_in_wire_order"]]!=edges):
        raise ValueError("unexpected terminal encoding")
    for i,(op,a,b) in enumerate(net["gates"],n):
        if op not in ("AND","OR") or type(a) is not int or type(b) is not int or not (0<=a<i and 0<=b<i):
            raise ValueError("invalid gate")
    if type(net["output"]) is not int or not 0<=net["output"]<n+len(net["gates"]):
        raise ValueError("invalid output")
    block_bits=min(13,n)
    block=1<<block_bits
    allbits=(1<<block)-1
    low=[]
    for j in range(block_bits):
        length=1<<j
        pattern=((1<<length)-1)<<length
        low.append(pattern*(allbits//((1<<(2*length))-1)))
    positives=0
    for prefix in range(1<<(n-block_bits)):
        inputs=low+[allbits if (prefix>>(j-block_bits))&1 else 0 for j in range(block_bits,n)]
        wire=inputs.copy()
        for op,a,b in net["gates"]:
            wire.append(wire[a]&wire[b] if op=="AND" else wire[a]|wire[b])
        # Walk the ladder directly. A rung affects both sides. Each rail
        # joins consecutive columns on one side, each exterior a single vertex.
        covered=inputs[:2*k]
        for j in range(k):
            for s in (0,1):
                covered[2*j+s]|=inputs[2*k+j]
        for j in range(k-1):
            for s in (0,1):
                rail=inputs[3*k+2*j+s]
                covered[2*j+s]|=rail
                covered[2*j+2+s]|=rail
        oracle=allbits
        for vertex in covered:
            oracle &= vertex
        mismatch=oracle^wire[net["output"]]
        if mismatch:
            raise ValueError(f"wrong on mask {prefix*block+(mismatch&-mismatch).bit_length()-1}")
        positives+=oracle.bit_count()
    return n,positives


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--emit",action="store_true")
    args=ap.parse_args()
    path=HERE/"ladder2x5.json"
    if args.emit:
        path.write_bytes((json.dumps(netlist(5),indent=2)+"\n").encode("ascii"))
    raw=path.read_bytes()
    tested=json.loads(raw)
    if tested["rungs"]!=5 or len(tested["gates"])!=30:
        raise ValueError("expected a 30-gate 2x5 witness")
    start=perf_counter()
    n,pos=check(tested)
    print(f"Verified all {1<<n} masks: {pos} covered, {len(tested['gates'])} gates, "
          f"{perf_counter()-start:.3f}s, SHA-256 {sha256(raw).hexdigest()}")
