"""Deterministic equation-based separation and breakdown analysis for R36 timing geometry.

Evaluates the four schedules (1:1:1, 1:2:2, 2:1:2, 2:2:1) at fixed window W = 4h
using ONLY the exact motion laws, generator prior supports, and first-order
full-covariance noise propagation (including shared-reading off-diagonal covariance
and distinct clock vs readout variance). Zero Monte Carlo simulation or empirical
classifier scores are used.

Metrics computed on deterministic Gauss-Legendre quadrature over (log T, start, log gain):
  M1 (Primary): Profiled 2D Mahalanobis distance d_{A->B}(theta) in (phi1, phi2) using
      exact Sigma_phi = J_phi Sigma_y J_phi^T, minimizing over competing law B's exact
      generator support (lambda in [W/1.4, W/0.7] for exp; mu in [W/2.6, W/0.9] for accel;
      fixed point for coast), and Gaussian pairwise error proxy Phi(-d/2).
  M2 (Curvature-only check): 1D cross-ratio SNR |log X_A - log X_B| / SD(log X_A)
      (isolates pure third-derivative / Möbius-invariance breaking without support endpoints).
  M3 (Unbounded-support check): Same as M1 but allowing competing lambda, mu in (0, inf)
      to quantify how much separation comes from finite prior-support clipping vs pure curve gap.
  M4 (Shared-parameter check): Single shared (T, s, g) midpoint check (explicitly flagged as
      insufficient for identifiability, reported for diagnostic comparison per brief).
  M5 (Breakdown bounds): Worst-gap relative SD (SD(g_k)/E[g_k]), gap sign-flip probability
      P(g_k <= 0), timestamp-crossing probability P(t_{k-1} >= t_k), second-order clock
      nonlinearity |p''/p'| s_t / 2, and finite-support boundary-hit fraction.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

SCHEDULES: dict[str, tuple[float, float, float]] = {
    "1:1:1": (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
    "1:2:2": (1.0 / 5.0, 2.0 / 5.0, 2.0 / 5.0),
    "2:1:2": (2.0 / 5.0, 1.0 / 5.0, 2.0 / 5.0),
    "2:2:1": (2.0 / 5.0, 2.0 / 5.0, 1.0 / 5.0),
}
SCHEDULE_NAMES = ("1:1:1", "1:2:2", "2:1:2", "2:2:1")

H_VALUES = (0.1, 0.35, 1.0)
SIGMAS = (0.001, 0.005, 0.02)
F_VALUES = (0.1, 0.25, 0.5, 0.75, 0.9)
WINDOW_MULT = 4.0

T_MIN, T_MAX = 0.7, 1.4
G_MIN, G_MAX = 0.8, 1.25
S_MIN, S_MAX = 0.2, 1.2

# Quadrature order per prior dimension (8 x 8 x 6 = 384 exact Gauss-Legendre nodes)
N_T = 8
N_S = 8
N_G = 6


def norm_cdf(x: np.ndarray | float) -> np.ndarray | float:
    if isinstance(x, np.ndarray):
        from math import erfc
        vec_erfc = np.vectorize(erfc)
        return 0.5 * vec_erfc(-x / math.sqrt(2.0))
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def gauss_legendre_interval(a: float, b: float, n: int) -> tuple[np.ndarray, np.ndarray]:
    xs, ws = np.polynomial.legendre.leggauss(n)
    pts = 0.5 * (b - a) * xs + 0.5 * (b + a)
    wts = 0.5 * ws  # normalized to sum to 1 (expectation over Uniform(a, b))
    return pts, wts


def phi_curve_accel(deltas: tuple[float, float, float], mu: np.ndarray) -> np.ndarray:
    d1, d2, d3 = deltas
    a, b = d1, d1 + d2
    r1 = (d2 / d1) / (1.0 + b * mu)
    r2 = (d3 / d2) * (1.0 + a * mu) / (1.0 + mu)
    return np.column_stack((np.arctan(r1), np.arctan(r2)))


def phi_curve_exp(deltas: tuple[float, float, float], lam: np.ndarray) -> np.ndarray:
    d1, d2, d3 = deltas
    e1 = -np.expm1(-d1 * lam)
    e2 = -np.expm1(-d2 * lam)
    e3 = -np.expm1(-d3 * lam)
    r1 = np.exp(-d1 * lam) * e2 / e1
    r2 = np.exp(-d2 * lam) * e3 / e2
    return np.column_stack((np.arctan(r1), np.arctan(r2)))


def eval_law_state(
    law: str,
    deltas: tuple[float, float, float],
    W: float,
    T: np.ndarray,
    s: np.ndarray,
    g: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (u, v, w), slopes (N, 4), second_deriv_ratio |p''/p'| (N, 4), phi (N, 2), logX (N,)."""
    d1, d2, d3 = deltas
    taus = np.array([0.0, d1, d1 + d2, 1.0])
    # ts shape (N, 4)
    ts = s[:, None] + W * taus[None, :]
    T_col = T[:, None]
    g_col = g[:, None]

    if law == "coast":
        u = g * (d1 * W)
        v = g * (d2 * W)
        w = g * (d3 * W)
        slopes = np.broadcast_to(g_col, ts.shape).copy()
        d2_ratio = np.zeros_like(ts)
    elif law == "accel":
        B = T + s
        # Exact cancellation-free differences: g * T^2 * d_k * W / ((T + t_{k-1})(T + t_k))
        denom = T_col + ts
        u = g * (T**2) * (d1 * W) / (denom[:, 0] * denom[:, 1])
        v = g * (T**2) * (d2 * W) / (denom[:, 1] * denom[:, 2])
        w = g * (T**2) * (d3 * W) / (denom[:, 2] * denom[:, 3])
        slopes = g_col * (T_col**2) / (denom**2)
        d2_ratio = 2.0 / denom
        _ = B
    elif law == "exp":
        # Exact cancellation-free differences: g * T * exp(-t_{k-1}/T) * (-expm1(-d_k*W/T))
        u = g * T * np.exp(-ts[:, 0] / T) * (-np.expm1(-d1 * W / T))
        v = g * T * np.exp(-ts[:, 1] / T) * (-np.expm1(-d2 * W / T))
        w = g * T * np.exp(-ts[:, 2] / T) * (-np.expm1(-d3 * W / T))
        slopes = g_col * np.exp(-ts / T_col)
        d2_ratio = 1.0 / T_col * np.ones_like(ts)
    else:
        raise ValueError(law)

    phi = np.column_stack((np.arctan2(v, u), np.arctan2(w, v)))
    X = (u + v) * (v + w) / (v * (u + v + w))
    logX = np.log(X)
    gaps = np.column_stack((u, v, w))
    return gaps, slopes, d2_ratio, phi, logX


def compute_phi_cov_inv_and_logx_sd(
    gaps: np.ndarray,
    slopes: np.ndarray,
    sigma: float,
    f: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute exact 2x2 Sigma_phi, its inverse, logX SD, and per-gap variance (N, 3)."""
    u, v, w = gaps[:, 0], gaps[:, 1], gaps[:, 2]
    st2 = (sigma**2) * f
    sy2 = (sigma**2) * (1.0 - f)
    # v_k shape (N, 4): independent variance of each reading y_k
    vk = (slopes**2) * st2 + sy2

    uv2 = u * u + v * v
    vw2 = v * v + w * w

    s11 = (v * v * vk[:, 0] + ((u + v) ** 2) * vk[:, 1] + u * u * vk[:, 2]) / (uv2**2)
    s22 = (w * w * vk[:, 1] + ((v + w) ** 2) * vk[:, 2] + v * v * vk[:, 3]) / (vw2**2)
    s12 = -((u + v) * w * vk[:, 1] + u * (v + w) * vk[:, 2]) / (uv2 * vw2)

    det = s11 * s22 - s12 * s12
    # Invert 2x2 analytically: [[s22, -s12], [-s12, s11]] / det
    inv11 = s22 / det
    inv22 = s11 / det
    inv12 = -s12 / det

    cov = np.stack((s11, s12, s22), axis=1)
    cov_inv = np.stack((inv11, inv12, inv22), axis=1)

    # Exact gradient of log(X) w.r.t. (y0, y1, y2, y3)
    uv = u + v
    vw = v + w
    uvw = u + v + w
    gx0 = -w / (uv * uvw)
    gx1 = w / (v * vw)
    gx2 = -u / (v * uv)
    gx3 = u / (vw * uvw)
    var_logx = gx0 * gx0 * vk[:, 0] + gx1 * gx1 * vk[:, 1] + gx2 * gx2 * vk[:, 2] + gx3 * gx3 * vk[:, 3]
    sd_logx = np.sqrt(var_logx)

    # Per-gap variance Var(y_k - y_{k-1}) = v_{k-1} + v_k
    gap_var = np.column_stack((vk[:, 0] + vk[:, 1], vk[:, 1] + vk[:, 2], vk[:, 2] + vk[:, 3]))
    return cov, cov_inv, sd_logx, gap_var


def min_mahalanobis_to_curve(
    phi_src: np.ndarray,
    cov_inv: np.ndarray,
    curve_pts: np.ndarray,
    param_grid: np.ndarray,
    curve_fn,
    deltas: tuple[float, float, float],
    lo: float,
    hi: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Minimize Mahalanobis distance from each phi_src (N, 2) to 1D curve on [lo, hi].

    Uses dense grid bracketing (M=601) followed by golden-section refinement (24 steps)
    around each node's best bracket for ~1e-8 parameter accuracy.
    Returns (d_min (N,), param_star (N,), hit_boundary (N,) bool).
    """
    # Coarse grid evaluation: (N, M)
    d1 = phi_src[:, None, 0] - curve_pts[None, :, 0]
    d2 = phi_src[:, None, 1] - curve_pts[None, :, 1]
    inv11 = cov_inv[:, 0:1]
    inv12 = cov_inv[:, 1:2]
    inv22 = cov_inv[:, 2:3]
    dist2 = inv11 * d1 * d1 + 2.0 * inv12 * d1 * d2 + inv22 * d2 * d2
    best_idx = np.argmin(dist2, axis=1)

    m_grid = len(param_grid)
    left_idx = np.maximum(best_idx - 1, 0)
    right_idx = np.minimum(best_idx + 1, m_grid - 1)
    a = param_grid[left_idx].copy()
    b = param_grid[right_idx].copy()

    # Vectorized golden-section refinement on [a, b]
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c = b - gr * (b - a)
    d = a + gr * (b - a)

    def eval_dist2(p: np.ndarray) -> np.ndarray:
        pts = curve_fn(deltas, p)
        e1 = phi_src[:, 0] - pts[:, 0]
        e2 = phi_src[:, 1] - pts[:, 1]
        return cov_inv[:, 0] * e1 * e1 + 2.0 * cov_inv[:, 1] * e1 * e2 + cov_inv[:, 2] * e2 * e2

    fc = eval_dist2(c)
    fd = eval_dist2(d)
    for _ in range(28):
        move_left = fc < fd
        b = np.where(move_left, d, b)
        a = np.where(move_left, a, c)
        d_new = np.where(move_left, c, a + gr * (b - a))
        c_new = np.where(move_left, b - gr * (b - a), d)
        fd_new = np.where(move_left, fc, eval_dist2(d_new))
        fc_new = np.where(move_left, eval_dist2(c_new), fd)
        c, d, fc, fd = c_new, d_new, fc_new, fd_new

    p_star = 0.5 * (a + b)
    d2_star = eval_dist2(p_star)
    # Also check exact endpoints lo, hi in case minimum sits strictly on boundary
    for bound in (lo, hi):
        p_b = np.full_like(p_star, bound)
        d2_b = eval_dist2(p_b)
        better = d2_b < d2_star
        d2_star = np.where(better, d2_b, d2_star)
        p_star = np.where(better, p_b, p_star)

    hit_boundary = (np.abs(p_star - lo) < 1e-6 * (hi - lo)) | (np.abs(p_star - hi) < 1e-6 * (hi - lo))
    return np.sqrt(np.maximum(d2_star, 0.0)), p_star, hit_boundary


def mahalanobis_to_point(
    phi_src: np.ndarray,
    cov_inv: np.ndarray,
    target_pt: tuple[float, float],
) -> np.ndarray:
    e1 = phi_src[:, 0] - target_pt[0]
    e2 = phi_src[:, 1] - target_pt[1]
    d2 = cov_inv[:, 0] * e1 * e1 + 2.0 * cov_inv[:, 1] * e1 * e2 + cov_inv[:, 2] * e2 * e2
    return np.sqrt(np.maximum(d2, 0.0))


def build_prior_quadrature() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """3D Gauss-Legendre tensor product over log(T), start, log(gain)."""
    logT_pts, wT = gauss_legendre_interval(math.log(T_MIN), math.log(T_MAX), N_T)
    s_pts, wS = gauss_legendre_interval(S_MIN, S_MAX, N_S)
    logG_pts, wG = gauss_legendre_interval(math.log(G_MIN), math.log(G_MAX), N_G)

    TT, SS, GG = np.meshgrid(np.exp(logT_pts), s_pts, np.exp(logG_pts), indexing="ij")
    WT, WS, WG = np.meshgrid(wT, wS, wG, indexing="ij")
    T_flat = TT.ravel()
    s_flat = SS.ravel()
    g_flat = GG.ravel()
    w_flat = (WT * WS * WG).ravel()
    assert abs(float(w_flat.sum()) - 1.0) < 1e-14
    return T_flat, s_flat, g_flat, w_flat


def run_all() -> dict:
    T_q, s_q, g_q, w_q = build_prior_quadrature()

    results: dict = {
        "quadrature": {"N_T": N_T, "N_S": N_S, "N_G": N_G, "total_nodes": len(w_q)},
        "cells": {},
        "by_h_aggregate": {},
        "by_sigma_aggregate": {},
        "by_f_aggregate": {},
        "overall_aggregate": {},
        "shared_parameter_diagnostic": {},
        "curve_sagitta_and_bandwidth": {},
    }

    # Pre-evaluate noiseless states per (h, schedule, law)
    states: dict = {}
    for h in H_VALUES:
        W = WINDOW_MULT * h
        for sname, deltas in SCHEDULES.items():
            for law in ("coast", "accel", "exp"):
                states[(h, sname, law)] = eval_law_state(law, deltas, W, T_q, s_q, g_q)

    # Precompute 1D curve grids per (h, schedule)
    curves: dict = {}
    for h in H_VALUES:
        W = WINDOW_MULT * h
        lam_lo, lam_hi = W / T_MAX, W / T_MIN
        mu_lo, mu_hi = W / (T_MAX + S_MAX), W / (T_MIN + S_MIN)
        lam_grid = np.linspace(lam_lo, lam_hi, 601)
        mu_grid = np.linspace(mu_lo, mu_hi, 601)
        # Unbounded grids (for M3 diagnostic): span far past any local projection
        lam_unb = np.concatenate((np.geomspace(1e-4, lam_lo, 120, endpoint=False), lam_grid, np.geomspace(lam_hi, max(25.0, 4.0 * lam_hi), 180)[1:]))
        mu_unb = np.concatenate((np.geomspace(1e-4, mu_lo, 120, endpoint=False), mu_grid, np.geomspace(mu_hi, max(40.0, 6.0 * mu_hi), 180)[1:]))
        for sname, deltas in SCHEDULES.items():
            d1, d2, d3 = deltas
            coast_pt = (math.atan(d2 / d1), math.atan(d3 / d2))
            chi = 1.0 + (d1 * d3) / d2
            curves[(h, sname)] = {
                "coast_pt": coast_pt,
                "log_chi": math.log(chi),
                "lam_lo": lam_lo,
                "lam_hi": lam_hi,
                "mu_lo": mu_lo,
                "mu_hi": mu_hi,
                "lam_grid": lam_grid,
                "mu_grid": mu_grid,
                "phi_exp_grid": phi_curve_exp(deltas, lam_grid),
                "phi_accel_grid": phi_curve_accel(deltas, mu_grid),
                "lam_unb": lam_unb,
                "mu_unb": mu_unb,
                "phi_exp_unb": phi_curve_exp(deltas, lam_unb),
                "phi_accel_unb": phi_curve_accel(deltas, mu_unb),
                "logX_exp_min": float(np.log(1.0 + (math.sinh(d1 * lam_hi / 2.0) * math.sinh(d3 * lam_hi / 2.0)) / (math.sinh(d2 * lam_hi / 2.0) * math.sinh(lam_hi / 2.0)))),
                "logX_exp_max": float(np.log(1.0 + (math.sinh(d1 * lam_lo / 2.0) * math.sinh(d3 * lam_lo / 2.0)) / (math.sinh(d2 * lam_lo / 2.0) * math.sinh(lam_lo / 2.0)))),
            }

    # Curve sagitta / spread diagnostic (relevant to pooled global KDE bandwidth in predict.py)
    for h in H_VALUES:
        results["curve_sagitta_and_bandwidth"][str(h)] = {}
        for sname in SCHEDULE_NAMES:
            cinfo = curves[(h, sname)]
            entry = {}
            for law in ("accel", "exp"):
                pts = states[(h, sname, law)][3]  # phi (N, 2)
                mean_p = (w_q[:, None] * pts).sum(axis=0)
                centered = pts - mean_p
                cov_m = (centered.T * w_q) @ centered
                eigvals = np.linalg.eigvalsh(cov_m)
                entry[law] = {
                    "major_sd": float(math.sqrt(max(eigvals[1], 0.0))),
                    "minor_sd_sagitta": float(math.sqrt(max(eigvals[0], 0.0))),
                    "span_phi1": float(pts[:, 0].max() - pts[:, 0].min()),
                    "span_phi2": float(pts[:, 1].max() - pts[:, 1].min()),
                }
            results["curve_sagitta_and_bandwidth"][str(h)][sname] = entry

    # Main 45-cell loop
    for h in H_VALUES:
        W = WINDOW_MULT * h
        for sigma in SIGMAS:
            for f in F_VALUES:
                cell_key = f"h={h}_sigma={sigma}_f={f}"
                results["cells"][cell_key] = {}
                st = sigma * math.sqrt(f)

                for sname in SCHEDULE_NAMES:
                    deltas = SCHEDULES[sname]
                    cinfo = curves[(h, sname)]

                    # Compute timestamp-crossing probability (independent of law/theta)
                    # Gap k crosses if eps_{t,k-1} - eps_{t,k} >= d_k * W, SD = sqrt(2) * st
                    gap_cross_probs = [
                        float(norm_cdf(-(dk * W) / (math.sqrt(2.0) * st))) if st > 0 else 0.0
                        for dk in deltas
                    ]
                    p_any_time_cross_ub = min(1.0, sum(gap_cross_probs))

                    cell_rec: dict = {
                        "p_time_cross_union_ub": p_any_time_cross_ub,
                        "min_gap_over_st": float(min(deltas) * W / st) if st > 0 else float("inf"),
                        "classes": {},
                    }

                    for law in ("accel", "exp", "coast"):
                        gaps, slopes, d2_ratio, phi, logX = states[(h, sname, law)]
                        _, cov_inv, sd_logx, gap_var = compute_phi_cov_inv_and_logx_sd(gaps, slopes, sigma, f)
                        gap_sd = np.sqrt(gap_var)
                        rel_gap_sd = gap_sd / gaps  # shape (N, 3)
                        worst_rel_gap_sd = rel_gap_sd.max(axis=1)
                        p_gap_flip = norm_cdf(-1.0 / rel_gap_sd)  # P(g_k <= 0) per gap
                        p_any_flip_ub = np.minimum(1.0, p_gap_flip.sum(axis=1))
                        clock_nl_ratio = 0.5 * d2_ratio.max(axis=1) * st

                        if law == "accel":
                            d_vs_exp, _, hit_exp = min_mahalanobis_to_curve(
                                phi, cov_inv, cinfo["phi_exp_grid"], cinfo["lam_grid"],
                                phi_curve_exp, deltas, cinfo["lam_lo"], cinfo["lam_hi"],
                            )
                            d_vs_exp_unb, _, _ = min_mahalanobis_to_curve(
                                phi, cov_inv, cinfo["phi_exp_unb"], cinfo["lam_unb"],
                                phi_curve_exp, deltas, float(cinfo["lam_unb"][0]), float(cinfo["lam_unb"][-1]),
                            )
                            d_vs_coast = mahalanobis_to_point(phi, cov_inv, cinfo["coast_pt"])
                            # 1D cross-ratio separation: accel sits at log_chi; closest exp in support sits at logX_exp_max
                            snr_x_vs_exp = (cinfo["log_chi"] - cinfo["logX_exp_max"]) / sd_logx

                            err_exp = norm_cdf(-0.5 * d_vs_exp)
                            err_exp_unb = norm_cdf(-0.5 * d_vs_exp_unb)
                            err_coast = norm_cdf(-0.5 * d_vs_coast)
                            # Conservative 3-class miss union bound and dominant-competitor proxy
                            d_nearest = np.minimum(d_vs_exp, d_vs_coast)
                            err_nearest = norm_cdf(-0.5 * d_nearest)
                            err_union = np.minimum(1.0, err_exp + err_coast)

                            cell_rec["classes"]["accel"] = {
                                "mean_d_vs_exp": float(np.sum(w_q * d_vs_exp)),
                                "mean_d_vs_exp_unb": float(np.sum(w_q * d_vs_exp_unb)),
                                "mean_d_vs_coast": float(np.sum(w_q * d_vs_coast)),
                                "err_proxy_vs_exp": float(np.sum(w_q * err_exp)),
                                "err_proxy_vs_exp_unb": float(np.sum(w_q * err_exp_unb)),
                                "err_proxy_vs_coast": float(np.sum(w_q * err_coast)),
                                "err_proxy_nearest": float(np.sum(w_q * err_nearest)),
                                "err_proxy_union": float(np.sum(w_q * err_union)),
                                "recall_proxy_nearest": float(1.0 - np.sum(w_q * err_nearest)),
                                "recall_proxy_union": float(1.0 - np.sum(w_q * err_union)),
                                "hit_exp_support_boundary_frac": float(np.sum(w_q * hit_exp)),
                                "mean_snr_x_vs_exp": float(np.sum(w_q * snr_x_vs_exp)),
                                "mean_worst_rel_gap_sd": float(np.sum(w_q * worst_rel_gap_sd)),
                                "max_worst_rel_gap_sd": float(worst_rel_gap_sd.max()),
                                "mean_p_gap_flip_ub": float(np.sum(w_q * p_any_flip_ub)),
                                "mean_clock_nl_ratio": float(np.sum(w_q * clock_nl_ratio)),
                            }

                        elif law == "exp":
                            d_vs_accel, _, hit_accel = min_mahalanobis_to_curve(
                                phi, cov_inv, cinfo["phi_accel_grid"], cinfo["mu_grid"],
                                phi_curve_accel, deltas, cinfo["mu_lo"], cinfo["mu_hi"],
                            )
                            d_vs_accel_unb, _, _ = min_mahalanobis_to_curve(
                                phi, cov_inv, cinfo["phi_accel_unb"], cinfo["mu_unb"],
                                phi_curve_accel, deltas, float(cinfo["mu_unb"][0]), float(cinfo["mu_unb"][-1]),
                            )
                            d_vs_coast = mahalanobis_to_point(phi, cov_inv, cinfo["coast_pt"])
                            # 1D cross-ratio SNR: exact distance from exp's logX to accel's constant log_chi
                            snr_x_vs_accel = (cinfo["log_chi"] - logX) / sd_logx

                            err_accel = norm_cdf(-0.5 * d_vs_accel)
                            err_accel_unb = norm_cdf(-0.5 * d_vs_accel_unb)
                            err_coast = norm_cdf(-0.5 * d_vs_coast)
                            d_nearest = np.minimum(d_vs_accel, d_vs_coast)
                            err_nearest = norm_cdf(-0.5 * d_nearest)
                            err_union = np.minimum(1.0, err_accel + err_coast)

                            cell_rec["classes"]["exp"] = {
                                "mean_d_vs_accel": float(np.sum(w_q * d_vs_accel)),
                                "mean_d_vs_accel_unb": float(np.sum(w_q * d_vs_accel_unb)),
                                "mean_d_vs_coast": float(np.sum(w_q * d_vs_coast)),
                                "err_proxy_vs_accel": float(np.sum(w_q * err_accel)),
                                "err_proxy_vs_accel_unb": float(np.sum(w_q * err_accel_unb)),
                                "err_proxy_vs_coast": float(np.sum(w_q * err_coast)),
                                "err_proxy_nearest": float(np.sum(w_q * err_nearest)),
                                "err_proxy_union": float(np.sum(w_q * err_union)),
                                "recall_proxy_nearest": float(1.0 - np.sum(w_q * err_nearest)),
                                "recall_proxy_union": float(1.0 - np.sum(w_q * err_union)),
                                "hit_accel_support_boundary_frac": float(np.sum(w_q * hit_accel)),
                                "mean_snr_x_vs_accel": float(np.sum(w_q * snr_x_vs_accel)),
                                "mean_worst_rel_gap_sd": float(np.sum(w_q * worst_rel_gap_sd)),
                                "max_worst_rel_gap_sd": float(worst_rel_gap_sd.max()),
                                "mean_p_gap_flip_ub": float(np.sum(w_q * p_any_flip_ub)),
                                "mean_clock_nl_ratio": float(np.sum(w_q * clock_nl_ratio)),
                            }

                        else:  # coast
                            d_vs_accel, _, _ = min_mahalanobis_to_curve(
                                phi, cov_inv, cinfo["phi_accel_grid"], cinfo["mu_grid"],
                                phi_curve_accel, deltas, cinfo["mu_lo"], cinfo["mu_hi"],
                            )
                            d_vs_exp, _, _ = min_mahalanobis_to_curve(
                                phi, cov_inv, cinfo["phi_exp_grid"], cinfo["lam_grid"],
                                phi_curve_exp, deltas, cinfo["lam_lo"], cinfo["lam_hi"],
                            )
                            err_accel = norm_cdf(-0.5 * d_vs_accel)
                            err_exp = norm_cdf(-0.5 * d_vs_exp)
                            d_nearest = np.minimum(d_vs_accel, d_vs_exp)
                            err_nearest = norm_cdf(-0.5 * d_nearest)
                            err_union = np.minimum(1.0, err_accel + err_exp)

                            cell_rec["classes"]["coast"] = {
                                "mean_d_vs_accel": float(np.sum(w_q * d_vs_accel)),
                                "mean_d_vs_exp": float(np.sum(w_q * d_vs_exp)),
                                "err_proxy_vs_accel": float(np.sum(w_q * err_accel)),
                                "err_proxy_vs_exp": float(np.sum(w_q * err_exp)),
                                "err_proxy_nearest": float(np.sum(w_q * err_nearest)),
                                "err_proxy_union": float(np.sum(w_q * err_union)),
                                "recall_proxy_nearest": float(1.0 - np.sum(w_q * err_nearest)),
                                "recall_proxy_union": float(1.0 - np.sum(w_q * err_union)),
                                "mean_worst_rel_gap_sd": float(np.sum(w_q * worst_rel_gap_sd)),
                                "max_worst_rel_gap_sd": float(worst_rel_gap_sd.max()),
                                "mean_p_gap_flip_ub": float(np.sum(w_q * p_any_flip_ub)),
                                "mean_clock_nl_ratio": 0.0,
                            }

                    # 3-class macro averages for this cell
                    c_acc = cell_rec["classes"]["accel"]
                    c_exp = cell_rec["classes"]["exp"]
                    c_cst = cell_rec["classes"]["coast"]
                    cell_rec["macro_acc_proxy_nearest"] = (
                        c_acc["recall_proxy_nearest"] + c_exp["recall_proxy_nearest"] + c_cst["recall_proxy_nearest"]
                    ) / 3.0
                    cell_rec["macro_acc_proxy_union"] = (
                        c_acc["recall_proxy_union"] + c_exp["recall_proxy_union"] + c_cst["recall_proxy_union"]
                    ) / 3.0
                    cell_rec["accel_exp_pair_acc_proxy"] = 1.0 - 0.5 * (
                        c_acc["err_proxy_vs_exp"] + c_exp["err_proxy_vs_accel"]
                    )
                    cell_rec["accel_exp_pair_acc_proxy_unb"] = 1.0 - 0.5 * (
                        c_acc["err_proxy_vs_exp_unb"] + c_exp["err_proxy_vs_accel_unb"]
                    )
                    results["cells"][cell_key][sname] = cell_rec

    # Helper to aggregate cells by predicate
    def aggregate_cells(cell_keys: list[str]) -> dict:
        agg: dict = {}
        for sname in SCHEDULE_NAMES:
            recs = [results["cells"][k][sname] for k in cell_keys]
            n = len(recs)
            agg[sname] = {
                "macro_acc_proxy_nearest": sum(r["macro_acc_proxy_nearest"] for r in recs) / n,
                "macro_acc_proxy_union": sum(r["macro_acc_proxy_union"] for r in recs) / n,
                "accel_exp_pair_acc_proxy": sum(r["accel_exp_pair_acc_proxy"] for r in recs) / n,
                "accel_exp_pair_acc_proxy_unb": sum(r["accel_exp_pair_acc_proxy_unb"] for r in recs) / n,
                "accel_recall_proxy": sum(r["classes"]["accel"]["recall_proxy_nearest"] for r in recs) / n,
                "exp_recall_proxy": sum(r["classes"]["exp"]["recall_proxy_nearest"] for r in recs) / n,
                "coast_recall_proxy": sum(r["classes"]["coast"]["recall_proxy_nearest"] for r in recs) / n,
                "accel_err_vs_exp": sum(r["classes"]["accel"]["err_proxy_vs_exp"] for r in recs) / n,
                "accel_err_vs_exp_unb": sum(r["classes"]["accel"]["err_proxy_vs_exp_unb"] for r in recs) / n,
                "exp_err_vs_accel": sum(r["classes"]["exp"]["err_proxy_vs_accel"] for r in recs) / n,
                "exp_err_vs_accel_unb": sum(r["classes"]["exp"]["err_proxy_vs_accel_unb"] for r in recs) / n,
                "exp_mean_snr_x": sum(r["classes"]["exp"]["mean_snr_x_vs_accel"] for r in recs) / n,
                "accel_hit_boundary_frac": sum(r["classes"]["accel"]["hit_exp_support_boundary_frac"] for r in recs) / n,
                "exp_hit_boundary_frac": sum(r["classes"]["exp"]["hit_accel_support_boundary_frac"] for r in recs) / n,
                "accel_mean_worst_rel_gap_sd": sum(r["classes"]["accel"]["mean_worst_rel_gap_sd"] for r in recs) / n,
                "exp_mean_worst_rel_gap_sd": sum(r["classes"]["exp"]["mean_worst_rel_gap_sd"] for r in recs) / n,
                "max_p_time_cross_ub": max(r["p_time_cross_union_ub"] for r in recs),
            }
        return agg

    all_keys = list(results["cells"].keys())
    results["overall_aggregate"] = aggregate_cells(all_keys)
    for h in H_VALUES:
        results["by_h_aggregate"][str(h)] = aggregate_cells([k for k in all_keys if k.startswith(f"h={h}_")])
    for sigma in SIGMAS:
        results["by_sigma_aggregate"][str(sigma)] = aggregate_cells([k for k in all_keys if f"_sigma={sigma}_" in k])
    for f in F_VALUES:
        results["by_f_aggregate"][str(f)] = aggregate_cells([k for k in all_keys if k.endswith(f"_f={f}")])

    # Shared-parameter single-point diagnostic (explicitly marked insufficient for identifiability!)
    T0, s0, g0 = math.sqrt(T_MIN * T_MAX), 0.5 * (S_MIN + S_MAX), 1.0
    for h in H_VALUES:
        W = WINDOW_MULT * h
        results["shared_parameter_diagnostic"][str(h)] = {}
        for sname, deltas in SCHEDULES.items():
            # Evaluate at shared (T0, s0, g0), sigma=0.005, f=0.5
            g_a, sl_a, _, phi_a, _ = eval_law_state("accel", deltas, W, np.array([T0]), np.array([s0]), np.array([g0]))
            _g_e, _sl_e, _, phi_e, _ = eval_law_state("exp", deltas, W, np.array([T0]), np.array([s0]), np.array([g0]))
            _, inv_a, _, _ = compute_phi_cov_inv_and_logx_sd(g_a, sl_a, 0.005, 0.5)
            d_shared = float(mahalanobis_to_point(phi_a, inv_a, (float(phi_e[0, 0]), float(phi_e[0, 1])))[0])
            cinfo = curves[(h, sname)]
            d_prof, lam_star, _ = min_mahalanobis_to_curve(
                phi_a, inv_a, cinfo["phi_exp_grid"], cinfo["lam_grid"],
                phi_curve_exp, deltas, cinfo["lam_lo"], cinfo["lam_hi"],
            )
            results["shared_parameter_diagnostic"][str(h)][sname] = {
                "T_shared": T0,
                "s_shared": s0,
                "d_mahal_same_T_s": d_shared,
                "d_mahal_profiled_over_exp_support": float(d_prof[0]),
                "best_matching_T_exp": float(W / lam_star[0]),
                "inflation_factor_shared_over_profiled": d_shared / max(float(d_prof[0]), 1e-12),
            }

    return results


def main() -> None:
    res = run_all()
    out_path = Path(__file__).resolve().parent / "geometry_predictions.json"
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    print("=== OVERALL 45-CELL EQUATION-BASED AGGREGATE ===")
    hdr = f"{'Sched':<6} {'MacroAcc':>9} {'Pair(A/E)':>10} {'PairUnb':>9} {'AccRec':>8} {'ExpRec':>8} {'CstRec':>8} {'ExpSNRX':>9} {'ExpRelSD':>9}"
    print(hdr)
    for s in SCHEDULE_NAMES:
        a = res["overall_aggregate"][s]
        print(
            f"{s:<6} {100*a['macro_acc_proxy_nearest']:8.2f}% {100*a['accel_exp_pair_acc_proxy']:9.2f}% "
            f"{100*a['accel_exp_pair_acc_proxy_unb']:8.2f}% {100*a['accel_recall_proxy']:7.2f}% "
            f"{100*a['exp_recall_proxy']:7.2f}% {100*a['coast_recall_proxy']:7.2f}% "
            f"{a['exp_mean_snr_x']:9.2f} {a['exp_mean_worst_rel_gap_sd']:9.4f}"
        )

    print("\n=== BY h (W = 4h) ===")
    for h in H_VALUES:
        print(f"-- h = {h} (W = {4*h:.2f}) --")
        for s in SCHEDULE_NAMES:
            a = res["by_h_aggregate"][str(h)][s]
            print(
                f"  {s:<6} Macro={100*a['macro_acc_proxy_nearest']:6.2f}%  "
                f"A/E={100*a['accel_exp_pair_acc_proxy']:6.2f}% (unb {100*a['accel_exp_pair_acc_proxy_unb']:6.2f}%)  "
                f"Acc={100*a['accel_recall_proxy']:6.2f}%  Exp={100*a['exp_recall_proxy']:6.2f}%  Cst={100*a['coast_recall_proxy']:6.2f}%  "
                f"BndHit(A/E)={100*a['accel_hit_boundary_frac']:4.1f}%/{100*a['exp_hit_boundary_frac']:4.1f}%  "
                f"ExpRelSD={a['exp_mean_worst_rel_gap_sd']:.3f}"
            )

    print("\n=== BY sigma ===")
    for sig in SIGMAS:
        print(f"-- sigma = {sig} --")
        for s in SCHEDULE_NAMES:
            a = res["by_sigma_aggregate"][str(sig)][s]
            print(
                f"  {s:<6} Macro={100*a['macro_acc_proxy_nearest']:6.2f}%  "
                f"A/E={100*a['accel_exp_pair_acc_proxy']:6.2f}% (unb {100*a['accel_exp_pair_acc_proxy_unb']:6.2f}%)  "
                f"Acc={100*a['accel_recall_proxy']:6.2f}%  Exp={100*a['exp_recall_proxy']:6.2f}%  Cst={100*a['coast_recall_proxy']:6.2f}%"
            )

    print("\n=== BY f (clock noise fraction) ===")
    for f in F_VALUES:
        print(f"-- f = {f} (st={math.sqrt(f):.2f}s, sy={math.sqrt(1-f):.2f}s) --")
        for s in SCHEDULE_NAMES:
            a = res["by_f_aggregate"][str(f)][s]
            print(
                f"  {s:<6} Macro={100*a['macro_acc_proxy_nearest']:6.2f}%  "
                f"A/E={100*a['accel_exp_pair_acc_proxy']:6.2f}% (unb {100*a['accel_exp_pair_acc_proxy_unb']:6.2f}%)  "
                f"Acc={100*a['accel_recall_proxy']:6.2f}%  Exp={100*a['exp_recall_proxy']:6.2f}%  Cst={100*a['coast_recall_proxy']:6.2f}%"
            )

    print("\n=== SHARED-PARAMETER DIAGNOSTIC (sigma=0.005, f=0.5, T=sqrt(0.98), s=0.7) ===")
    for h in H_VALUES:
        for s in SCHEDULE_NAMES:
            d = res["shared_parameter_diagnostic"][str(h)][s]
            print(
                f"  h={h:<4} {s:<6} d_same_Ts={d['d_mahal_same_T_s']:6.2f}  "
                f"d_profiled={d['d_mahal_profiled_over_exp_support']:6.2f}  "
                f"inflation={d['inflation_factor_shared_over_profiled']:5.2f}x  "
                f"best_T_exp={d['best_matching_T_exp']:.3f}"
            )


if __name__ == "__main__":
    main()
