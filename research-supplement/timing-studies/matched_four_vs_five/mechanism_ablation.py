"""Exploratory mechanism ablation (separate from the sealed blind test).

Tests WHY equal_four, tuned_122_four, and equal_five behave as they do under
predict.py by separating:
  1. Training-fit variance across 5 independent training seeds (conditioned out by
     single-fit paired CIs).
  2. Sigma-pooling artifact (pooled-sigma KDE vs sigma-known KDE, f still hidden).
  3. 3D vs 2D finite-sample KDE bandwidth effect (1x vs 4x training volume).
  4. Exploratory 5-stamp front-shifted placement: tuned_five (0.15, 0.40, 0.70).
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import predict  # Sets single-thread BLAS before importing NumPy.
import numpy as np

H = (0.1, 0.35, 1.0)
SIGMAS = (0.001, 0.005, 0.02)
MIXED = (0.1, 0.25, 0.5, 0.75, 0.9)

SCHEDULES = {
    "equal_four": (1.0 / 3.0, 2.0 / 3.0),
    "tuned_122_four": (0.20, 0.60),
    "equal_five": (0.25, 0.50, 0.75),
    "tuned_five": (0.15, 0.40, 0.70),
}


def obs_vec(ci: int, t: np.ndarray, T: np.ndarray, gain: np.ndarray, off: np.ndarray) -> np.ndarray:
    if ci == 0:
        return off + gain * t
    if ci == 1:
        return off + gain * (t / (1.0 + t / T))
    return off + gain * (-T * np.expm1(-t / T))


def gen_dataset(seed: int, n_per_cell: int, mixed_grid: bool) -> dict:
    rng = np.random.default_rng(seed)
    hs, sigs, fs, clss, Ts, gains, offs, starts, t0s, tends, y0s, yends = ([] for _ in range(12))
    for h in H:
        W = 4.0 * h
        for sig in SIGMAS:
            f_list = MIXED if mixed_grid else (None,)
            for f_val in f_list:
                for ci in range(3):
                    n = n_per_cell
                    T = np.exp(rng.uniform(math.log(0.7), math.log(1.4), n))
                    g = np.exp(rng.uniform(math.log(0.8), math.log(1.25), n))
                    o = rng.uniform(-2.0, 2.0, n)
                    s = rng.uniform(0.2, 1.2, n)
                    f = rng.uniform(0.0, 1.0, n) if f_val is None else np.full(n, f_val)
                    st = sig * np.sqrt(f)
                    sy = sig * np.sqrt(1.0 - f)
                    t0 = s + rng.normal(0.0, st)
                    te = s + W + rng.normal(0.0, st)
                    bad = (t0 < 0.0) | (te <= t0)
                    while bad.any():
                        ix = np.flatnonzero(bad)
                        t0[ix] = s[ix] + rng.normal(0.0, st[ix])
                        te[ix] = s[ix] + W + rng.normal(0.0, st[ix])
                        bad = (t0 < 0.0) | (te <= t0)
                    y0 = obs_vec(ci, t0, T, g, o) + rng.normal(0.0, sy)
                    ye = obs_vec(ci, te, T, g, o) + rng.normal(0.0, sy)
                    hs.append(np.full(n, h)); sigs.append(np.full(n, sig)); fs.append(f)
                    clss.append(np.full(n, ci, dtype=int))
                    Ts.append(T); gains.append(g); offs.append(o); starts.append(s)
                    t0s.append(t0); tends.append(te); y0s.append(y0); yends.append(ye)

    hs = np.concatenate(hs); sigs = np.concatenate(sigs); fs = np.concatenate(fs)
    clss = np.concatenate(clss); Ts = np.concatenate(Ts); gains = np.concatenate(gains)
    offs = np.concatenate(offs); starts = np.concatenate(starts)
    t0s = np.concatenate(t0s); tends = np.concatenate(tends)
    y0s = np.concatenate(y0s); yends = np.concatenate(yends)
    st = sigs * np.sqrt(fs); sy = sigs * np.sqrt(1.0 - fs); W = 4.0 * hs
    N = len(clss)

    feats = {}
    for name, fracs in SCHEDULES.items():
        k = len(fracs)
        ts = np.column_stack([starts + fr * W + rng.normal(0.0, st) for fr in fracs])
        bad = (ts[:, 0] <= t0s) | (ts[:, -1] >= tends)
        for j in range(k - 1):
            bad |= ts[:, j] >= ts[:, j + 1]
        while bad.any():
            ix = np.flatnonzero(bad)
            for j, fr in enumerate(fracs):
                ts[ix, j] = starts[ix] + fr * W[ix] + rng.normal(0.0, st[ix])
            bad = (ts[:, 0] <= t0s) | (ts[:, -1] >= tends)
            for j in range(k - 1):
                bad |= ts[:, j] >= ts[:, j + 1]
        ys = np.empty((N, k))
        for ci in range(3):
            m = clss == ci
            for j in range(k):
                ys[m, j] = obs_vec(ci, ts[m, j], Ts[m], gains[m], offs[m]) + rng.normal(0.0, sy[m])
        full_y = np.column_stack([y0s, ys, yends])
        gaps = np.diff(full_y, axis=1)
        cols = [predict.ratio_angle(gaps[:, j + 1], gaps[:, j]) for j in range(gaps.shape[1] - 1)]
        feats[name] = np.column_stack(cols)

    return {"h": hs, "sigma": sigs, "f": fs, "y": clss, "feats": feats}


def score_kde(tr: dict, te: dict, group_sigma: bool) -> dict:
    tr_cells = np.column_stack([tr["h"], tr["sigma"]]) if group_sigma else tr["h"][:, None]
    te_cells = np.column_stack([te["h"], te["sigma"]]) if group_sigma else te["h"][:, None]
    predict.VIEWS = tuple(SCHEDULES)
    res = predict.classify(
        ([str(i) for i in range(len(tr["y"]))], tr_cells, tr["feats"], tr["y"]),
        ([str(i) for i in range(len(te["y"]))], te_cells, te["feats"], None),
    )
    out = {}
    y = te["y"]
    for m in SCHEDULES:
        p = res[m]
        out[m] = {
            "all": float((p == y).mean()),
            "accel": float((p[y == 1] == 1).mean()),
            "exp": float((p[y == 2] == 2).mean()),
            "coast": float((p[y == 0] == 0).mean()),
            "all_by_sigma": {str(s): float((p[te["sigma"] == s] == y[te["sigma"] == s]).mean()) for s in SIGMAS},
            "accel_by_sigma": {str(s): float((p[(te["sigma"] == s) & (y == 1)] == 1).mean()) for s in SIGMAS},
        }
    return out


def main() -> None:
    t0 = time.monotonic()
    # One fixed exploratory test cohort (13,500 traces, completely independent of sealed blind test)
    te = gen_dataset(seed=88442200, n_per_cell=100, mixed_grid=True)

    # Experiment A: 5 independent training seeds (21,600 each) -> measure training-fit variance under pooled-sigma vs sigma-known!
    pooled_runs = []
    known_runs = []
    for k in range(5):
        tr = gen_dataset(seed=88442210 + k, n_per_cell=800, mixed_grid=False)
        pooled_runs.append(score_kde(tr, te, group_sigma=False))
        known_runs.append(score_kde(tr, te, group_sigma=True))

    # Experiment B: 4x training size (86,400 rows) to isolate 3D KDE finite-sample penalty
    tr_4x = gen_dataset(seed=88442299, n_per_cell=3200, mixed_grid=False)
    pooled_4x = score_kde(tr_4x, te, group_sigma=False)
    known_4x = score_kde(tr_4x, te, group_sigma=True)

    def summarize_runs(label: str, runs: list[dict]) -> dict:
        print(f"\n=== {label} (mean +/- sd across {len(runs)} independent training seeds) ===")
        s_out = {}
        for m in SCHEDULES:
            vals = {k: [r[m][k] * 100 for r in runs] for k in ("all", "accel", "exp", "coast")}
            s_out[m] = {k: {"mean": float(np.mean(v)), "sd": float(np.std(v, ddof=1)) if len(v) > 1 else 0.0, "runs": [round(x, 2) for x in v]} for k, v in vals.items()}
            print(
                f"  {m:15s}: All={np.mean(vals['all']):5.2f}±{np.std(vals['all'], ddof=1) if len(runs)>1 else 0:.2f}% | "
                f"Acc={np.mean(vals['accel']):5.2f}±{np.std(vals['accel'], ddof=1) if len(runs)>1 else 0:.2f}% | "
                f"Exp={np.mean(vals['exp']):5.2f}±{np.std(vals['exp'], ddof=1) if len(runs)>1 else 0:.2f}% | "
                f"Coast={np.mean(vals['coast']):5.2f}±{np.std(vals['coast'], ddof=1) if len(runs)>1 else 0:.2f}%"
            )
        return s_out

    sum_pooled = summarize_runs("POOLED-SIGMA KDE (N_train=21,600, sigma & f hidden)", pooled_runs)
    sum_known = summarize_runs("SIGMA-KNOWN KDE (N_train=21,600, f hidden)", known_runs)
    sum_p4x = summarize_runs("POOLED-SIGMA KDE (N_train=86,400 = 4x data)", [pooled_4x])
    sum_k4x = summarize_runs("SIGMA-KNOWN KDE (N_train=86,400 = 4x data)", [known_4x])

    print("\n=== SIGMA-KNOWN (N=21,600 mean) BY SIGMA (All / Accel) ===")
    for s in ("0.001", "0.005", "0.02"):
        row_all = " | ".join(f"{m}={np.mean([r[m]['all_by_sigma'][s]*100 for r in known_runs]):5.2f}%" for m in SCHEDULES)
        row_acc = " | ".join(f"{m}={np.mean([r[m]['accel_by_sigma'][s]*100 for r in known_runs]):5.2f}%" for m in SCHEDULES)
        print(f"  sigma={s:5s} ALL: {row_all}")
        print(f"  sigma={s:5s} ACC: {row_acc}")

    payload = {
        "note": "Exploratory mechanism ablation on independent cohort (seed 88442200), separate from sealed blind test.",
        "pooled_5seeds": sum_pooled,
        "sigma_known_5seeds": sum_known,
        "pooled_4x": sum_p4x,
        "sigma_known_4x": sum_k4x,
        "elapsed_sec": round(time.monotonic() - t0, 2),
    }
    (ROOT / "ablation_results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nAblation complete in {payload['elapsed_sec']}s")


if __name__ == "__main__":
    main()
