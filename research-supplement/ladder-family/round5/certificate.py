"""Generate a compact, directly verifiable witness of cofactor relabellings."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import ladder
import lower


def row_order(raw):
    """Remove supersets and duplicate rows, preserving original vertex order."""
    distinct=list(dict.fromkeys(raw))
    return [c for c in distinct if not any(d!=c and c&d==d for d in distinct)]


def child_info(raw):
    rows=row_order(raw)
    if not rows or 0 in rows:
        return (), ""
    allvars=0
    for row in rows:
        allvars|=row
    rawcols=tuple(sorted(sum(1<<i for i,row in enumerate(rows) if row&(1<<v))
                         for v in lower.bits(allvars)))
    code,perm=lower.canonical_info(rawcols)
    return code, "".join(str(j) for j in perm)


def main():
    start=perf_counter()
    roots={}
    pending=[]
    for k in (2,3,4):
        cols=tuple(sorted([1<<v for v in range(2*k)]+
                          [(1<<v)|(1<<w) for v,w in ladder.edges(k)]))
        node,perm=lower.canonical_info(cols)
        pending.append(node)
        roots[str(k)]="".join(str(i) for i in perm)
    stored={}
    while pending:
        cs=pending.pop()
        if cs in stored:
            continue
        n=len(cs)
        cost=lower.bound(cs)
        arcs=[]
        if cost>max(0,n-1)+int(lower.path4(cs)):
            rows=lower.clauses(cs)
            for i,col in enumerate(cs):
                if i and cs[i-1]==col:
                    continue
                bit=1<<i
                for raw in ([r&~bit for r in rows],[r for r in rows if not r&bit]):
                    child,proof=child_info(raw)
                    pending.append(child)
                    arcs.append(proof)
        stored[cs]=[list(cs),cost,arcs]
    data={"roots":roots,"nodes":[stored[c] for c in sorted(stored,key=lambda c:(len(c),c))]}
    encoding=json.dumps(data,separators=(",",":")).encode("ascii")
    path=Path(__file__).with_name("cofactor_certificate.json.gz")
    with path.open("wb") as stream:
        with gzip.GzipFile(filename="",fileobj=stream,mode="wb",mtime=0) as compressed:
            compressed.write(encoding)
    print(f"{len(stored)} proof states, {len(encoding)} JSON bytes, "
          f"{path.stat().st_size} compressed bytes, {perf_counter()-start:.3f}s")
    print(sha256(path.read_bytes()).hexdigest())


if __name__=="__main__":
    main()
