"""Custodian generator for the matched 3-arm fixed-window (W = 4h) blind study.

Writes shared/{train.csv,blind.csv} (no labels/sigma/f on blind) and
private/{seeds.json,key.csv,receipt.json}. Refuses to overwrite existing files
and never touches commitment.json.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import secrets
from pathlib import Path

H = (0.1, 0.35, 1.0)
SIGMAS = (0.001, 0.005, 0.02)
MIXED = (0.1, 0.25, 0.5, 0.75, 0.9)
CLASSES = ("coast", "accel", "exp")
WINDOW_MULT = 4.0

# Schedules: fractional interior times in (0, 1)
EQ4 = (1.0 / 3.0, 2.0 / 3.0)
T122 = (0.20, 0.60)
EQ5 = (0.25, 0.50, 0.75)

SHARED_FIELDS = ("id", "h", "a", "u1", "u2", "v1", "v2", "w1", "w2", "w3", "e")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observe(label: str, t: float, T: float, gain: float, offset: float, sy: float, rng: random.Random) -> float:
    if label == "coast":
        p = t
    elif label == "accel":
        p = t / (1.0 + t / T)
    else:
        p = -T * math.expm1(-t / T)
    return offset + gain * p + rng.gauss(0.0, sy)


def draw_interior(
    fracs: tuple[float, ...],
    start: float,
    W: float,
    t0: float,
    tend: float,
    st: float,
    sy: float,
    label: str,
    T: float,
    gain: float,
    offset: float,
    rng: random.Random,
) -> tuple[list[float], int]:
    redraws = 0
    while True:
        ts = [start + fr * W + rng.gauss(0.0, st) for fr in fracs]
        if t0 < ts[0] and all(x < y for x, y in zip(ts, ts[1:])) and ts[-1] < tend:
            break
        redraws += 1
    return [observe(label, t, T, gain, offset, sy, rng) for t in ts], redraws


def matched_trace(
    rng_base: random.Random,
    rng_eq4: random.Random,
    rng_122: random.Random,
    rng_eq5: random.Random,
    label: str,
    h: float,
    sigma: float,
    f: float,
) -> tuple[list[float], tuple[int, int, int]]:
    W = WINDOW_MULT * h
    T = math.exp(rng_base.uniform(math.log(0.7), math.log(1.4)))
    gain = math.exp(rng_base.uniform(math.log(0.8), math.log(1.25)))
    offset = rng_base.uniform(-2.0, 2.0)
    start = rng_base.uniform(0.2, 1.2)
    st = sigma * math.sqrt(f)
    sy = sigma * math.sqrt(1.0 - f)

    # Shared fixed first and last readings
    while True:
        t0 = start + rng_base.gauss(0.0, st)
        tend = start + W + rng_base.gauss(0.0, st)
        if t0 >= 0.0 and tend > t0:
            break
    a = observe(label, t0, T, gain, offset, sy, rng_base)
    e = observe(label, tend, T, gain, offset, sy, rng_base)

    u_vals, r_eq4 = draw_interior(EQ4, start, W, t0, tend, st, sy, label, T, gain, offset, rng_eq4)
    v_vals, r_122 = draw_interior(T122, start, W, t0, tend, st, sy, label, T, gain, offset, rng_122)
    w_vals, r_eq5 = draw_interior(EQ5, start, W, t0, tend, st, sy, label, T, gain, offset, rng_eq5)

    return [a, *u_vals, *v_vals, *w_vals, e], (r_eq4, r_122, r_eq5)


def write_csv_exclusive(path: Path, fields: tuple[str, ...], rows: list[list]) -> None:
    with path.open("x", encoding="ascii", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def generate(out_root: Path, seeds_file: Path | None = None) -> dict:
    shared = out_root / "shared"
    private = out_root / "private"
    shared.mkdir(parents=True, exist_ok=True)
    private.mkdir(parents=True, exist_ok=True)

    target_seeds = private / "seeds.json"
    if seeds_file is not None:
        seeds = json.loads(seeds_file.read_text(encoding="utf-8"))
        with target_seeds.open("x", encoding="utf-8") as f:
            json.dump(seeds, f, indent=2)
            f.write("\n")
    else:
        if target_seeds.exists():
            raise FileExistsError(f"Refusing to overwrite {target_seeds}; pass --seeds into a fresh output dir to replay.")
        keys = (
            "train_base", "train_eq4", "train_122", "train_eq5",
            "blind_base", "blind_eq4", "blind_122", "blind_eq5", "blind_shuffle",
        )
        seeds = {k: secrets.randbits(128) for k in keys}
        with target_seeds.open("x", encoding="utf-8") as f:
            json.dump(seeds, f, indent=2)
            f.write("\n")

    # 1. Training set: 21,600 rows (800 per h x sigma x class, f ~ U(0,1))
    tr_base = random.Random(seeds["train_base"])
    tr_eq4 = random.Random(seeds["train_eq4"])
    tr_122 = random.Random(seeds["train_122"])
    tr_eq5 = random.Random(seeds["train_eq5"])
    tr_rows = []
    tr_redr = [0, 0, 0]
    for h in H:
        for sig in SIGMAS:
            for label in CLASSES:
                for _ in range(800):
                    f = tr_base.random()
                    vals, rd = matched_trace(tr_base, tr_eq4, tr_122, tr_eq5, label, h, sig, f)
                    for i in range(3):
                        tr_redr[i] += rd[i]
                    tr_rows.append((h, vals, label))
    tr_base.shuffle(tr_rows)
    train_csv = shared / "train.csv"
    write_csv_exclusive(
        train_csv,
        (*SHARED_FIELDS, "label"),
        [[f"tr-{i:05d}", h, *vals, lbl] for i, (h, vals, lbl) in enumerate(tr_rows)],
    )

    # 2. Blind test set: 13,500 rows (100 per h x sigma x f x class across 45 mixed cells)
    bl_base = random.Random(seeds["blind_base"])
    bl_eq4 = random.Random(seeds["blind_eq4"])
    bl_122 = random.Random(seeds["blind_122"])
    bl_eq5 = random.Random(seeds["blind_eq5"])
    bl_items = []
    bl_redr = [0, 0, 0]
    for h in H:
        for sig in SIGMAS:
            for f in MIXED:
                for label in CLASSES:
                    for _ in range(100):
                        vals, rd = matched_trace(bl_base, bl_eq4, bl_122, bl_eq5, label, h, sig, f)
                        for i in range(3):
                            bl_redr[i] += rd[i]
                        bl_items.append((h, sig, f, label, vals))
    random.Random(seeds["blind_shuffle"]).shuffle(bl_items)

    blind_csv = shared / "blind.csv"
    key_csv = private / "key.csv"
    write_csv_exclusive(
        blind_csv,
        SHARED_FIELDS,
        [[f"bl-{i:05d}", h, *vals] for i, (h, sig, f, lbl, vals) in enumerate(bl_items)],
    )
    write_csv_exclusive(
        key_csv,
        ("id", "h", "sigma", "f", "label"),
        [[f"bl-{i:05d}", h, sig, f, lbl] for i, (h, sig, f, lbl, vals) in enumerate(bl_items)],
    )

    receipt = {
        "train.csv": sha(train_csv),
        "blind.csv": sha(blind_csv),
        "key.csv": sha(key_csv),
        "seeds.json": sha(target_seeds),
        "redraws": {
            "train": {"equal_four": tr_redr[0], "tuned_122_four": tr_redr[1], "equal_five": tr_redr[2]},
            "blind": {"equal_four": bl_redr[0], "tuned_122_four": bl_redr[1], "equal_five": bl_redr[2]},
        },
    }
    with (private / "receipt.json").open("x", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
        f.write("\n")
    return receipt


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--seeds", type=Path, default=None)
    args = ap.parse_args()
    rec = generate(args.out.resolve(), args.seeds.resolve() if args.seeds else None)
    print(json.dumps(rec, indent=2))


if __name__ == "__main__":
    main()
