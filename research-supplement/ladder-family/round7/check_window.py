"""Verify a saved relative restriction tree against a symbolic prefix."""
import json
import sys
from pathlib import Path
from check_extensions import end_table


def verify(record):
    width=record["width"]
    if not 2<=width<=4:
        raise ValueError("unsupported boundary size")
    wires,ones,start=end_table(width)
    prefix_zero=ones ^ (wires[-2] | wires[-1])

    def cofactor(value, bit, setting):
        x=bit.bit_length()-1
        if bit<=0 or bit!=1<<x or x>=len(wires)-2:
            raise ValueError("invalid local variable")
        if setting:
            selected=value & wires[x]
            return selected | (selected >> (1<<x))
        selected=value & (ones ^ wires[x])
        return selected | (selected << (1<<x))

    def visit(node,value):
        if "leaf" in node:
            p,q,z=(wires[x.bit_length()-1] for x in node["leaf"])
            if len(set(node["leaf"]))!=3 or value!=((p|z|wires[-2])&(q|z|wires[-1])):
                raise ValueError("leaf does not restore the old ladder")
            return 0
        x=node["x"]
        children=[cofactor(value,x,b) for b in (0,1)]
        if not (children[0]^children[1])&prefix_zero:
            raise ValueError("specified pin is inessential")
        branches=node["children"]
        if set(branches) not in ({"0"},{"1"},{"0","1"}):
            raise ValueError("invalid branch labels")
        support=sum(bool((cofactor(value,1<<i,0)^cofactor(value,1<<i,1))&prefix_zero)
                    for i in range(len(wires)-2))
        if support<len(branches)+1:
            raise ValueError("insufficient support for deletion charge")
        return len(branches)+min(visit(kid,children[int(b)]) for b,kid in branches.items())

    increment=visit(record["tree"],start)
    if increment!=record["increment"]:
        raise ValueError("claimed increment differs from replay")
    print(f"{width-1} added rungs: verified a uniform +{increment} lower bound")


if __name__=="__main__":
    for path in sys.argv[1:]:
        verify(json.loads(Path(path).read_bytes()))
