import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEDULES = {"early": (.2, .6), "late": (.4, .8)}
ARMS = ("early_intact", "early_shuffled", "late_intact", "late_shuffled")
FITS = ("fit1", "fit2", "fit3")
REPS = 4
FEATURES = [f"{s}_{tag}{j}" for s in SCHEDULES for tag in ("i", "s") for j in (1, 2)]
PUBLIC = ["id", "h", *FEATURES]
AUDIT = ["id","latent","rep","donor","h","sigma","f","label","T","gain","offset","start",
         "t0","tend","a","e","early_b","early_c","late_b","late_c","endpoint_redraws",
         "early_redraws","late_redraws"]
FROZEN = ("protocol.md","original_generator.py","predict.py","common.py","generate.py","fit.py","score.py")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def freeze(write=False):
    current = {name: sha(HERE/name) for name in FROZEN}
    seal = HERE/"commitment.json"
    if write:
        dump(seal, current)
    if load(seal) != current:
        raise ValueError("Frozen protocol or source changed")
    return sha(seal)


def write_csv(path, fields, rows):
    with path.open("xb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0,compresslevel=5) as z:
            with io.TextIOWrapper(z, encoding="ascii", newline="") as text:
                w = csv.writer(text,lineterminator="\n")
                w.writerow(fields)
                w.writerows(rows)


def read_csv(path, fields):
    with gzip.open(path,"rt",encoding="ascii",newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != fields:
            raise ValueError(f"Bad schema in {path}")
        rows = list(reader)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError(f"Duplicate public ID in {path}")
    return rows


if __name__ == "__main__":
    print(freeze(write=True))
