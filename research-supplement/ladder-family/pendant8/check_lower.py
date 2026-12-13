"""Nine-rung replay via the unmodified round-seven standard-library reader."""
from functools import lru_cache
from pathlib import Path
import gzip
import json

from read_proof import Reader, need


def main():
    # Bound memoization memory; eviction repeats the underlying calculation.
    for name, size in (("key", 65536), ("rows", 12000), ("elementary", 65536)):
        method = getattr(Reader, name).__wrapped__
        setattr(Reader, name, lru_cache(size)(method))
    doc = json.loads(gzip.decompress(Path(__file__).with_name("proof58.json.gz").read_bytes()))
    need(doc["width"] == 9, "wrong width")
    reader = Reader(9)
    declarations, cases = reader.verify(doc, 58)
    absent = lambda v: (1 << v) | sum(w for w, edge in zip(reader.edge_wires, reader.edges) if v in edge)
    pendant = reader.key(reader.full & ~absent(0))
    double = reader.key(reader.full & ~(absent(0) | absent(16)))
    need(reader.threshold.get(pendant, 0) >= 54, "pendant lower missing")
    need(reader.threshold.get(double, 0) >= 50, "two-pendant lower missing")
    endpoints = [reader.child(reader.rows(reader.full), 1, t)[1] for t in (0, 1)]
    need(min(endpoints) >= 56, "corner cofactor lower missing")
    print(f"{declarations} declarations, {cases} explicit signed first-gate cases.")
    print(f"D(7) >= 50, P(8) >= 54, S(9) >= 58. Corner cofactors {endpoints}.")


if __name__ == "__main__":
    main()
