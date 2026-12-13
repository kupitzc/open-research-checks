import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = {"early": (.2,.6), "middle": (.4,.6), "late": (.4,.8), "equal": (1/3,2/3)}
FITS = tuple(f"fit{i}" for i in range(1,6))
FIELDS = ["id","h","a","e"] + [f"{arm}_{i}" for arm in ARMS for i in (1,2)]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write_rows(path, fields, rows):
    with path.open("xb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0,compresslevel=5) as zipped:
            with io.TextIOWrapper(zipped,encoding="ascii",newline="") as stream:
                w=csv.writer(stream,lineterminator="\n")
                w.writerow(fields)
                w.writerows(rows)

def read_rows(path, fields):
    with gzip.open(path,"rt",encoding="ascii",newline="") as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=fields: raise ValueError(f"Schema mismatch in {path}")
        rows=list(reader)
    if len({r["id"] for r in rows}) != len(rows): raise ValueError(f"Repeated IDs in {path}")
    return rows

def freeze(check=False):
    files = ["protocol.md","predict.py","original_generator.py","common.py","generate.py","fit.py","score.py","replay.py"]
    values={name:sha(HERE/name) for name in files}
    if check:
        if values!=load(HERE/"commitment.json"): raise ValueError("Source or protocol changed after freeze")
    else:
        dump(HERE/"commitment.json",values)
    return sha(HERE/"commitment.json")

if __name__=="__main__":
    print(freeze())
