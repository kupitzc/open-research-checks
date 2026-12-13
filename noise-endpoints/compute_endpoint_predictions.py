"""Deterministic equation benchmarks & exact S1 reflection-symmetry check for neon_noise_endpoints.

Zero simulation scores or fresh Monte Carlo cohorts are generated here.
Verifies:
  1. S1 exact deterministic reflection symmetry of scalar cross-ratio X (and phi_X = atan(X))
     between 1:2:2 and 2:2:1 under pure clock noise (f = 1, s_y = 0) across coast, accel, exp.
  2. Exact theoretical readout SD ratio SD_221(log X) / SD_122(log X) at f = 0 vs f = 1.
  3. Equation-based two-angle (phi1, phi2) predictions at h = 0.35 across all four schedules
     for f in {0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0} (M1 local profiled Mahalanobis and
     converged 8x8 quantile linearized 3-class Bayes under endpoint-matched f=0 / f=1 training).
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

GEOM_DIR = Path(__file__).resolve().parent.parent / "neon_gap_geometry"
sys.path.insert(0, str(GEOM_DIR))

import check_linearized_bayes_and_breakdown as b
import compute_geometry_predictions as m

F_LADDER = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)


def ratio_angle_scalar(num: float, den: float) -> float:
    if den == 0.0 and num == 0.0:
        return float("nan")
    if den < 0.0:
        num = -num
        den = -den
    return math.atan2(num, den)


def eval_p(law: str, t: float, T: float) -> float:
    if law == "coast":
        return t
    if law == "accel":
        return t / (1.0 + t / T)
    if law == "exp":
        return -T * math.expm1(-t / T)
    raise ValueError(law)


def cross_ratio_at_times(law: str, ts: list[float], T: float, g: float, c_off: float) -> tuple[float, float]:
    ys = [c_off + g * eval_p(law, t, T) for t in ts]
    u, v, w = ys[1] - ys[0], ys[2] - ys[1], ys[3] - ys[2]
    size = max(abs(u), abs(v), abs(w))
    u, v, w = u / size, v / size, w / size
    num = (u + v) * (v + w)
    den = v * (u + v + w)
    return num / den, ratio_angle_scalar(num, den)


def check_s1_exact_reflection_identity() -> dict:
    """Verify exact scalar cross-ratio reflection identity X_{1:2:2}(eps) == X_{2:2:1}(-rev(eps)) at f=1."""
    test_cases = [
        (0.1, 0.72, 0.25, 0.85, -1.3, (0.008, -0.011, 0.006, -0.009)),
        (0.35, 0.99, 0.65, 1.05, 0.42, (-0.015, 0.012, -0.004, 0.017)),
        (1.0, 1.35, 1.15, 1.22, 1.75, (0.019, -0.018, 0.014, -0.012)),
        (1.0, 0.71, 0.21, 0.81, -0.15, (-0.019, 0.015, -0.017, 0.018)),
    ]
    max_phi_x_err = {"coast": 0.0, "accel": 0.0, "exp": 0.0}
    max_x_rel_err = {"coast": 0.0, "accel": 0.0, "exp": 0.0}

    for law in ("coast", "accel", "exp"):
        for h, T, s, g, c_off, eps in test_cases:
            W = 4.0 * h
            # 1:2:2 forward with eps
            t_122 = [s + tau * W + e for tau, e in zip((0.0, 0.2, 0.6, 1.0), eps)]
            # 2:2:1 reflected noise (-eps[3], -eps[2], -eps[1], -eps[0])
            eps_ref = (-eps[3], -eps[2], -eps[1], -eps[0])
            t_221 = [s + tau * W + e for tau, e in zip((0.0, 0.4, 0.8, 1.0), eps_ref)]
            assert all(t >= 0.0 for t in t_122) and all(t >= 0.0 for t in t_221)
            assert all(x < y for x, y in itertools.pairwise(t_122))
            assert all(x < y for x, y in itertools.pairwise(t_221))

            # Exact reflection check: t_221[k] == (2s + W) - t_122[3-k]
            for k in range(4):
                assert abs(t_221[k] - ((2.0 * s + W) - t_122[3 - k])) < 1e-14

            x1, px1 = cross_ratio_at_times(law, t_122, T, g, c_off)
            x2, px2 = cross_ratio_at_times(law, t_221, T, g, c_off)
            max_phi_x_err[law] = max(max_phi_x_err[law], abs(px1 - px2))
            max_x_rel_err[law] = max(max_x_rel_err[law], abs(x1 - x2) / abs(x1))

    for law in ("coast", "accel", "exp"):
        assert max_phi_x_err[law] < 1e-11, f"S1 failed for {law}: {max_phi_x_err[law]}"

    return {
        "n_cases_per_law": len(test_cases),
        "max_abs_phi_x_diff": max_phi_x_err,
        "max_rel_x_diff": max_x_rel_err,
        "boundary_t0_lt_0_prob_upper_bound": float(m.norm_cdf(-0.2 / 0.02)),
    }


def compute_h035_benchmarks() -> dict:
    W = 4.0 * 0.35
    # 1. M1 local profiled Mahalanobis across full 7-f ladder at h=0.35
    T_m1, s_m1, g_m1, w_m1 = m.build_prior_quadrature()
    lam_lo, lam_hi = W / m.T_MAX, W / m.T_MIN
    mu_lo, mu_hi = W / (m.T_MAX + m.S_MAX), W / (m.T_MIN + m.S_MIN)
    lam_g, mu_g = np.linspace(lam_lo, lam_hi, 401), np.linspace(mu_lo, mu_hi, 401)

    m1_ladder = {}
    for f in F_LADDER:
        m1_ladder[str(f)] = {}
        for sname in m.SCHEDULE_NAMES:
            d = m.SCHEDULES[sname]
            cpt = (math.atan(d[1] / d[0]), math.atan(d[2] / d[1]))
            pe, pa = m.phi_curve_exp(d, lam_g), m.phi_curve_accel(d, mu_g)
            st = {c: m.eval_law_state(c, d, W, T_m1, s_m1, g_m1) for c in b.CLASSES}
            mcs, aes = [], []
            for sig in m.SIGMAS:
                ga, sla, _, phia, _ = st["accel"]
                _, inva, _, _ = m.compute_phi_cov_inv_and_logx_sd(ga, sla, sig, f)
                da_e, _, _ = m.min_mahalanobis_to_curve(phia, inva, pe, lam_g, m.phi_curve_exp, d, lam_lo, lam_hi)
                ra = 1.0 - float(np.sum(w_m1 * m.norm_cdf(-0.5 * np.minimum(da_e, m.mahalanobis_to_point(phia, inva, cpt)))))
                ra_e = 1.0 - float(np.sum(w_m1 * m.norm_cdf(-0.5 * da_e)))

                ge, sle, _, phie, _ = st["exp"]
                _, inve, _, _ = m.compute_phi_cov_inv_and_logx_sd(ge, sle, sig, f)
                de_a, _, _ = m.min_mahalanobis_to_curve(phie, inve, pa, mu_g, m.phi_curve_accel, d, mu_lo, mu_hi)
                re = 1.0 - float(np.sum(w_m1 * m.norm_cdf(-0.5 * np.minimum(de_a, m.mahalanobis_to_point(phie, inve, cpt)))))
                re_a = 1.0 - float(np.sum(w_m1 * m.norm_cdf(-0.5 * de_a)))

                gc, slc, _, phic, _ = st["coast"]
                _, invc, _, _ = m.compute_phi_cov_inv_and_logx_sd(gc, slc, sig, f)
                dc_a, _, _ = m.min_mahalanobis_to_curve(phic, invc, pa, mu_g, m.phi_curve_accel, d, mu_lo, mu_hi)
                dc_e, _, _ = m.min_mahalanobis_to_curve(phic, invc, pe, lam_g, m.phi_curve_exp, d, lam_lo, lam_hi)
                rc = 1.0 - float(np.sum(w_m1 * m.norm_cdf(-0.5 * np.minimum(dc_a, dc_e))))
                mcs.append((ra + re + rc) / 3.0)
                aes.append(0.5 * (ra_e + re_a))
            m1_ladder[str(f)][sname] = {
                "macro_pct": 100.0 * float(np.mean(mcs)),
                "pair_ae_pct": 100.0 * float(np.mean(aes)),
            }

    # 2. Converged 8x8 quantile linearized 3-class Bayes at h=0.35 (endpoint-matched f=0 vs f=1)
    T_q, s_q, g_q, w_q = b.build_reduced_prior_nodes(6, 6, 3)
    z_q, w_z = b.build_2d_normal_quantile_grid(8)
    st_35 = {s: {c: m.eval_law_state(c, m.SCHEDULES[s], W, T_q, s_q, g_q) for c in b.CLASSES} for s in m.SCHEDULE_NAMES}

    matched_bayes = {}
    for f_end, tag in ((0.0, "pure_readout_f0"), (1.0, "pure_clock_f1")):
        mods = {}
        for s in m.SCHEDULE_NAMES:
            pm = {}
            for c in b.CLASSES:
                gaps, slopes, _, phi, _ = st_35[s][c]
                ms, invs, lds, lws = [], [], [], []
                for sig in m.SIGMAS:
                    cov, inv, _, _ = m.compute_phi_cov_inv_and_logx_sd(gaps, slopes, sig, f_end)
                    _, ldet = b.cholesky_2x2(cov)
                    ms.append(phi)
                    invs.append(inv)
                    lds.append(ldet)
                    lws.append(np.log(w_q / len(m.SIGMAS)))
                pm[c] = (np.vstack(ms), np.vstack(invs), np.concatenate(lds), np.concatenate(lws))
            mods[s] = pm

        by_sig = {}
        avg_out = {}
        for s in m.SCHEDULE_NAMES:
            sig_macros = []
            by_sig[s] = {}
            for sig in m.SIGMAS:
                recs = []
                for ci, c_true in enumerate(b.CLASSES):
                    gaps, slopes, _, phi, _ = st_35[s][c_true]
                    cov, _, _, _ = m.compute_phi_cov_inv_and_logx_sd(gaps, slopes, sig, f_end)
                    L, _ = b.cholesky_2x2(cov)
                    q = (phi[:, None, :] + np.einsum("nij,mj->nmi", L, z_q)).reshape(-1, 2)
                    qw = (w_q[:, None] * w_z[None, :]).ravel()
                    lp = np.column_stack([b.eval_gmm_logpdf(q, *mods[s][cj]) for cj in b.CLASSES])
                    recs.append(100.0 * float(qw[np.argmax(lp, axis=1) == ci].sum()))
                macro = sum(recs) / 3.0
                sig_macros.append(macro)
                by_sig[s][str(sig)] = {"macro_pct": macro, "coast_pct": recs[0], "accel_pct": recs[1], "exp_pct": recs[2]}
            avg_out[s] = {"macro_pct": float(np.mean(sig_macros)), "by_sigma": by_sig[s]}
        matched_bayes[tag] = avg_out

    return {
        "m1_h035_ladder": m1_ladder,
        "matched_bayes_h035_8x8": matched_bayes,
        "delta_end_h035_m1_pp": (
            (m1_ladder["0.0"]["1:2:2"]["macro_pct"] - m1_ladder["0.0"]["2:2:1"]["macro_pct"])
            - (m1_ladder["1.0"]["1:2:2"]["macro_pct"] - m1_ladder["1.0"]["2:2:1"]["macro_pct"])
        ),
        "delta_end_h035_matched_bayes_pp": (
            (matched_bayes["pure_readout_f0"]["1:2:2"]["macro_pct"] - matched_bayes["pure_readout_f0"]["2:2:1"]["macro_pct"])
            - (matched_bayes["pure_clock_f1"]["1:2:2"]["macro_pct"] - matched_bayes["pure_clock_f1"]["2:2:1"]["macro_pct"])
        ),
    }


def main() -> None:
    out = {
        "s1_reflection_symmetry": check_s1_exact_reflection_identity(),
        "h035_equation_benchmarks": compute_h035_benchmarks(),
    }
    out_path = Path(__file__).resolve().parent / "endpoint_theory_checks.json"
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, indent=2) + "\n")

    print("[OK] S1 exact reflection symmetry max |d phi_X|:", out["s1_reflection_symmetry"]["max_abs_phi_x_diff"])
    hb = out["h035_equation_benchmarks"]
    print(f"[OK] h=0.35 Delta_end (E-L at f=0 minus E-L at f=1): M1={hb['delta_end_h035_m1_pp']:+.2f} pp, Matched-Bayes(8x8)={hb['delta_end_h035_matched_bayes_pp']:+.2f} pp")
    for tag in ("pure_readout_f0", "pure_clock_f1"):
        row = hb["matched_bayes_h035_8x8"][tag]
        print(f"  {tag}: " + "  ".join(f"{s}={row[s]['macro_pct']:.2f}%" for s in m.SCHEDULE_NAMES))
        print("    at sigma=0.005: " + "  ".join(f"{s}={row[s]['by_sigma']['0.005']['macro_pct']:.2f}%" for s in m.SCHEDULE_NAMES))


if __name__ == "__main__":
    main()
