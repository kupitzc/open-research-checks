"""Deterministic linearized 3-class Bayes & breakdown-regime cross-check.

Zero Monte Carlo / zero simulated traces: evaluates the exact linearized
Gaussian observation model
    phi | (class C, theta, sigma, f) ~ N(phi_C(theta), Sigma_{phi,C}(theta, sigma, f))
by deterministic Gauss-Legendre (prior theta) x equal-weight 2D normal-quantile
midpoint grid (noise z, avoiding Gauss-Hermite aliasing on discontinuous argmax),
under BOTH:
  (A) Known-(sigma, f) linearized Bayes classifier, and
  (B) Hidden-(sigma, f) pooled-per-h linearized Bayes classifier (matching the
      blind protocol where sigma in {0.001, 0.005, 0.02} and f ~ U(0,1) are hidden).

Also verifies:
  - Exact rational 2nd-divided-difference / quadratic-sagitta OLS variance
    explaining why 2:1:2 > 1:1:1 > 1:2:2 == 2:2:1 on coast vs curved separation.
  - Exact pooled-per-h angle covariance and predict.py-style Student-t KDE
    minor-axis bandwidth comparison.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
from compute_geometry_predictions import (
    F_VALUES,
    G_MAX,
    G_MIN,
    H_VALUES,
    S_MAX,
    S_MIN,
    SCHEDULE_NAMES,
    SCHEDULES,
    SIGMAS,
    T_MAX,
    T_MIN,
    WINDOW_MULT,
    compute_phi_cov_inv_and_logx_sd,
    eval_law_state,
    gauss_legendre_interval,
)

CLASSES = ("coast", "accel", "exp")


def exact_quadratic_sagitta_ols_variance() -> dict:
    """Exact rational variance of OLS estimator of a_2 in y(t) = a_0 + a_1 t + a_2 t^2."""
    scheds = {
        "1:1:1": (Fraction(0), Fraction(1, 3), Fraction(2, 3), Fraction(1)),
        "1:2:2": (Fraction(0), Fraction(1, 5), Fraction(3, 5), Fraction(1)),
        "2:1:2": (Fraction(0), Fraction(2, 5), Fraction(3, 5), Fraction(1)),
        "2:2:1": (Fraction(0), Fraction(2, 5), Fraction(4, 5), Fraction(1)),
    }
    out = {}
    for name, ts in scheds.items():
        M = [[sum(t ** (i + j) for t in ts) for j in range(3)] for i in range(3)]
        aug = [M[i] + [Fraction(1 if i == j else 0) for j in range(3)] for i in range(3)]
        for col in range(3):
            piv = aug[col][col]
            aug[col] = [x / piv for x in aug[col]]
            for row in range(3):
                if row != col:
                    fac = aug[row][col]
                    aug[row] = [aug[row][k] - fac * aug[col][k] for k in range(6)]
        var_a2 = aug[2][5]
        out[name] = {
            "var_a2_exact": str(var_a2),
            "var_a2_float": float(var_a2),
            "sd_a2_float": math.sqrt(float(var_a2)),
        }
    return out


def norm_ppf(p: np.ndarray) -> np.ndarray:
    """Acklam rational approximation to standard normal inverse CDF (error < 1.2e-9)."""
    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )
    p = np.asarray(p, dtype=np.float64)
    out = np.empty_like(p)
    plow, phigh = 0.02425, 1.0 - 0.02425
    lo = p < plow
    hi = p > phigh
    mid = (~lo) & (~hi)
    if np.any(lo):
        q = np.sqrt(-2.0 * np.log(p[lo]))
        out[lo] = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if np.any(mid):
        q = p[mid] - 0.5
        r = q * q
        out[mid] = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (
            ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0
        )
    if np.any(hi):
        q = np.sqrt(-2.0 * np.log(1.0 - p[hi]))
        out[hi] = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    return out


def build_reduced_prior_nodes(nt: int = 4, ns: int = 4, ng: int = 3):
    lt, wt = gauss_legendre_interval(math.log(T_MIN), math.log(T_MAX), nt)
    sp, ws = gauss_legendre_interval(S_MIN, S_MAX, ns)
    lg, wg = gauss_legendre_interval(math.log(G_MIN), math.log(G_MAX), ng)
    TT, SS, GG = np.meshgrid(np.exp(lt), sp, np.exp(lg), indexing="ij")
    WT, WS, WG = np.meshgrid(wt, ws, wg, indexing="ij")
    return TT.ravel(), SS.ravel(), GG.ravel(), (WT * WS * WG).ravel()


def build_2d_normal_quantile_grid(n: int = 6) -> tuple[np.ndarray, np.ndarray]:
    """Equal-weight n x n quantile midpoint grid in standard 2D normal space."""
    u = (np.arange(n) + 0.5) / n
    z1 = norm_ppf(u)
    Z1, Z2 = np.meshgrid(z1, z1, indexing="ij")
    pts = np.column_stack((Z1.ravel(), Z2.ravel()))
    wts = np.full(len(pts), 1.0 / len(pts), dtype=np.float64)
    return pts, wts


def eval_gmm_logpdf(
    queries: np.ndarray,
    means: np.ndarray,
    cov_inv: np.ndarray,
    log_det: np.ndarray,
    log_w: np.ndarray,
) -> np.ndarray:
    """Evaluate log(sum_j w_j N(q; mu_j, Sigma_j)) for queries (Q, 2) against K components."""
    Q = len(queries)
    out = np.empty(Q, dtype=np.float64)
    const = -math.log(2.0 * math.pi)
    comp_base = log_w + const - 0.5 * log_det
    inv11 = cov_inv[:, 0]
    inv12 = cov_inv[:, 1]
    inv22 = cov_inv[:, 2]
    m0 = means[:, 0]
    m1 = means[:, 1]
    step = 512
    for i in range(0, Q, step):
        q = queries[i : i + step]
        d0 = q[:, 0:1] - m0[None, :]
        d1 = q[:, 1:2] - m1[None, :]
        quad = inv11[None, :] * d0 * d0 + 2.0 * inv12[None, :] * d0 * d1 + inv22[None, :] * d1 * d1
        lp = comp_base[None, :] - 0.5 * quad
        mx = lp.max(axis=1, keepdims=True)
        out[i : i + step] = mx[:, 0] + np.log(np.exp(lp - mx).sum(axis=1))
    return out


def cholesky_2x2(cov: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    s11, s12, s22 = cov[:, 0], cov[:, 1], cov[:, 2]
    l11 = np.sqrt(s11)
    l21 = s12 / l11
    l22 = np.sqrt(np.maximum(s22 - l21 * l21, 1e-30))
    L = np.zeros((len(s11), 2, 2), dtype=np.float64)
    L[:, 0, 0] = l11
    L[:, 1, 0] = l21
    L[:, 1, 1] = l22
    log_det = 2.0 * (np.log(l11) + np.log(l22))
    return L, log_det


def run_cross_check() -> dict:
    quad_ols = exact_quadratic_sagitta_ols_variance()

    # 4x4x3 = 48 prior nodes x 6x6 = 36 equal-weight quantile noise nodes = 1,728 deterministic pts/class/cell
    T_q, s_q, g_q, w_q = build_reduced_prior_nodes(4, 4, 3)
    z_q, w_z = build_2d_normal_quantile_grid(6)
    f_pool_pts, f_pool_wts = gauss_legendre_interval(0.0, 1.0, 2)

    known_agg: dict = {s: {"macro": [], "acc": [], "exp": [], "cst": [], "a2e": [], "e2a": []} for s in SCHEDULE_NAMES}
    pooled_agg: dict = {s: {"macro": [], "acc": [], "exp": [], "cst": [], "a2e": [], "e2a": []} for s in SCHEDULE_NAMES}
    by_h_known: dict = {str(h): {s: {"macro": [], "acc": [], "exp": [], "cst": [], "a2e": [], "e2a": []} for s in SCHEDULE_NAMES} for h in H_VALUES}
    by_h_pooled: dict = {str(h): {s: {"macro": [], "acc": [], "exp": [], "cst": [], "a2e": [], "e2a": []} for s in SCHEDULE_NAMES} for h in H_VALUES}
    by_f_known: dict = {str(f): {s: {"macro": [], "acc": [], "exp": [], "cst": []} for s in SCHEDULE_NAMES} for f in F_VALUES}
    by_f_pooled: dict = {str(f): {s: {"macro": [], "acc": [], "exp": [], "cst": []} for s in SCHEDULE_NAMES} for f in F_VALUES}
    by_sig_known: dict = {str(sig): {s: {"macro": [], "acc": [], "exp": [], "cst": []} for s in SCHEDULE_NAMES} for sig in SIGMAS}
    by_sig_pooled: dict = {str(sig): {s: {"macro": [], "acc": [], "exp": [], "cst": []} for s in SCHEDULE_NAMES} for sig in SIGMAS}
    kde_bandwidth_diag: dict = {}

    for h in H_VALUES:
        W = WINDOW_MULT * h
        kde_bandwidth_diag[str(h)] = {}
        for sname in SCHEDULE_NAMES:
            deltas = SCHEDULES[sname]
            st_cls = {c: eval_law_state(c, deltas, W, T_q, s_q, g_q) for c in CLASSES}

            pooled_models = {}
            kde_bw_s = {}
            for c in CLASSES:
                gaps, slopes, _, phi, _ = st_cls[c]
                all_means, all_invs, all_ldets, all_lw = [], [], [], []
                mean_phi = (w_q[:, None] * phi).sum(axis=0)
                centered = phi - mean_phi
                cov_between = (centered.T * w_q) @ centered
                cov_within = np.zeros((2, 2), dtype=np.float64)

                for sig in SIGMAS:
                    for fp, fw in zip(f_pool_pts, f_pool_wts):
                        w_cell = (1.0 / len(SIGMAS)) * float(fw)
                        cov, cov_inv, _, _ = compute_phi_cov_inv_and_logx_sd(gaps, slopes, sig, float(fp))
                        _, ldet = cholesky_2x2(cov)
                        all_means.append(phi)
                        all_invs.append(cov_inv)
                        all_ldets.append(ldet)
                        all_lw.append(np.log(w_q * w_cell))

                        c11 = float(np.sum(w_q * cov[:, 0]))
                        c12 = float(np.sum(w_q * cov[:, 1]))
                        c22 = float(np.sum(w_q * cov[:, 2]))
                        cov_within += w_cell * np.array([[c11, c12], [c12, c22]])

                pooled_models[c] = (
                    np.vstack(all_means),
                    np.vstack(all_invs),
                    np.concatenate(all_ldets),
                    np.concatenate(all_lw),
                )
                cov_total = cov_between + cov_within
                eigs_tot = np.linalg.eigvalsh(cov_total)
                eigs_bet = np.linalg.eigvalsh(cov_between)
                n_factor = 2400.0 ** (-1.0 / 6.0)
                kde_bw_s[c] = {
                    "minor_sd_total": float(math.sqrt(max(eigs_tot[0], 0.0))),
                    "major_sd_total": float(math.sqrt(max(eigs_tot[1], 0.0))),
                    "minor_sd_sagitta": float(math.sqrt(max(eigs_bet[0], 0.0))),
                    "kde_minor_width_n2400": float(math.sqrt(max(eigs_tot[0], 0.0)) * n_factor),
                    "kde_major_width_n2400": float(math.sqrt(max(eigs_tot[1], 0.0)) * n_factor),
                }
            kde_bandwidth_diag[str(h)][sname] = kde_bw_s

            for sig in SIGMAS:
                for f in F_VALUES:
                    known_models = {}
                    chol_models = {}
                    for c in CLASSES:
                        gaps, slopes, _, phi, _ = st_cls[c]
                        cov, cov_inv, _, _ = compute_phi_cov_inv_and_logx_sd(gaps, slopes, sig, f)
                        L, ldet = cholesky_2x2(cov)
                        known_models[c] = (phi, cov_inv, ldet, np.log(w_q))
                        chol_models[c] = (phi, L)

                    cm_known = np.zeros((3, 3), dtype=np.float64)
                    cm_pooled = np.zeros((3, 3), dtype=np.float64)
                    for ci, c_true in enumerate(CLASSES):
                        phi_m, L_m = chol_models[c_true]
                        shifts = np.einsum("nij,mj->nmi", L_m, z_q)
                        queries = (phi_m[:, None, :] + shifts).reshape(-1, 2)
                        q_wts = (w_q[:, None] * w_z[None, :]).ravel()

                        lp_known = np.column_stack(
                            [eval_gmm_logpdf(queries, *known_models[cj]) for cj in CLASSES]
                        )
                        pred_k = np.argmax(lp_known, axis=1)
                        for cj in range(3):
                            cm_known[ci, cj] = float(q_wts[pred_k == cj].sum())

                        lp_pooled = np.column_stack(
                            [eval_gmm_logpdf(queries, *pooled_models[cj]) for cj in CLASSES]
                        )
                        pred_p = np.argmax(lp_pooled, axis=1)
                        for cj in range(3):
                            cm_pooled[ci, cj] = float(q_wts[pred_p == cj].sum())

                    for target_agg, h_agg, f_agg, s_agg, cm in (
                        (known_agg[sname], by_h_known[str(h)][sname], by_f_known[str(f)][sname], by_sig_known[str(sig)][sname], cm_known),
                        (pooled_agg[sname], by_h_pooled[str(h)][sname], by_f_pooled[str(f)][sname], by_sig_pooled[str(sig)][sname], cm_pooled),
                    ):
                        macro = float((cm[0, 0] + cm[1, 1] + cm[2, 2]) / 3.0)
                        for d_rec in (target_agg, h_agg):
                            d_rec["macro"].append(macro)
                            d_rec["cst"].append(float(cm[0, 0]))
                            d_rec["acc"].append(float(cm[1, 1]))
                            d_rec["exp"].append(float(cm[2, 2]))
                            d_rec["a2e"].append(float(cm[1, 2]))
                            d_rec["e2a"].append(float(cm[2, 1]))
                        for d_rec in (f_agg, s_agg):
                            d_rec["macro"].append(macro)
                            d_rec["cst"].append(float(cm[0, 0]))
                            d_rec["acc"].append(float(cm[1, 1]))
                            d_rec["exp"].append(float(cm[2, 2]))

    def mean_dict(d: dict) -> dict:
        return {k: {m: float(np.mean(v)) for m, v in inner.items()} for k, inner in d.items()}

    return {
        "quadrature": {"prior_nodes": len(w_q), "noise_quantile_nodes": len(w_z)},
        "quadratic_sagitta_ols_var": quad_ols,
        "kde_bandwidth_diag": kde_bandwidth_diag,
        "overall_known_sigma_f_bayes": mean_dict(known_agg),
        "overall_pooled_per_h_bayes": mean_dict(pooled_agg),
        "by_h_known_bayes": {h: mean_dict(v) for h, v in by_h_known.items()},
        "by_h_pooled_bayes": {h: mean_dict(v) for h, v in by_h_pooled.items()},
        "by_f_known_bayes": {f: mean_dict(v) for f, v in by_f_known.items()},
        "by_f_pooled_bayes": {f: mean_dict(v) for f, v in by_f_pooled.items()},
        "by_sigma_known_bayes": {s: mean_dict(v) for s, v in by_sig_known.items()},
        "by_sigma_pooled_bayes": {s: mean_dict(v) for s, v in by_sig_pooled.items()},
    }


def main() -> None:
    res = run_cross_check()
    out_path = Path(__file__).resolve().parent / "linearized_bayes_crosscheck.json"
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    print("=== EXACT QUADRATIC SAGITTA OLS VARIANCE (COAST VS CURVED) ===")
    for s, info in res["quadratic_sagitta_ols_var"].items():
        print(f"  {s}: Var(a2)={info['var_a2_exact']} ({info['var_a2_float']:.2f}), SD={info['sd_a2_float']:.3f}")

    for label, key in (
        ("OVERALL KNOWN (sigma, f) Bayes", "overall_known_sigma_f_bayes"),
        ("OVERALL POOLED per-h (hidden sigma, f) Bayes", "overall_pooled_per_h_bayes"),
    ):
        print(f"\n=== {label} ===")
        for s in SCHEDULE_NAMES:
            r = res[key][s]
            print(
                f"  {s:<6} Macro={100*r['macro']:6.2f}% | Acc={100*r['acc']:6.2f}% (A->E {100*r['a2e']:5.2f}%) | "
                f"Exp={100*r['exp']:6.2f}% (E->A {100*r['e2a']:5.2f}%) | Cst={100*r['cst']:6.2f}%"
            )

    for label, key in (("BY h (KNOWN)", "by_h_known_bayes"), ("BY h (POOLED)", "by_h_pooled_bayes")):
        print(f"\n=== {label} ===")
        for h in H_VALUES:
            print(f"-- h={h} --")
            for s in SCHEDULE_NAMES:
                r = res[key][str(h)][s]
                print(
                    f"  {s:<6} Macro={100*r['macro']:6.2f}% | Acc={100*r['acc']:6.2f}% (A->E {100*r['a2e']:5.2f}%) | "
                    f"Exp={100*r['exp']:6.2f}% (E->A {100*r['e2a']:5.2f}%) | Cst={100*r['cst']:6.2f}%"
                )

    print("\n=== BY sigma (KNOWN / POOLED) ===")
    for sig in SIGMAS:
        print(f"-- sigma={sig} --")
        for s in SCHEDULE_NAMES:
            rk = res["by_sigma_known_bayes"][str(sig)][s]
            rp = res["by_sigma_pooled_bayes"][str(sig)][s]
            print(
                f"  {s:<6} KNOWN: Macro={100*rk['macro']:6.2f}% (A={100*rk['acc']:5.1f} E={100*rk['exp']:5.1f} C={100*rk['cst']:5.1f}) | "
                f"POOLED: Macro={100*rp['macro']:6.2f}% (A={100*rp['acc']:5.1f} E={100*rp['exp']:5.1f} C={100*rp['cst']:5.1f})"
            )

    print("\n=== BY f (KNOWN / POOLED) ===")
    for f in F_VALUES:
        print(f"-- f={f} --")
        for s in SCHEDULE_NAMES:
            rk = res["by_f_known_bayes"][str(f)][s]
            rp = res["by_f_pooled_bayes"][str(f)][s]
            print(
                f"  {s:<6} KNOWN: Macro={100*rk['macro']:6.2f}% (A={100*rk['acc']:5.1f} E={100*rk['exp']:5.1f}) | "
                f"POOLED: Macro={100*rp['macro']:6.2f}% (A={100*rp['acc']:5.1f} E={100*rp['exp']:5.1f})"
            )


if __name__ == "__main__":
    main()
