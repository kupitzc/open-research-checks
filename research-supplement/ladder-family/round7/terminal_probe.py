"""Terminal-only restriction search with certified six-column leaves.

The untouched part may share gates freely. At a leaf, collapse repeated
singleton incidence columns and disjoint read-once factors by essential pins.
The remaining graph is a subgraph of a solved ladder of at most six columns.
"""
import argparse
from functools import cache
from pathlib import Path
from subprocess import PIPE, Popen


def grid(k):
    return ([(2*i, 2*i+1) for i in range(k)] +
            [(2*i+s, 2*i+2+s) for i in range(k-1) for s in range(2)])


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


class TerminalProbe:
    def __init__(self, k, end_columns):
        self.k = k
        self.lookup = {}
        self.small_edges = {n:{edge:i for i,edge in enumerate(grid(n))} for n in range(2,7)}
        full = [1 << v for v in range(2*k)]
        cut = 2*(k-end_columns)
        self.local = sum(1 << v for v in range(cut, 2*k))
        for i,(v,w) in enumerate(grid(k),2*k):
            full[v] |= 1 << i
            full[w] |= 1 << i
            if v >= cut:
                self.local |= 1 << i
        self.root = tuple(enumerate(full))
        reader = """
        const {Ladder} = require('./lower.js');
        const solvers = {};
        require('node:readline').createInterface({input:process.stdin}).on('line', line => {
          const [k,e,p] = line.split(' ').map(Number);
          if (!solvers[k]) solvers[k] = new Ladder(k);
          console.log(solvers[k].bound(e,p));
        });
        """
        self.reader=Popen(["node","-e",reader], stdin=PIPE,stdout=PIPE,text=True,cwd=Path(__file__).parent)

    def finish(self):
        self.reader.stdin.close()
        if self.reader.wait():
            raise ValueError("core solver failed")

    def core(self, n,e,p):
        key = n,e,p
        if key not in self.lookup:
            print(*key,file=self.reader.stdin,flush=True)
            self.lookup[key]=int(self.reader.stdout.readline())
        return self.lookup[key]

    @staticmethod
    def fix(rows,x,b):
        changed = ([(v,r) for v,r in rows if not r&x] if b else
                   [(v,r & ~x) for v,r in rows])
        if any(r==0 for _,r in changed):
            return ()
        return tuple((v,r) for v,r in changed if not any(
            w!=v and (r&t)==t and (r!=t or w<v) for w,t in changed))

    def evaluate_leaf(self,rows):
        incidence = {}
        for v,r in rows:
            for x in bits(r):
                incidence.setdefault(x,[]).append(v)
        private={u[0] for u in incidence.values() if len(u)==1}
        shared=[tuple(u) for u in incidence.values() if len(u)==2]
        degree = {}
        for v,w in shared:
            degree[v]=1+degree.get(v,0)
            degree[w]=1+degree.get(w,0)
        shared=[(v,w) for v,w in shared if max(degree[v],degree[w])>1]
        if not shared:
            return max(0,len(incidence)-1)
        vertices = set(v for edge in shared for v in edge)
        first,last=min(vertices)//2,max(vertices)//2
        span=last-first+1
        if span>6:
            return None
        table=self.small_edges[span]
        e=sum(1 << table[v-2*first,w-2*first] for v,w in shared)
        p=sum(1 << (v-2*first) for v in vertices & private)
        extra=len(incidence)-len(shared)-len(vertices&private)
        return extra+self.core(span,e,p)

    @cache
    def bound(self,rows):
        leaf=self.evaluate_leaf(rows)
        if leaf is not None:
            return leaf
        mask=0
        for _,r in rows:
            mask |= r
        best=mask.bit_count()-1
        for x in bits(self.local & mask):
            a=self.bound(self.fix(rows,x,0))
            b=self.bound(self.fix(rows,x,1))
            best=max(best,1+max(a,b),2+min(a,b))
        return best


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("width",type=int,choices=(6,7,8))
    parser.add_argument("window",type=int,choices=(1,2,3))
    parser.add_argument("--pin",type=int,help="pre-pin a numbered input to zero")
    args=parser.parse_args()
    probe=TerminalProbe(args.width,args.window)
    try:
        root = probe.root if args.pin is None else probe.fix(probe.root,1<<args.pin,0)
        print(f"width={args.width}, terminal columns={args.window}, zero pin={args.pin}, "
              f"lower bound={probe.bound(root)}, states={probe.bound.cache_info().currsize}, "
              f"six-or-smaller core queries={len(probe.lookup)}")
    finally:
        probe.finish()
