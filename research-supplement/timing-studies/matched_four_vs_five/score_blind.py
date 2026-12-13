"""Custodian scorer for the matched 3-arm fixed-window (W = 4h) blind study.

Verifies all SHA-256 seals before joining shared/predictions.csv to private/key.csv.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import variance

H = (0.1, 0.35, 1.0)
SIGMAS = (0.001, 0.005, 0.02)
MIXED = (0.1, 0.25, 0.5, 0.75, 0.9)
CLASSES = ("coast", "accel", "exp")
METHODS = ("equal_four", "tuned_122_four", "equal_five")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="ascii") as stream:
        return list(csv.DictReader(stream))


def paired_contrast(rows: list[dict[str, str]], m_a: str, m_b: str, pred_fn=None) -> dict:
    """Stratified paired difference (m_a - m_b) within h x sigma x f x label."""
    if pred_fn is None:
        pred_fn = lambda r, m: r[m] == r["label"]
    strata = defaultdict(list)
    for r in rows:
        d = int(pred_fn(r, m_a)) - int(pred_fn(r, m_b))
        strata[(r["h"], r["sigma"], r["f"], r["label"])].append(d)
    pos = sum(v.count(1) for v in strata.values())
    neg = sum(v.count(-1) for v in strata.values())
    diff = (pos - neg) / len(rows)
    se = math.sqrt(sum(len(v) * variance(v) for v in strata.values())) / len(rows)
    return {
        "n": len(rows),
        "positive": pos,
        "negative": neg,
        "net": pos - neg,
        "difference": diff,
        "se": se,
        "ci95": [diff - 1.96 * se, diff + 1.96 * se],
    }


def transition_matrix(rows: list[dict[str, str]], m_from: str, m_to: str) -> dict[str, dict[str, int]]:
    t = {a: {b: 0 for b in CLASSES} for a in CLASSES}
    for r in rows:
        t[r[m_from]][r[m_to]] += 1
    return t


def assess(rows: list[dict[str, str]]) -> dict:
    accel = [r for r in rows if r["label"] == "accel"]
    exp = [r for r in rows if r["label"] == "exp"]
    coast = [r for r in rows if r["label"] == "coast"]
    scores = {}
    for m in METHODS:
        cm = {c: {y: 0 for y in CLASSES} for c in CLASSES}
        for r in rows:
            cm[r["label"]][r[m]] += 1
        hits = sum(cm[c][c] for c in CLASSES)
        ae_hits = cm["accel"]["accel"] + cm["exp"]["exp"]
        scores[m] = {
            "hits": hits,
            "accuracy": hits / len(rows),
            "confusion": cm,
            "accel_recall": cm["accel"]["accel"] / len(accel),
            "exp_recall": cm["exp"]["exp"] / len(exp),
            "coast_recall": cm["coast"]["coast"] / len(coast),
            "accel_exp_accuracy": ae_hits / (len(accel) + len(exp)),
            "accel_miscalled_exp": cm["accel"]["exp"],
            "exp_miscalled_accel": cm["exp"]["accel"],
        }

    contrasts = {
        "tuned_122_minus_equal_five": {
            "all": paired_contrast(rows, "tuned_122_four", "equal_five"),
            "accel": paired_contrast(accel, "tuned_122_four", "equal_five"),
            "exp": paired_contrast(exp, "tuned_122_four", "equal_five"),
            "coast": paired_contrast(coast, "tuned_122_four", "equal_five"),
            "exp_false_accel": paired_contrast(exp, "tuned_122_four", "equal_five", lambda r, m: r[m] == "accel"),
        },
        "tuned_122_minus_equal_four": {
            "all": paired_contrast(rows, "tuned_122_four", "equal_four"),
            "accel": paired_contrast(accel, "tuned_122_four", "equal_four"),
            "exp": paired_contrast(exp, "tuned_122_four", "equal_four"),
            "coast": paired_contrast(coast, "tuned_122_four", "equal_four"),
            "exp_false_accel": paired_contrast(exp, "tuned_122_four", "equal_four", lambda r, m: r[m] == "accel"),
        },
        "equal_five_minus_equal_four": {
            "all": paired_contrast(rows, "equal_five", "equal_four"),
            "accel": paired_contrast(accel, "equal_five", "equal_four"),
            "exp": paired_contrast(exp, "equal_five", "equal_four"),
            "coast": paired_contrast(coast, "equal_five", "equal_four"),
            "exp_false_accel": paired_contrast(exp, "equal_five", "equal_four", lambda r, m: r[m] == "accel"),
        },
    }

    transitions = {
        "equal_five_to_tuned_122": {
            "accel": transition_matrix(accel, "equal_five", "tuned_122_four"),
            "exp": transition_matrix(exp, "equal_five", "tuned_122_four"),
            "coast": transition_matrix(coast, "equal_five", "tuned_122_four"),
        },
        "equal_four_to_tuned_122": {
            "accel": transition_matrix(accel, "equal_four", "tuned_122_four"),
            "exp": transition_matrix(exp, "equal_four", "tuned_122_four"),
            "coast": transition_matrix(coast, "equal_four", "tuned_122_four"),
        },
    }

    return {
        "n": len(rows),
        "n_per_class": len(accel),
        "scores": scores,
        "contrasts": contrasts,
        "transitions": transitions,
    }


def evaluate(root: Path, pred_sha: str) -> dict:
    shared = root / "shared"
    private = root / "private"
    receipt = json.loads((private / "receipt.json").read_text(encoding="utf-8"))
    for path, key in (
        (shared / "train.csv", "train.csv"),
        (shared / "blind.csv", "blind.csv"),
        (private / "key.csv", "key.csv"),
        (private / "seeds.json", "seeds.json"),
    ):
        if sha(path) != receipt[key]:
            raise ValueError(f"{key} differs from custodian receipt")
    if sha(shared / "predictions.csv") != pred_sha.lower():
        raise ValueError("predictions.csv seal mismatch")

    key_rows = read_csv(private / "key.csv")
    pred_rows = read_csv(shared / "predictions.csv")
    if set(pred_rows[0]) != {"id", *METHODS}:
        raise ValueError("Unexpected prediction columns")
    pred_map = {r["id"]: r for r in pred_rows}
    if len(key_rows) != 13500 or len(pred_map) != 13500 or set(pred_map) != {r["id"] for r in key_rows}:
        raise ValueError("ID mismatch or unexpected cohort size")

    counts = Counter((float(r["h"]), float(r["sigma"]), float(r["f"]), r["label"]) for r in key_rows)
    if counts != {(h, s, f, c): 100 for h in H for s in SIGMAS for f in MIXED for c in CLASSES}:
        raise ValueError("Unbalanced blind design")

    joined = [{**k, **pred_map[k["id"]]} for k in key_rows]
    for r in joined:
        if any(r[m] not in CLASSES for m in METHODS):
            raise ValueError("Invalid predicted label")

    return {
        "receipt": receipt,
        "predictions_sha256": pred_sha.lower(),
        "overall": assess(joined),
        "by_h": {str(h): assess([r for r in joined if float(r["h"]) == h]) for h in H},
        "by_sigma": {str(s): assess([r for r in joined if float(r["sigma"]) == s]) for s in SIGMAS},
        "by_f": {str(f): assess([r for r in joined if float(r["f"]) == f]) for f in MIXED},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--pred-sha256", required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    root = args.root.resolve()
    res = evaluate(root, args.pred_sha256)
    out = args.out or (root / "scores.json")
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    ov = res["overall"]
    print("=== OVERALL (13,500 FRESH PAIRED BLIND TRACES, W = 4h) ===")
    for m in METHODS:
        s = ov["scores"][m]
        print(
            f"  {m:15s}: All={s['accuracy']*100:5.2f}% ({s['hits']:5d}) | "
            f"Acc={s['accel_recall']*100:5.2f}% | Exp={s['exp_recall']*100:5.2f}% | "
            f"Coast={s['coast_recall']*100:5.2f}% | A->E={s['accel_miscalled_exp']:4d} | E->A={s['exp_miscalled_accel']:3d}"
        )
    print("\n=== PAIRED CONTRASTS ===")
    for cname, cd in ov["contrasts"].items():
        print(f"  [{cname}]")
        for g in ("all", "accel", "exp", "coast", "exp_false_accel"):
            c = cd[g]
            print(
                f"    {g:15s}: {c['difference']*100:+6.2f} pp "
                f"(95% CI [{c['ci95'][0]*100:+6.2f}, {c['ci95'][1]*100:+6.2f}]) | +{c['positive']} / -{c['negative']} (net {c['net']:+d})"
            )
    print("\n=== BY SIGMA (All / Accel: equal_four | tuned_122_four | equal_five) ===")
    for sk, sv in res["by_sigma"].items():
        s4, s122, s5 = sv["scores"]["equal_four"], sv["scores"]["tuned_122_four"], sv["scores"]["equal_five"]
        c_p = sv["contrasts"]["tuned_122_minus_equal_five"]["accel"]
        c_a = sv["contrasts"]["tuned_122_minus_equal_five"]["all"]
        print(
            f"  sigma={sk:5s} | All: {s4['accuracy']*100:5.2f}% / {s122['accuracy']*100:5.2f}% / {s5['accuracy']*100:5.2f}% "
            f"(122-5: {c_a['difference']*100:+.2f} pp [{c_a['ci95'][0]*100:+.2f},{c_a['ci95'][1]*100:+.2f}]) | "
            f"Acc: {s4['accel_recall']*100:5.2f}% / {s122['accel_recall']*100:5.2f}% / {s5['accel_recall']*100:5.2f}% "
            f"(122-5: {c_p['difference']*100:+.2f} pp [{c_p['ci95'][0]*100:+.2f},{c_p['ci95'][1]*100:+.2f}])"
        )
    print("\n=== BY h (All / Accel: equal_four | tuned_122_four | equal_five) ===")
    for hk, hv in res["by_h"].items():
        s4, s122, s5 = hv["scores"]["equal_four"], hv["scores"]["tuned_122_four"], hv["scores"]["equal_five"]
        c_a = hv["contrasts"]["tuned_122_minus_equal_five"]["all"]
        print(
            f"  h={hk:4s} | All: {s4['accuracy']*100:5.2f}% / {s122['accuracy']*100:5.2f}% / {s5['accuracy']*100:5.2f}% "
            f"(122-5: {c_a['difference']*100:+.2f} pp) | "
            f"Acc: {s4['accel_recall']*100:5.2f}% / {s122['accel_recall']*100:5.2f}% / {s5['accel_recall']*100:5.2f}%"
        )
    print("\n=== BY f (All: equal_four | tuned_122_four | equal_five) ===")
    for fk, fv in res["by_f"].items():
        s4, s122, s5 = fv["scores"]["equal_four"], fv["scores"]["tuned_122_four"], fv["scores"]["equal_five"]
        print(
            f"  f={fk:4s} | All: {s4['accuracy']*100:5.2f}% / {s122['accuracy']*100:5.2f}% / {s5['accuracy']*100:5.2f}% | "
            f"Acc: {s4['accel_recall']*100:5.2f}% / {s122['accel_recall']*100:5.2f}% / {s5['accel_recall']*100:5.2f}%"
        )
    print("\n=== REDRAWS ===", res["receipt"]["redraws"])


if __name__ == "__main__":
    main()
