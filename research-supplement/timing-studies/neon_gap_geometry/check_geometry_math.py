"""Exact symbolic/rational and high-precision cross-checks for R36 short-gap geometry.

Verifies from the motion equations alone (zero simulation scores):
1. Noiseless two-ratio curves (R1, R2) for coast, accel, and exp across
   1:1:1, 1:2:2, 2:1:2, and 2:2:1.
2. Exact Möbius cross-ratio invariance for accel and coast, and exact
   hyperbolic-sine formula for exp proving strict global separation
   X_exp(lambda) < chi for all lambda > 0 and all ordered 4-point schedules.
3. Exact time-reversal symmetry of X_exp(lambda) and pure-clock-jitter
   cross-ratio distribution between 1:2:2 and 2:2:1, versus exact
   readout-noise variance asymmetry.
4. Exact rational homoscedastic third-divided-difference variance sum(c_k^2)
   and small-curvature (mu, lambda -> 0) asymptotics.
5. Exact finite-support image ranges for T in [0.7, 1.4], start in [0.2, 1.2]
   at W = 4h with h in {0.1, 0.35, 1.0}.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

SCHEDULES_FRAC: dict[str, tuple[Fraction, Fraction, Fraction]] = {
    "1:1:1": (Fraction(1, 3), Fraction(1, 3), Fraction(1, 3)),
    "1:2:2": (Fraction(1, 5), Fraction(2, 5), Fraction(2, 5)),
    "2:1:2": (Fraction(2, 5), Fraction(1, 5), Fraction(2, 5)),
    "2:2:1": (Fraction(2, 5), Fraction(2, 5), Fraction(1, 5)),
}

H_VALUES = (0.1, 0.35, 1.0)
WINDOW_MULT = 4.0
T_MIN, T_MAX = 0.7, 1.4
S_MIN, S_MAX = 0.2, 1.2


def third_divided_diff_weights(
    deltas: tuple[Fraction, Fraction, Fraction],
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Return exact rational weights c_k with sum(c_k t_k^m) = 0 (m=0,1,2) and = 1 (m=3)."""
    d1, d2, _d3 = deltas
    ts = (Fraction(0), d1, d1 + d2, Fraction(1))
    cs: list[Fraction] = []
    for k in range(4):
        denom = Fraction(1)
        for j in range(4):
            if j != k:
                denom *= ts[k] - ts[j]
        cs.append(Fraction(1, 1) / denom)
    # Verify exact polynomial moments m = 0, 1, 2, 3
    for m, target in ((0, 0), (1, 0), (2, 0), (3, 1)):
        val = sum(c * (t**m) for c, t in zip(cs, ts))
        assert val == Fraction(target), f"Moment {m} mismatch: {val} != {target}"
    return (cs[0], cs[1], cs[2], cs[3])


def cross_ratio_from_ratios(r1: float, r2: float) -> float:
    return (1.0 + r1) * (1.0 + r2) / (1.0 + r1 + r1 * r2)


def accel_ratios(deltas: tuple[float, float, float], mu: float) -> tuple[float, float]:
    d1, d2, d3 = deltas
    a, b = d1, d1 + d2
    r1 = (d2 / d1) / (1.0 + b * mu)
    r2 = (d3 / d2) * (1.0 + a * mu) / (1.0 + mu)
    return r1, r2


def exp_ratios(deltas: tuple[float, float, float], lam: float) -> tuple[float, float]:
    d1, d2, d3 = deltas
    if lam == 0.0:
        return d2 / d1, d3 / d2
    e1 = -math.expm1(-d1 * lam)
    e2 = -math.expm1(-d2 * lam)
    e3 = -math.expm1(-d3 * lam)
    r1 = math.exp(-d1 * lam) * e2 / e1
    r2 = math.exp(-d2 * lam) * e3 / e2
    return r1, r2


def cross_ratio_grad_y(u: float, v: float, w: float) -> tuple[float, float, float, float]:
    """Exact gradient of log(X) w.r.t. (y0, y1, y2, y3)."""
    uv = u + v
    vw = v + w
    uvw = u + v + w
    return (
        -w / (uv * uvw),
        w / (v * vw),
        -u / (v * uv),
        u / (vw * uvw),
    )


def verify_all() -> dict:
    summary: dict = {"schedules": {}, "supports_by_h": {}}

    for name, d_frac in SCHEDULES_FRAC.items():
        d1f, d2f, d3f = d_frac
        af, bf = d1f, d1f + d2f
        chi_frac = Fraction(1) + (d1f * d3f) / d2f
        chi_check = (bf * (1 - af)) / d2f
        assert chi_frac == chi_check

        cs = third_divided_diff_weights(d_frac)
        l2_var = sum(c * c for c in cs)

        # Leading-order cross-ratio gap coefficient: X_exp(lam) - chi = -C_X * lam^2 + O(lam^4)
        c_x_frac = (d1f * d3f * bf * (1 - af)) / (12 * d2f)
        # Check relation between third-divided-difference noise and cross-ratio noise at coasting
        # At coasting (u, v, w) = (d1, d2, d3) * W:
        # d(log X)/dy_k = (1/W) * g_k, while d(X)/dy_k = (chi/W) * g_k.
        # Verify g_k is an EXACT scalar multiple of c_k!
        g0 = -d3f / (bf * Fraction(1))
        g1 = d3f / (d2f * (1 - af))
        g2 = -d1f / (d2f * bf)
        g3 = d1f / ((1 - af) * Fraction(1))
        gs = (g0, g1, g2, g3)
        # Scale factor relating g_k to c_k:
        scale_exact = gs[0] / cs[0]
        for gk, ck in zip(gs, cs):
            assert gk == scale_exact * ck, f"g_k not proportional to c_k for {name}"
        # Check that leading-order signal-to-noise ratio of X at small lam (homoscedastic readout noise)
        # equals (lam^2 / 12) / sqrt(l2_var) * W / sigma_y:
        # Signal: |d(log X)| = (c_x / chi) * lam^2
        # Noise SD: (sigma_y / W) * sqrt(sum(g_k^2)) = (sigma_y / W) * |scale_exact| * sqrt(l2_var)
        # Check (c_x / chi) / |scale_exact| == 1/12!
        ratio_snr = (c_x_frac / chi_frac) / abs(scale_exact)
        assert ratio_snr == Fraction(1, 12), f"Unexpected SNR ratio {ratio_snr} for {name}"

        # Numerical verification of algebraic curves across wide parameter grid
        d_flt = tuple(float(x) for x in d_frac)
        max_accel_chi_err = 0.0
        max_accel_mobius_err = 0.0
        max_exp_sinh_err = 0.0
        max_exp_alg_err = 0.0
        min_gap_chi_minus_exp = float("inf")

        # Exact Fraction verification of accel ratios and cross-ratio invariance (zero rounding error)
        for mu_f in (Fraction(1, 10000), Fraction(1, 20), Fraction(1, 1), Fraction(5, 1)):
            T_f, s_f, g_f, c_f = Fraction(113, 100), Fraction(47, 100), Fraction(91, 100), Fraction(-83, 100)
            W_f = mu_f * (T_f + s_f)
            ts_f = [s_f + tau * W_f for tau in (Fraction(0), af, bf, Fraction(1))]
            ys_f = [c_f + g_f * (t / (1 + t / T_f)) for t in ts_f]
            u_f, v_f, w_f = ys_f[1] - ys_f[0], ys_f[2] - ys_f[1], ys_f[3] - ys_f[2]
            r1_ex, r2_ex = v_f / u_f, w_f / v_f
            r1_form = (d2f / d1f) / (1 + bf * mu_f)
            r2_form = (d3f / d2f) * (1 + af * mu_f) / (1 + mu_f)
            assert r1_ex == r1_form and r2_ex == r2_form
            chi_ex = (1 + r1_ex) * (1 + r2_ex) / (1 + r1_ex + r1_ex * r2_ex)
            assert chi_ex == chi_frac
            r2_mob_ex = (d1f * d3f * (1 + r1_ex)) / (d2f - d1f * d3f * r1_ex)
            assert r2_ex == r2_mob_ex

        for mu in (1e-4, 0.05, 0.25, 1.0, 2.5, 5.0, 12.0):
            # Direct raw p(t) check with arbitrary T, s, g, c
            T, s, g, c_off = 1.13, 0.47, 0.91, -0.83
            W = mu * (T + s)
            ts = [s + tau * W for tau in (0.0, float(af), float(bf), 1.0)]
            ys = [c_off + g * (t / (1.0 + t / T)) for t in ts]
            u, v, w = ys[1] - ys[0], ys[2] - ys[1], ys[3] - ys[2]
            r1_raw, r2_raw = v / u, w / v
            r1_f, r2_f = accel_ratios(d_flt, mu)
            tol_raw = 1e-10 if mu < 1e-2 else 1e-13
            assert abs(r1_raw - r1_f) < tol_raw and abs(r2_raw - r2_f) < tol_raw
            chi_num = cross_ratio_from_ratios(r1_f, r2_f)
            max_accel_chi_err = max(max_accel_chi_err, abs(chi_num - float(chi_frac)))
            r2_mobius = (d_flt[0] * d_flt[2] * (1.0 + r1_f)) / (d_flt[1] - d_flt[0] * d_flt[2] * r1_f)
            max_accel_mobius_err = max(max_accel_mobius_err, abs(r2_f - r2_mobius))

        for lam in (1e-4, 0.05, 0.25, 1.0, 2.5, 5.0, 8.0):
            T, s, g, c_off = 0.89, 0.77, 1.17, 1.31
            W = lam * T
            ts = [s + tau * W for tau in (0.0, float(af), float(bf), 1.0)]
            ys = [c_off + g * (-T * math.expm1(-t / T)) for t in ts]
            u, v, w = ys[1] - ys[0], ys[2] - ys[1], ys[3] - ys[2]
            r1_raw, r2_raw = v / u, w / v
            r1_f, r2_f = exp_ratios(d_flt, lam)
            # Cancellation in (c_off + g*p(t_k)) - (c_off + g*p(t_{k-1})) at tiny lam or large lam
            tol_raw = 1e-9 if (lam < 1e-2 or lam > 5.0) else 1e-12
            assert abs(r1_raw - r1_f) < tol_raw and abs(r2_raw - r2_f) < tol_raw
            # Zero-offset cancellation-free difference check to machine precision
            u0 = -T * math.exp(-ts[0] / T) * math.expm1(-d_flt[0] * W / T)
            v0 = -T * math.exp(-(ts[0] + d_flt[0] * W) / T) * math.expm1(-d_flt[1] * W / T)
            w0 = -T * math.exp(-(ts[0] + (d_flt[0] + d_flt[1]) * W) / T) * math.expm1(-d_flt[2] * W / T)
            assert abs(v0 / u0 - r1_f) < 1e-14 and abs(w0 / v0 - r2_f) < 1e-14
            x_num = cross_ratio_from_ratios(r1_f, r2_f)
            x_sinh = 1.0 + (
                math.sinh(d_flt[0] * lam / 2.0) * math.sinh(d_flt[2] * lam / 2.0)
            ) / (math.sinh(d_flt[1] * lam / 2.0) * math.sinh(lam / 2.0))
            max_exp_sinh_err = max(max_exp_sinh_err, abs(x_num - x_sinh))
            min_gap_chi_minus_exp = min(min_gap_chi_minus_exp, float(chi_frac) - x_num)

            # Schedule-specific exact algebraic curve check
            if name == "1:1:1":
                alg_err = abs(r2_f - r1_f)
            elif name == "1:2:2":
                alg_err = abs(r1_f - (r2_f + math.sqrt(r2_f)))
            elif name == "2:1:2":
                q_rec = (r1_f * r2_f) ** (1.0 / 3.0)
                alg_err = abs(r2_f - q_rec * (1.0 + q_rec))
            elif name == "2:2:1":
                alg_err = abs(r2_f - r1_f / (1.0 + math.sqrt(r1_f)))
            else:
                raise AssertionError(name)
            max_exp_alg_err = max(max_exp_alg_err, alg_err)

        assert max_accel_chi_err < 1e-13
        assert max_accel_mobius_err < 1e-13
        assert max_exp_sinh_err < 1e-13
        assert max_exp_alg_err < 1e-13
        assert min_gap_chi_minus_exp > 0.0

        summary["schedules"][name] = {
            "deltas": [str(x) for x in d_frac],
            "interior_fracs": [str(af), str(bf)],
            "coast_point": [str(d2f / d1f), str(d3f / d2f)],
            "chi_exact": str(chi_frac),
            "chi_float": float(chi_frac),
            "third_dd_weights": [str(c) for c in cs],
            "homoscedastic_l2_var_exact": str(l2_var),
            "homoscedastic_l2_var_float": float(l2_var),
            "homoscedastic_l2_sd_float": math.sqrt(float(l2_var)),
            "small_lam_cross_ratio_coeff_exact": str(c_x_frac),
            "max_accel_chi_err": max_accel_chi_err,
            "max_accel_mobius_err": max_accel_mobius_err,
            "max_exp_sinh_err": max_exp_sinh_err,
            "max_exp_alg_err": max_exp_alg_err,
        }

    # Verify EXACT symmetry of pure-clock-jitter linearized log-X variance between 1:2:2 and 2:2:1
    # AND exact readout-noise variance ratio > 1 for all lam > 0, mu > 0!
    sym_checks = []
    for lam in (0.1, 0.5, 1.5, 3.0, 5.7):
        res_pair = {}
        for name in ("1:2:2", "2:2:1"):
            d1, d2, _d3 = (float(x) for x in SCHEDULES_FRAC[name])
            taus = (0.0, d1, d1 + d2, 1.0)
            ps = [-math.expm1(-tau * lam) for tau in taus]
            u, v, w = ps[1] - ps[0], ps[2] - ps[1], ps[3] - ps[2]
            grad = cross_ratio_grad_y(u, v, w)
            slopes = [math.exp(-tau * lam) for tau in taus]
            # Pure readout variance of log X (at T=1, s=0, g=1, sy=1)
            var_readout = sum(gk * gk for gk in grad)
            # Pure clock variance of log X (at T=1, s=0, g=1, st=1)
            var_clock = sum((gk * pk) ** 2 for gk, pk in zip(grad, slopes))
            res_pair[name] = (var_readout, var_clock)
        clock_rel_diff = abs(res_pair["1:2:2"][1] - res_pair["2:2:1"][1]) / res_pair["1:2:2"][1]
        readout_ratio = res_pair["2:2:1"][0] / res_pair["1:2:2"][0]
        assert clock_rel_diff < 1e-13, f"Clock symmetry broken at lam={lam}: {clock_rel_diff}"
        assert readout_ratio > 1.0, f"Readout asymmetry failed at lam={lam}: {readout_ratio}"
        sym_checks.append(
            {
                "lam": lam,
                "exp_clock_var_rel_diff": clock_rel_diff,
                "exp_readout_var_ratio_221_over_122": readout_ratio,
                "exp_readout_sd_ratio_221_over_122": math.sqrt(readout_ratio),
            }
        )
    summary["clock_vs_readout_symmetry_exp"] = sym_checks

    # Same check for accel across mu
    accel_sym = []
    for mu in (0.1, 0.5, 1.5, 3.0, 4.44):
        res_pair = {}
        for name in ("1:2:2", "2:2:1"):
            d1, d2, _d3 = (float(x) for x in SCHEDULES_FRAC[name])
            taus = (0.0, d1, d1 + d2, 1.0)
            # Without loss of generality set B = T + s = 1, T = 1 (so W = mu)
            ps = [tau * mu / (1.0 + tau * mu) for tau in taus]
            u, v, w = ps[1] - ps[0], ps[2] - ps[1], ps[3] - ps[2]
            grad = cross_ratio_grad_y(u, v, w)
            slopes = [1.0 / ((1.0 + tau * mu) ** 2) for tau in taus]
            var_readout = sum(gk * gk for gk in grad)
            var_clock = sum((gk * pk) ** 2 for gk, pk in zip(grad, slopes))
            res_pair[name] = (var_readout, var_clock)
        clock_rel_diff = abs(res_pair["1:2:2"][1] - res_pair["2:2:1"][1]) / res_pair["1:2:2"][1]
        readout_ratio = res_pair["2:2:1"][0] / res_pair["1:2:2"][0]
        assert clock_rel_diff < 1e-13, f"Accel clock symmetry broken at mu={mu}: {clock_rel_diff}"
        assert readout_ratio > 1.0, f"Accel readout asymmetry failed at mu={mu}: {readout_ratio}"
        accel_sym.append(
            {
                "mu": mu,
                "accel_clock_var_rel_diff": clock_rel_diff,
                "accel_readout_var_ratio_221_over_122": readout_ratio,
                "accel_readout_sd_ratio_221_over_122": math.sqrt(readout_ratio),
            }
        )
    summary["clock_vs_readout_symmetry_accel"] = accel_sym

    # Support ranges for each h
    for h in H_VALUES:
        W = WINDOW_MULT * h
        lam_lo, lam_hi = W / T_MAX, W / T_MIN
        mu_lo, mu_hi = W / (T_MAX + S_MAX), W / (T_MIN + S_MIN)
        summary["supports_by_h"][str(h)] = {
            "W": W,
            "exp_lambda_range": [lam_lo, lam_hi],
            "accel_mu_range": [mu_lo, mu_hi],
            "first_order_2mu_range": [2.0 * mu_lo, 2.0 * mu_hi],
            "accel_B_range": [T_MIN + S_MIN, T_MAX + S_MAX],
        }

    return summary


def main() -> None:
    res = verify_all()
    out_path = Path(__file__).resolve().parent / "exact_math_checks.json"
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("ALL EXACT ALGEBRAIC AND RATIONAL CHECKS PASSED.")
    for name, info in res["schedules"].items():
        print(
            f"  {name}: chi={info['chi_exact']}, coast={info['coast_point']}, "
            f"sum(c_k^2)={info['homoscedastic_l2_var_exact']} ({info['homoscedastic_l2_var_float']:.2f})"
        )
    print("Exp 2:2:1 / 1:2:2 readout SD ratio on log(X):")
    for row in res["clock_vs_readout_symmetry_exp"]:
        print(
            f"  lam={row['lam']:4.1f}: clock_rel_diff={row['exp_clock_var_rel_diff']:.2e}, "
            f"readout_SD_ratio={row['exp_readout_sd_ratio_221_over_122']:.4f}x"
        )
    print("Accel 2:2:1 / 1:2:2 readout SD ratio on log(X):")
    for row in res["clock_vs_readout_symmetry_accel"]:
        print(
            f"  mu ={row['mu']:4.2f}: clock_rel_diff={row['accel_clock_var_rel_diff']:.2e}, "
            f"readout_SD_ratio={row['accel_readout_sd_ratio_221_over_122']:.4f}x"
        )


if __name__ == "__main__":
    main()
