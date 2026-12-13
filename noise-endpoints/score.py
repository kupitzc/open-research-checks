"""Custodian scorer for R36 noise-endpoint Track A (f=0 vs f=1) and Track B (7-f ladder).

Verifies commitment.json, data/custody/prediction seals, raw-stamp reconstruction, shared
endpoints, distinct interior streams, S1 reflection identity, S2 split-half KS, S3 scalar
equivalence, Track A primary verdict (exhaustive 5-row top-down table), K1-K4 simultaneous CIs,
and Track B 7-fraction ladder.
"""
from __future__ import annotations

import argparse
import itertools
import math
from collections import Counter
from pathlib import Path
from statistics import NormalDist

import numpy as np
from common import (
    FITS,
    PROD_SETTINGS,
    SCHEDULE_ORDER,
    SCHEDULES,
    TRACK_A_ARMS,
    TRACK_A_AUDIT,
    TRACK_A_ENDPOINTS,
    TRACK_A_PUBLIC,
    TRACK_B_ARMS,
    TRACK_B_AUDIT,
    TRACK_B_FRACTIONS,
    TRACK_B_PUBLIC,
    compute_angles,
    dump,
    freeze,
    load,
    observe_noiseless,
    read_csv,
    sha,
)
from predict import LABELS


def assign_primary_verdict(
    validity_ok: bool,
    ci95_pp: tuple[float, float] | list[float],
    fit_contrasts_pp: list[float] | tuple[float, ...],
) -> str:
    """Exhaustive, mutually exclusive 5-row top-down verdict table from PROTOCOL.md Section 6.2."""
    if not validity_ok:
        return "Invalid evaluation"
    if not fit_contrasts_pp:
        raise ValueError("fit_contrasts_pp must be non-empty")
    lo, hi = float(ci95_pp[0]), float(ci95_pp[1])
    if not (math.isfinite(lo) and math.isfinite(hi)) or lo > hi:
        raise ValueError(f"Invalid confidence interval: [{lo}, {hi}]")
    if lo > 0.0 and all(float(x) > 0.0 for x in fit_contrasts_pp):
        return "P0 met"
    if lo > 0.0 and any(float(x) <= 0.0 for x in fit_contrasts_pp):
        return "Positive pooled contrast, P0's fit criterion missed"
    if lo <= 0.0 <= hi:
        return "Direction unresolved"
    if hi < 0.0:
        return "Evidence in the opposite direction"
    raise RuntimeError(f"Unreachable verdict state for CI [{lo}, {hi}]")


def classify_s3_equivalence(
    ci95_pp: tuple[float, float] | list[float],
    margin_pp: float = 0.50,
) -> str:
    """Distinguish practical equivalence within +/-margin from unresolved or directional gap."""
    lo, hi = float(ci95_pp[0]), float(ci95_pp[1])
    if lo >= -margin_pp and hi <= margin_pp:
        return f"Practical equivalence supported at +/-{margin_pp:.2f} pp margin"
    if lo <= 0.0 <= hi:
        return f"Equivalence unresolved (CI spans zero and extends beyond +/-{margin_pp:.2f} pp)"
    return "Directional gap detected (CI excludes zero)"


def ks_2samp_exact(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Exact two-sample KS statistic and two-sided p-value (zero SciPy dependency)."""
    x_fin = np.sort(np.asarray(x, dtype=float)[np.isfinite(x)])
    y_fin = np.sort(np.asarray(y, dtype=float)[np.isfinite(y)])
    n1, n2 = len(x_fin), len(y_fin)
    if n1 == 0 or n2 == 0:
        return float("nan"), float("nan")
    all_vals = np.unique(np.concatenate((x_fin, y_fin)))
    c1 = np.searchsorted(x_fin, all_vals, side="right").astype(np.int64)
    c2 = np.searchsorted(y_fin, all_vals, side="right").astype(np.int64)
    m = int(np.max(np.abs(c1 * n2 - c2 * n1)))
    d_stat = m / (n1 * n2)
    if m == 0:
        return 0.0, 1.0
    if n1 * n2 <= 250_000:
        prob = np.zeros(n1 + 1, dtype=np.float64)
        prob[0] = 1.0
        for k in range(n1 + n2):
            i_lo = max(0, k - n2)
            i_hi = min(n1, k)
            idx = np.arange(i_lo, i_hi + 1, dtype=np.int64)
            j = k - idx
            alive = np.abs(idx * n2 - j * n1) < m
            p_alive = prob[idx] * alive
            rem = float(n1 + n2 - k)
            nxt = np.zeros(n1 + 1, dtype=np.float64)
            can_r = idx < n1
            if np.any(can_r):
                nxt[idx[can_r] + 1] += p_alive[can_r] * ((n1 - idx[can_r]) / rem)
            can_u = j < n2
            if np.any(can_u):
                nxt[idx[can_u]] += p_alive[can_u] * ((n2 - j[can_u]) / rem)
            prob = nxt
        p_val = float(max(0.0, min(1.0, 1.0 - prob[n1])))
        return float(d_stat), p_val
    # Stephens asymptotic approximation fallback for very large n1*n2
    ne = (n1 * n2) / (n1 + n2)
    lam = (math.sqrt(ne) + 0.12 + 0.11 / math.sqrt(ne)) * d_stat
    total = 0.0
    for k in range(1, 200):
        term = 2.0 * ((-1.0) ** (k - 1)) * math.exp(-2.0 * (k * lam) ** 2)
        total += term
        if abs(term) < 1e-15:
            break
    return float(d_stat), float(max(0.0, min(1.0, total)))


def stratified_wald(
    latent_fit_mat: np.ndarray,
    strata: list[tuple],
    *,
    alpha: float = 0.05,
    fits: tuple[str, ...] = FITS,
) -> dict:
    """Stratified paired Wald interval over independent latents, conditional on realized fits."""
    arr = np.asarray(latent_fit_mat, dtype=float)
    n_fits, n_latents = arr.shape
    if n_latents != len(strata):
        raise ValueError("Strata length mismatch")
    means = arr.mean(axis=0)
    unique = sorted(set(strata))
    code_map = {g: i for i, g in enumerate(unique)}
    codes = np.array([code_map[g] for g in strata], dtype=int)
    var_sum = 0.0
    for s_idx in range(len(unique)):
        vals = means[codes == s_idx]
        if len(vals) < 2:
            raise ValueError(f"Stratum {unique[s_idx]} has fewer than 2 observations")
        var_sum += len(vals) * float(vals.var(ddof=1))
    var_est = var_sum / (n_latents**2)
    se = 100.0 * math.sqrt(var_est)
    est = 100.0 * float(means.mean())
    z = NormalDist().inv_cdf(1.0 - alpha / 2.0)
    per_fit = 100.0 * arr.mean(axis=1)
    fit_sd = float(per_fit.std(ddof=1)) if n_fits > 1 else 0.0
    return {
        "latents": n_latents,
        "estimate_pp": est,
        "se_pp": se,
        "ci_pp": [est - z * se, est + z * se],
        "z": z,
        "alpha": alpha,
        "fit_estimates_pp": dict(zip(fits, per_fit.tolist(), strict=True)),
        "fit_sd_pp": fit_sd,
        "fit_range_pp": [float(per_fit.min()), float(per_fit.max())],
    }


def _reconstruct_and_verify(
    audit_rows: list[dict[str, str]],
    pub_by_id: dict[str, dict[str, str]],
    *,
    include_cross: bool,
) -> dict[str, dict[str, np.ndarray]]:
    a = np.array([float(r["a"]) for r in audit_rows], dtype=float)
    e = np.array([float(r["e"]) for r in audit_rows], dtype=float)
    out: dict[str, dict[str, np.ndarray]] = {}
    for sched in SCHEDULE_ORDER:
        b = np.array([float(r[f"{sched}_b"]) for r in audit_rows], dtype=float)
        c = np.array([float(r[f"{sched}_c"]) for r in audit_rows], dtype=float)
        p1, p2, px = compute_angles(a, b, c, e)
        pub_p1 = np.array([float(pub_by_id[r["id"]][f"{sched}_p1"]) for r in audit_rows], dtype=float)
        pub_p2 = np.array([float(pub_by_id[r["id"]][f"{sched}_p2"]) for r in audit_rows], dtype=float)
        if not (np.array_equal(p1, pub_p1, equal_nan=True) and np.array_equal(p2, pub_p2, equal_nan=True)):
            raise ValueError(f"Raw stamps failed to reconstruct public both angles for {sched}")
        entry = {"p1": p1, "p2": p2}
        if include_cross:
            pub_px = np.array([float(pub_by_id[r["id"]][f"{sched}_px"]) for r in audit_rows], dtype=float)
            if not np.array_equal(px, pub_px, equal_nan=True):
                raise ValueError(f"Raw stamps failed to reconstruct public cross angle for {sched}")
            entry["px"] = px
        out[sched] = entry
    return out


def _check_distinct_interior_streams(audit_rows: list[dict[str, str]], *, endpoint: str) -> dict:
    """Verify no schedule pair shares identical interior noise residuals (f=1 clock or f=0 readout)."""
    max_pair_eq_frac = 0.0
    residuals: dict[str, np.ndarray] = {}
    if endpoint == "f1":
        for sched in SCHEDULE_ORDER:
            fr1, fr2 = SCHEDULES[sched]
            e1 = np.array(
                [float(r[f"{sched}_t1"]) - (float(r["start"]) + fr1 * 4.0 * float(r["h"])) for r in audit_rows],
                dtype=float,
            )
            e2 = np.array(
                [float(r[f"{sched}_t2"]) - (float(r["start"]) + fr2 * 4.0 * float(r["h"])) for r in audit_rows],
                dtype=float,
            )
            residuals[sched] = np.column_stack((e1, e2))
    else:
        for sched in SCHEDULE_ORDER:
            e1 = np.array(
                [
                    float(r[f"{sched}_b"])
                    - observe_noiseless(
                        r["label"],
                        float(r[f"{sched}_t1"]),
                        float(r["T"]),
                        float(r["gain"]),
                        float(r["offset"]),
                    )
                    for r in audit_rows
                ],
                dtype=float,
            )
            e2 = np.array(
                [
                    float(r[f"{sched}_c"])
                    - observe_noiseless(
                        r["label"],
                        float(r[f"{sched}_t2"]),
                        float(r["T"]),
                        float(r["gain"]),
                        float(r["offset"]),
                    )
                    for r in audit_rows
                ],
                dtype=float,
            )
            residuals[sched] = np.column_stack((e1, e2))

    pair_fracs: dict[str, float] = {}
    for s1, s2 in itertools.combinations(SCHEDULE_ORDER, 2):
        same = np.all(np.abs(residuals[s1] - residuals[s2]) < 1e-12, axis=1)
        frac = float(same.mean())
        pair_fracs[f"{s1}_vs_{s2}"] = frac
        max_pair_eq_frac = max(max_pair_eq_frac, frac)
    return {
        "max_pair_exact_match_fraction": max_pair_eq_frac,
        "pair_exact_match_fractions": pair_fracs,
        "distinct_ok": max_pair_eq_frac < 0.01,
    }


def _evaluate_s1(
    audit_f1: list[dict[str, str]],
    px_early_f1: np.ndarray,
    *,
    tol_rad: float,
) -> dict:
    """S1 exact reflection-coupling audit strictly on endpoint_redraws == 0 mask."""
    ep_redr = np.array([int(r["endpoint_redraws"]) for r in audit_f1], dtype=int)
    mask = ep_redr == 0
    per_class_max: dict[str, float] = {}
    r0_vals: list[float] = []
    ref_y0: list[float] = []
    ref_y1: list[float] = []
    ref_y2: list[float] = []
    ref_y3: list[float] = []
    kept_idx: list[int] = []
    for idx, r in enumerate(audit_f1):
        if not mask[idx]:
            continue
        kept_idx.append(idx)
        W = 4.0 * float(r["h"])
        start = float(r["start"])
        T = float(r["T"])
        gain = float(r["gain"])
        offset = float(r["offset"])
        lbl = r["label"]
        c_sym = 2.0 * start + W
        r0 = c_sym - float(r["tend"])
        r1 = c_sym - float(r["early_t2"])
        r2 = c_sym - float(r["early_t1"])
        r3 = c_sym - float(r["t0"])
        r0_vals.append(r0)
        ref_y0.append(observe_noiseless(lbl, r0, T, gain, offset))
        ref_y1.append(observe_noiseless(lbl, r1, T, gain, offset))
        ref_y2.append(observe_noiseless(lbl, r2, T, gain, offset))
        ref_y3.append(observe_noiseless(lbl, r3, T, gain, offset))

    if not kept_idx:
        raise ValueError("S1 mask (endpoint_redraws == 0) selected zero trajectories")
    _, _, px_ref = compute_angles(
        np.asarray(ref_y0, dtype=float),
        np.asarray(ref_y1, dtype=float),
        np.asarray(ref_y2, dtype=float),
        np.asarray(ref_y3, dtype=float),
    )
    errs = np.abs(px_early_f1[kept_idx] - px_ref)
    all_finite = bool(np.isfinite(errs).all())
    max_err = float(np.max(errs)) if all_finite else float("inf")
    for lbl in LABELS:
        sub = [errs[pos] for pos, orig_i in enumerate(kept_idx) if audit_f1[orig_i]["label"] == lbl]
        per_class_max[lbl] = float(np.max(sub)) if sub else 0.0

    interior_redraws = {f"{s}_redraws": int(sum(int(r[f"{s}_redraws"]) for r in audit_f1)) for s in SCHEDULE_ORDER}
    interior_redraw_rows = {
        f"{s}_redraw_rows": int(sum(int(r[f"{s}_redraws"]) > 0 for r in audit_f1)) for s in SCHEDULE_ORDER
    }
    return {
        "mask_rule": "endpoint_redraws == 0",
        "evaluated_trajectories": len(kept_idx),
        "excluded_endpoint_redraw_rows": int((~mask).sum()),
        "endpoint_redraws_total": int(ep_redr.sum()),
        "reflected_r0_nonneg_count": int(sum(v >= 0.0 for v in r0_vals)),
        "interior_redraws_total": interior_redraws,
        "interior_redraw_rows": interior_redraw_rows,
        "all_finite": all_finite,
        "max_abs_err_rad": max_err,
        "per_class_max_abs_err_rad": per_class_max,
        "tolerance_rad": tol_rad,
        "passed": bool(all_finite and max_err <= tol_rad),
    }


def _evaluate_s2(
    audit_rows: list[dict[str, str]],
    px_early: np.ndarray,
    px_late: np.ndarray,
    *,
    bonferroni_alpha: float,
) -> dict:
    """S2 calibrated 50/50 split-half independent KS + full-sample descriptive KS/IQR/SD."""
    cells: list[dict] = []
    by_cell: dict[tuple[str, str, str], list[int]] = {}
    for i, r in enumerate(audit_rows):
        by_cell.setdefault((r["label"], r["h"], r["sigma"]), []).append(i)

    sig_count = 0
    min_p = 1.0
    iqr_ratios: list[float] = []
    for key in sorted(by_cell):
        idx = np.array(by_cell[key], dtype=int)
        halves = np.array([int(audit_rows[i]["ks_half"]) for i in idx], dtype=int)
        h0 = idx[halves == 0]
        h1 = idx[halves == 1]
        if len(h0) != len(h1) or len(h0) == 0:
            raise ValueError(f"Unbalanced ks_half in cell {key}: {len(h0)} vs {len(h1)}")
        split_d, split_p = ks_2samp_exact(px_early[h0], px_late[h1])
        full_d, _ = ks_2samp_exact(px_early[idx], px_late[idx])
        e_fin = px_early[idx][np.isfinite(px_early[idx])]
        l_fin = px_late[idx][np.isfinite(px_late[idx])]
        iqr_e = float(np.percentile(e_fin, 75) - np.percentile(e_fin, 25))
        iqr_l = float(np.percentile(l_fin, 75) - np.percentile(l_fin, 25))
        sd_e = float(np.std(e_fin, ddof=1))
        sd_l = float(np.std(l_fin, ddof=1))
        r_iqr = (iqr_l / iqr_e) if iqr_e > 0.0 else float("nan")
        r_sd = (sd_l / sd_e) if sd_e > 0.0 else float("nan")
        is_sig = bool(split_p < bonferroni_alpha)
        if is_sig:
            sig_count += 1
        min_p = min(min_p, split_p)
        if math.isfinite(r_iqr):
            iqr_ratios.append(r_iqr)
        cells.append(
            {
                "label": key[0],
                "h": float(key[1]),
                "sigma": float(key[2]),
                "n_half_early": len(h0),
                "n_half_late": len(h1),
                "n_full": len(idx),
                "split_ks_stat": split_d,
                "split_ks_p_value": split_p,
                "bonferroni_significant": is_sig,
                "full_ks_stat_descriptive": full_d,
                "iqr_ratio_late_over_early": r_iqr,
                "sd_ratio_late_over_early": r_sd,
            }
        )
    return {
        "bonferroni_alpha": bonferroni_alpha,
        "cells_tested": len(cells),
        "bonferroni_significant_count": sig_count,
        "min_split_ks_p_value": min_p,
        "iqr_ratio_range": [min(iqr_ratios), max(iqr_ratios)] if iqr_ratios else [float("nan"), float("nan")],
        "cells": cells,
    }


def score_run(
    shared: Path,
    private: Path,
    pred_dir: Path,
    out: Path,
    *,
    verify_freeze: bool = True,
    fits: tuple[str, ...] = FITS,
    expected_track_a_per_stratum: int | None = None,
    expected_track_b_per_stratum: int | None = None,
) -> dict:
    commitment = freeze() if verify_freeze else "dry-run-unfrozen"
    pred_seals = load(pred_dir / "prediction-seal.json")
    data_seals = load(shared / "data-seal.json")
    custody = load(private / "custody-seal.json")

    if verify_freeze and custody["source"] != commitment:
        raise ValueError("Custody source commitment mismatch")
    if data_seals != custody["public"]:
        raise ValueError("Shared data-seal does not match custody public record")

    expected_pred_keys = {f"trackA_{ep}_{ft}" for ep, _ in TRACK_A_ENDPOINTS for ft in fits} | {
        f"trackB_{ft}" for ft in fits
    }
    if set(pred_seals) != expected_pred_keys:
        raise ValueError(f"Prediction manifest keys mismatch: {sorted(pred_seals)} vs {sorted(expected_pred_keys)}")
    for key, digest in pred_seals.items():
        if sha(pred_dir / f"pred-{key}.csv.gz") != digest:
            raise ValueError(f"Prediction checksum mismatch for {key}")
    for key in ("trackA_f0_blind", "trackA_f1_blind", "trackB_blind"):
        if data_seals[key] != sha(shared / f"{key}.csv.gz"):
            raise ValueError(f"Public blind checksum mismatch for {key}")
        if custody["audit"][key] != sha(private / f"{key}-audit.csv.gz"):
            raise ValueError(f"Private blind audit checksum mismatch for {key}")

    # Load and align Track A f0 and f1 blind audits by latent ID
    audit_a: dict[str, list[dict[str, str]]] = {}
    angles_a: dict[str, dict[str, dict[str, np.ndarray]]] = {}
    distinct_a: dict[str, dict] = {}
    for ep_name, f_val in TRACK_A_ENDPOINTS:
        key = f"trackA_{ep_name}_blind"
        rows = sorted(read_csv(private / f"{key}-audit.csv.gz", TRACK_A_AUDIT), key=lambda r: r["latent"])
        pub_rows = read_csv(shared / f"{key}.csv.gz", TRACK_A_PUBLIC)
        pub_by_id = {r["id"]: r for r in pub_rows}
        if set(pub_by_id) != {r["id"] for r in rows}:
            raise ValueError(f"Public/audit ID mismatch for {key}")
        if any(abs(float(r["f"]) - f_val) > 1e-12 for r in rows):
            raise ValueError(f"Wrong f value in {key}")
        audit_a[ep_name] = rows
        angles_a[ep_name] = _reconstruct_and_verify(rows, pub_by_id, include_cross=True)
        distinct_a[ep_name] = _check_distinct_interior_streams(rows, endpoint=ep_name)

    # Verify exact latent pairing across Track A f0 and f1
    shared_cols = ("latent", "h", "sigma", "label", "ks_half", "T", "gain", "offset", "start")
    if len(audit_a["f0"]) != len(audit_a["f1"]):
        raise ValueError("Track A f0 and f1 latent count mismatch")
    for r0, r1 in zip(audit_a["f0"], audit_a["f1"], strict=True):
        if any(r0[c] != r1[c] for c in shared_cols):
            raise ValueError(f"Latent parameter mismatch across f0/f1 for {r0['latent']}")

    strata_a_all = [(r["h"], r["sigma"], r["label"]) for r in audit_a["f0"]]
    counts_a = Counter(strata_a_all)
    if len(counts_a) != 27 or len(set(counts_a.values())) != 1:
        raise ValueError(f"Track A stratum balance broken: {counts_a}")
    per_stratum_a = next(iter(counts_a.values()))
    if expected_track_a_per_stratum is not None and per_stratum_a != expected_track_a_per_stratum:
        raise ValueError(f"Track A stratum size {per_stratum_a} != expected {expected_track_a_per_stratum}")

    # Verify exact 50/50 ks_half balance per Track A cell
    ks_balance_ok = True
    for key in counts_a:
        hs = [int(r["ks_half"]) for r in audit_a["f0"] if (r["h"], r["sigma"], r["label"]) == key]
        if Counter(hs) != {0: per_stratum_a // 2, 1: per_stratum_a // 2}:
            ks_balance_ok = False

    # Load Track A predictions aligned to latent-sorted audit order
    labels_a = np.array([LABELS.index(r["label"]) for r in audit_a["f0"]], dtype=np.int8)
    hits_a: dict[str, np.ndarray] = {}
    for ep_name, _ in TRACK_A_ENDPOINTS:
        ids_ep = [r["id"] for r in audit_a[ep_name]]
        pred_list = []
        for ft in fits:
            p_rows = {
                r["id"]: r for r in read_csv(pred_dir / f"pred-trackA_{ep_name}_{ft}.csv.gz", ("id", *TRACK_A_ARMS))
            }
            if set(p_rows) != set(ids_ep):
                raise ValueError(f"Prediction ID mismatch for trackA_{ep_name}_{ft}")
            pred_list.append([[LABELS.index(p_rows[i][arm]) for arm in TRACK_A_ARMS] for i in ids_ep])
        p_arr = np.asarray(pred_list, dtype=np.int8)
        hits_a[ep_name] = (p_arr == labels_a[None, :, None]).astype(np.int8)

    # S1 & S2
    s1 = _evaluate_s1(audit_a["f1"], angles_a["f1"]["early"]["px"], tol_rad=PROD_SETTINGS["s1_tol_rad"])
    s2 = {
        ep_name: _evaluate_s2(
            audit_a[ep_name],
            angles_a[ep_name]["early"]["px"],
            angles_a[ep_name]["late"]["px"],
            bonferroni_alpha=PROD_SETTINGS["s2_bonferroni_alpha"],
        )
        for ep_name, _ in TRACK_A_ENDPOINTS
    }

    # Primary mask: h == 0.35
    h_vals_a = np.array([float(r["h"]) for r in audit_a["f0"]], dtype=float)
    sig_vals_a = np.array([float(r["sigma"]) for r in audit_a["f0"]], dtype=float)
    m35 = np.isclose(h_vals_a, PROD_SETTINGS["primary_h"])
    if expected_track_a_per_stratum is not None and int(m35.sum()) != 9 * expected_track_a_per_stratum:
        raise ValueError(f"Primary h=0.35 latent count mismatch: {int(m35.sum())}")
    strata_35 = [(audit_a["f0"][i]["sigma"], audit_a["f0"][i]["label"]) for i in np.flatnonzero(m35)]

    # Track A arm indices: 0=equal_both, 1=early_both, 2=middle_both, 3=late_both, 4=early_cross, 5=late_cross
    el_f0_35 = hits_a["f0"][:, m35, 1] - hits_a["f0"][:, m35, 3]
    el_f1_35 = hits_a["f1"][:, m35, 1] - hits_a["f1"][:, m35, 3]
    primary_mat = el_f0_35 - el_f1_35
    primary_stats = stratified_wald(primary_mat, strata_35, alpha=0.05, fits=fits)

    # Track A K1-K4 (simultaneous 95% CIs via Bonferroni for 4 contrasts, plus nominal 95% CIs)
    k_alpha_sim = 0.05 / PROD_SETTINGS["k_family_size"]
    k_mats = {
        "K1_eq_swap_interaction": (hits_a["f1"][:, m35, 0] - hits_a["f1"][:, m35, 1])
        - (hits_a["f0"][:, m35, 0] - hits_a["f0"][:, m35, 1]),
        "K2_pure_clock_equal_minus_early": hits_a["f1"][:, m35, 0] - hits_a["f1"][:, m35, 1],
        "K3_pure_clock_early_minus_late": el_f1_35,
        "K4_pure_clock_equal_minus_middle": hits_a["f1"][:, m35, 0] - hits_a["f1"][:, m35, 2],
    }
    k_secondary = {}
    for k_name, mat in k_mats.items():
        sim = stratified_wald(mat, strata_35, alpha=k_alpha_sim, fits=fits)
        nom = stratified_wald(mat, strata_35, alpha=0.05, fits=fits)
        k_secondary[k_name] = {
            **nom,
            "ci95_nominal_pp": nom["ci_pp"],
            "ci95_simultaneous_pp": sim["ci_pp"],
            "z_simultaneous": sim["z"],
        }

    # Descriptive unsaturated sweet spot (h=0.35, sigma=0.005) for K2 / ordering
    m35_005 = m35 & np.isclose(sig_vals_a, 0.005)
    strata_35_005 = [(audit_a["f0"][i]["label"],) for i in np.flatnonzero(m35_005)]
    sweet_spot = {
        "f0_accuracy_pct": {
            arm: float(100.0 * hits_a["f0"][:, m35_005, idx].mean()) for idx, arm in enumerate(TRACK_A_ARMS)
        },
        "f1_accuracy_pct": {
            arm: float(100.0 * hits_a["f1"][:, m35_005, idx].mean()) for idx, arm in enumerate(TRACK_A_ARMS)
        },
        "f1_equal_minus_early": stratified_wald(
            hits_a["f1"][:, m35_005, 0] - hits_a["f1"][:, m35_005, 1], strata_35_005, alpha=0.05, fits=fits
        ),
        "f1_early_minus_late": stratified_wald(
            hits_a["f1"][:, m35_005, 1] - hits_a["f1"][:, m35_005, 3], strata_35_005, alpha=0.05, fits=fits
        ),
    }

    # S3 scalar cross-ratio classifier contrast
    f1_cross_35 = stratified_wald(hits_a["f1"][:, m35, 4] - hits_a["f1"][:, m35, 5], strata_35, alpha=0.05, fits=fits)
    f0_cross_35 = stratified_wald(hits_a["f0"][:, m35, 4] - hits_a["f0"][:, m35, 5], strata_35, alpha=0.05, fits=fits)
    delta_cross_35 = stratified_wald(
        (hits_a["f0"][:, m35, 4] - hits_a["f0"][:, m35, 5]) - (hits_a["f1"][:, m35, 4] - hits_a["f1"][:, m35, 5]),
        strata_35,
        alpha=0.05,
        fits=fits,
    )
    f1_lo, f1_hi = f1_cross_35["ci_pp"]
    s3_margin = PROD_SETTINGS["s3_equiv_margin_pp"]
    s3 = {
        "h_0_35": {
            "f1_early_minus_late_cross": {
                **f1_cross_35,
                "equivalence_verdict": classify_s3_equivalence(f1_cross_35["ci_pp"], margin_pp=s3_margin),
                "ci_excludes_zero": bool(f1_lo > 0.0 or f1_hi < 0.0),
                "compatible_with_original_forecast": bool(
                    (f1_lo <= 0.0 <= f1_hi) or abs(f1_cross_35["estimate_pp"]) <= s3_margin
                ),
            },
            "f0_early_minus_late_cross": f0_cross_35,
            "delta_end_cross": delta_cross_35,
        },
        "all_h_descriptive": {
            "f1_early_minus_late_cross": stratified_wald(
                hits_a["f1"][:, :, 4] - hits_a["f1"][:, :, 5], strata_a_all, alpha=0.05, fits=fits
            ),
            "f0_early_minus_late_cross": stratified_wald(
                hits_a["f0"][:, :, 4] - hits_a["f0"][:, :, 5], strata_a_all, alpha=0.05, fits=fits
            ),
        },
    }

    # Load and score Track B (7-fraction mixed-f ladder)
    audit_b = sorted(read_csv(private / "trackB_blind-audit.csv.gz", TRACK_B_AUDIT), key=lambda r: r["latent"])
    pub_b_by_id = {r["id"]: r for r in read_csv(shared / "trackB_blind.csv.gz", TRACK_B_PUBLIC)}
    if set(pub_b_by_id) != {r["id"] for r in audit_b}:
        raise ValueError("Public/audit ID mismatch for trackB_blind")
    _reconstruct_and_verify(audit_b, pub_b_by_id, include_cross=False)
    strata_b_all = [(r["h"], r["sigma"], r["f"], r["label"]) for r in audit_b]
    counts_b = Counter(strata_b_all)
    if len(counts_b) != 27 * len(TRACK_B_FRACTIONS) or len(set(counts_b.values())) != 1:
        raise ValueError(f"Track B stratum balance broken: {len(counts_b)} unique strata")
    per_stratum_b = next(iter(counts_b.values()))
    if expected_track_b_per_stratum is not None and per_stratum_b != expected_track_b_per_stratum:
        raise ValueError(f"Track B stratum size {per_stratum_b} != expected {expected_track_b_per_stratum}")

    ids_b = [r["id"] for r in audit_b]
    labels_b = np.array([LABELS.index(r["label"]) for r in audit_b], dtype=np.int8)
    pred_b_list = []
    for ft in fits:
        p_rows = {r["id"]: r for r in read_csv(pred_dir / f"pred-trackB_{ft}.csv.gz", ("id", *TRACK_B_ARMS))}
        if set(p_rows) != set(ids_b):
            raise ValueError(f"Prediction ID mismatch for trackB_{ft}")
        pred_b_list.append([[LABELS.index(p_rows[i][arm]) for arm in TRACK_B_ARMS] for i in ids_b])
    hits_b = (np.asarray(pred_b_list, dtype=np.int8) == labels_b[None, :, None]).astype(np.int8)

    h_vals_b = np.array([float(r["h"]) for r in audit_b], dtype=float)
    f_vals_b = np.array([float(r["f"]) for r in audit_b], dtype=float)

    def summarize_ladder(h_filter: float | None) -> dict:
        by_f: dict[str, dict] = {}
        for f_target in TRACK_B_FRACTIONS:
            mask = np.isclose(f_vals_b, f_target)
            if h_filter is not None:
                mask = mask & np.isclose(h_vals_b, h_filter)
            sub_strata = [(audit_b[i]["h"], audit_b[i]["sigma"], audit_b[i]["label"]) for i in np.flatnonzero(mask)]
            el_stat = stratified_wald(hits_b[:, mask, 1] - hits_b[:, mask, 3], sub_strata, alpha=0.05, fits=fits)
            by_f[str(f_target)] = {
                "f": f_target,
                "latents": int(mask.sum()),
                "accuracy_pct": {
                    arm: float(100.0 * hits_b[:, mask, idx].mean()) for idx, arm in enumerate(TRACK_B_ARMS)
                },
                "early_minus_late": el_stat,
            }
        ranked = sorted(by_f.values(), key=lambda d: d["early_minus_late"]["estimate_pp"], reverse=True)
        rank_f0 = 1 + next(i for i, d in enumerate(ranked) if math.isclose(d["f"], 0.0))

        def two_sample_diff(fa: str, fb: str) -> dict:
            a_st = by_f[fa]["early_minus_late"]
            b_st = by_f[fb]["early_minus_late"]
            diff = a_st["estimate_pp"] - b_st["estimate_pp"]
            se = math.hypot(a_st["se_pp"], b_st["se_pp"])
            z = NormalDist().inv_cdf(0.975)
            return {"estimate_pp": diff, "se_pp": se, "ci95_pp": [diff - z * se, diff + z * se]}

        return {
            "by_f": by_f,
            "f0_rank_descending_el": rank_f0,
            "f0_minus_f1_el": two_sample_diff("0.0", "1.0"),
            "f0_minus_f0_9_el": two_sample_diff("0.0", "0.9"),
        }

    # Assemble registered validity checks and unique top-down primary verdict
    validity = {
        "commitment_ok": True,
        "seals_ok": True,
        "blind_schema_private_ok": True,
        "raw_reconstruction_ok": True,
        "shared_endpoints_ok": True,
        "distinct_interior_streams_ok": bool(distinct_a["f0"]["distinct_ok"] and distinct_a["f1"]["distinct_ok"]),
        "strata_counts_ok": True,
        "ks_half_balance_ok": ks_balance_ok,
        "s1_reflection_ok": bool(s1["passed"]),
    }
    validity_ok = all(validity.values())
    fit_contrasts = [primary_stats["fit_estimates_pp"][ft] for ft in fits]
    primary_verdict = assign_primary_verdict(validity_ok, primary_stats["ci_pp"], fit_contrasts)
    p_lo, p_hi = primary_stats["ci_pp"]
    prac_margin = PROD_SETTINGS["practical_margin_pp"]

    def track_a_acc(mask: np.ndarray) -> dict[str, dict[str, float]]:
        return {
            ep_name: {arm: float(100.0 * hits_a[ep_name][:, mask, idx].mean()) for idx, arm in enumerate(TRACK_A_ARMS)}
            for ep_name, _ in TRACK_A_ENDPOINTS
        }

    report = {
        "protocol_id": PROD_SETTINGS["protocol_id"],
        "source_sha256": commitment,
        "data_seal_sha256": sha(shared / "data-seal.json"),
        "custody_seal_sha256": sha(private / "custody-seal.json"),
        "prediction_seal_sha256": sha(pred_dir / "prediction-seal.json"),
        "validity": validity,
        "validity_ok": validity_ok,
        "interior_stream_checks": distinct_a,
        "primary_verdict": primary_verdict,
        "primary_track_a_h0_35": {
            "estimand": "Delta_end(h=0.35) = (E-L)_{f=0} - (E-L)_{f=1} [both view, pp]",
            **primary_stats,
            "f0_early_minus_late": stratified_wald(el_f0_35, strata_35, alpha=0.05, fits=fits),
            "f1_early_minus_late": stratified_wald(el_f1_35, strata_35, alpha=0.05, fits=fits),
            "accuracy_pct": track_a_acc(m35),
        },
        "separately_labeled_findings": {
            "practical_threshold_0_30_pp": {
                "margin_pp": prac_margin,
                "u95_ge_margin": bool(p_hi >= prac_margin),
                "l95_gt_margin": bool(p_lo > prac_margin),
            },
            "K1_to_K4_h0_35": k_secondary,
            "S1_reflection_audit": s1,
            "S2_split_half_ks": s2,
            "S3_scalar_cross_classifier": s3,
            "track_b_7f_ladder": {
                "h_0_35": summarize_ladder(PROD_SETTINGS["primary_h"]),
                "all_h": summarize_ladder(None),
            },
            "descriptive_subgroups": {
                "track_a_h0_35_sigma0_005": sweet_spot,
                "track_a_all_h_accuracy_pct": track_a_acc(np.ones(len(audit_a["f0"]), dtype=bool)),
                "track_a_f0_redraws": {
                    "endpoint_redraws": int(sum(int(r["endpoint_redraws"]) for r in audit_a["f0"])),
                    **{f"{s}_redraws": int(sum(int(r[f"{s}_redraws"]) for r in audit_a["f0"])) for s in SCHEDULE_ORDER},
                },
            },
        },
    }
    dump(out, report)
    return report


def run(shared: Path, private: Path, pred_dir: Path, out: Path) -> dict:
    report = score_run(
        shared,
        private,
        pred_dir,
        out,
        verify_freeze=True,
        fits=FITS,
        expected_track_a_per_stratum=PROD_SETTINGS["trackA_blind_per_stratum"],
        expected_track_b_per_stratum=PROD_SETTINGS["trackB_blind_per_stratum"],
    )
    print(report["primary_verdict"], report["primary_track_a_h0_35"]["estimate_pp"], flush=True)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("shared", "private", "predictions", "output"):
        ap.add_argument(arg, type=Path)
    args = ap.parse_args()
    run(args.shared, args.private, args.predictions, args.output)
