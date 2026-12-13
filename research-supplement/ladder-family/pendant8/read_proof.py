"""Check a ladder threshold certificate with arbitrary-precision integer masks.

Usage: python read_proof.py proof37.json.gz --width 6 --lower 37
Reads only the supplied gzip/JSON and uses no search code or external package.
"""
import argparse
import gzip
import json
from functools import cache
from itertools import combinations, product
from pathlib import Path


def need(condition, message):
    if not condition:
        raise ValueError(message)


def bits(mask):
    while mask:
        bit=mask & -mask
        yield bit
        mask-=bit


class Reader:
    def __init__(self, k):
        self.vertices=2*k
        self.edges=([(2*c,2*c+1) for c in range(k)] +
                    [(2*c+s,2*c+s+2) for c in range(k-1) for s in range(2)])
        self.edge_number={e:i for i,e in enumerate(self.edges)}
        self.edge_wires=[1 << (self.vertices+i) for i in range(len(self.edges))]
        self.privates=(1<<self.vertices)-1
        self.full=(1<<(self.vertices+len(self.edges)))-1
        self.transforms=[]
        for reverse,swap in product((False,True),repeat=2):
            perm=[2*(k-1-v//2 if reverse else v//2)+((v%2)^swap) for v in range(2*k)]
            wires=[1<<v for v in perm]
            wires += [self.edge_wires[self.edge_number[tuple(sorted((perm[a],perm[b])))]]
                      for a,b in self.edges]
            self.transforms.append(wires)
        self.threshold={}
        self.cases=0

    @cache
    def key(self, code):
        indices=[b.bit_length()-1 for b in bits(code)]
        return min(sum(perm[i] for i in indices) for perm in self.transforms)

    @cache
    def rows(self, code):
        rows=[code & (1<<v) for v in range(self.vertices)]
        for wire,(u,v) in zip(self.edge_wires,self.edges):
            if wire & code:
                rows[u] |= wire
                rows[v] |= wire
        pairs=tuple((i,r) for i,r in enumerate(rows) if r)
        need(all((r&t)!=t for i,r in pairs for j,t in pairs if i!=j),
             "unreduced declaration or leaf")
        return pairs

    @cache
    def elementary(self,code):
        rows=self.rows(code)
        neighbors={x:0 for x in bits(code)}
        for _,r in rows:
            for x in bits(r):
                neighbors[x] |= r^x
        # An induced path a--x--y--b obstructs a signed read-once tree.
        for x,nx in neighbors.items():
            for y in bits(nx):
                ny=neighbors[y]
                left=nx & ~(ny|y)
                right=ny & ~(nx|x)
                if any(right & ~neighbors[a] for a in bits(left)):
                    return code.bit_count()
        return max(0,code.bit_count()-1)

    def child(self,rows,x,setting):
        fixed=([(v,r) for v,r in rows if not (x & r)] if setting
               else [(v,r & ~x) for v,r in rows])
        if not fixed or any(r==0 for _,r in fixed):
            return 0,0
        prime=[(v,r) for v,r in fixed if not any(
            w!=v and (r&t)==t and (r!=t or w<v) for w,t in fixed)]
        incidence={}
        for v,r in prime:
            for wire in bits(r):
                incidence.setdefault(wire,[]).append(v)
        support=sum(incidence)
        private=0
        shared=[]
        degree=[0]*self.vertices
        for endpoints in incidence.values():
            if len(endpoints)==1:
                private |= 1<<endpoints[0]
            else:
                need(len(endpoints)==2 and tuple(endpoints) in self.edge_number,
                     "unexpected incidence")
                a,b=endpoints
                shared.append((a,b))
                degree[a]+=1
                degree[b]+=1
        core=0
        for a,b in shared:
            if degree[a]==degree[b]==1:
                continue
            core |= self.edge_wires[self.edge_number[a,b]] | (private & ((1<<a)|(1<<b)))
        if not core:
            return support,len(incidence)-1
        key=self.key(core)
        lower=max(self.elementary(key),self.threshold.get(key,0))
        return support,lower+len(incidence)-core.bit_count()

    def verify_node(self,code,target):
        rows=self.rows(code)
        xs=list(bits(code))
        lower=self.elementary(code)
        children={}
        for x in xs:
            zero,one=(self.child(rows,x,b) for b in (0,1))
            children[x]=zero,one
            if len(xs)>=2:
                lower=max(lower,1+max(zero[1],one[1]))
            if len(xs)>=3:
                lower=max(lower,2+min(zero[1],one[1]))
        if lower>=target:
            return
        need(len(xs)>=3, "small base threshold overstated")
        for x,y in combinations(xs,2):
            for cx,cy in product((0,1),repeat=2):
                m=1+bool(children[y][cy][0]&x)
                n=1+bool(children[x][cx][0]&y)
                bound=max(m+1+children[x][cx][1],m+children[x][1-cx][1],
                          n+1+children[y][cy][1],n+children[y][1-cy][1])
                need(bound>=target, f"open first gate in state {code} for threshold {target}")
                self.cases+=1

    def verify(self,doc,expected):
        for code,target in doc["states"]:
            need(type(code) is int and 0<code<=self.full and type(target) is int and target>0,
                 "invalid declaration")
            key=self.key(code)
            need(key not in self.threshold, "repeated declaration")
            self.verify_node(code,target)
            self.threshold[key]=target
        need(self.threshold.get(self.full)==doc["lower"]==expected,"root threshold mismatch")
        return len(self.threshold),self.cases


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("proof",type=Path)
    arg.add_argument("--width",type=int,required=True,choices=range(2,9))
    arg.add_argument("--lower",type=int,required=True)
    arg.add_argument("--corner-one",type=int,
                     help="also require this lower bound with the first exterior input set to one")
    args=arg.parse_args()
    doc=json.loads(gzip.decompress(args.proof.read_bytes()))
    need(doc["width"]==args.width,"wrong ladder width")
    reader=Reader(args.width)
    declarations,cases=reader.verify(doc,args.lower)
    print(f"{args.width} rungs: lower bound {args.lower}; {declarations} declarations, {cases} signed choices.")
    if args.corner_one is not None:
        _,bound=reader.child(reader.rows(reader.full),1,1)
        need(bound>=args.corner_one,"corner-one threshold not established")
        print(f"With the corner exterior enabled, at least {bound} gates remain.")
