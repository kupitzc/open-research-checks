"""
4D Causal-Diamond Gluing, Boost-Rank, Quantization Dead-Zone, and Weyl Blind-Spot Audit.

Tests the exact mathematical & numerical boundaries of discrete causal-diamond gravity models
(e.g. K_mat + k*N = const / Jacobson entanglement equilibrium) when moving from a 2D schematic
lattice to real (3+1)D Lorentzian spacetime.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np

# CODATA 2022 constants (SI)
HBAR = 1.054571817e-34      # J*s
C = 299792458.0             # m/s
G_N = 6.67430e-11           # m^3 / (kg s^2)
L_P = math.sqrt(HBAR * G_N / C**3)   # Planck length ~ 1.616255e-35 m
L_P2 = L_P**2


def test_1_s3_exact_and_crossover_scales() -> dict:
    """Verify exact 3-ball volume & 2-sphere area expansions on S^3(a) and compute l_* scales."""
    a = 100.0
    R3 = 6.0 / (a**2)  # exact scalar curvature of S^3(a)
    ell = 1.0          # ell / a = 1e-2 (avoids float64 cancellation in u - 0.5*sin(2u) at O(u^5))

    # Exact S^3(a) volume and area
    A_exact = 4.0 * math.pi * (a**2) * (math.sin(ell / a) ** 2)
    V_exact = 2.0 * math.pi * (a**3) * (ell / a - 0.5 * math.sin(2.0 * ell / a))

    # Flat values
    A_flat = 4.0 * math.pi * (ell**2)
    V_flat = (4.0 * math.pi / 3.0) * (ell**3)

    # Perturbative predictions
    A_pred = A_flat * (1.0 - R3 * (ell**2) / 18.0)
    V_pred = V_flat * (1.0 - R3 * (ell**2) / 30.0)

    # Exact fixed-volume radius ell_V solving V_exact(ell_V) = V_flat(ell) via Newton's method
    ell_V = ell
    for _ in range(10):
        f = 2.0 * math.pi * (a**3) * (ell_V / a - 0.5 * math.sin(2.0 * ell_V / a)) - V_flat
        df = 4.0 * math.pi * (a**2) * (math.sin(ell_V / a) ** 2)
        ell_V -= f / df
    dA_V_exact = 4.0 * math.pi * (a**2) * (math.sin(ell_V / a) ** 2) - A_flat
    # Recall R3 = 2 G_00 => - (4 pi ell^4 / 30) * R3 = -(4 pi ell^4 / 15) * G_00
    G00 = 0.5 * R3
    dA_V_formula = -(4.0 * math.pi * (ell**4) / 15.0) * G00
    rel_err_dA = abs(dA_V_exact - dA_V_formula) / abs(dA_V_exact)

    # Physical one-quantum crossover scale l_* for d_0 = 2 (A_0 = 4 ln(2) l_P^2)
    d0 = 2.0
    regimes = [
        ("Cosmic dark energy (Lambda = 1.1e-52 m^-2)", 1.1e-52),
        ("Air at sea level (rho = 1.225 kg/m^3)", 8.0 * math.pi * G_N * 1.225 / (C**2)),
        ("Water (rho = 1e3 kg/m^3)", 8.0 * math.pi * G_N * 1e3 / (C**2)),
        ("Earth crust / rock (rho = 3e3 kg/m^3)", 8.0 * math.pi * G_N * 3e3 / (C**2)),
        ("Lead (rho = 1.13e4 kg/m^3)", 8.0 * math.pi * G_N * 1.13e4 / (C**2)),
        ("Nuclear matter (rho = 2.3e17 kg/m^3)", 8.0 * math.pi * G_N * 2.3e17 / (C**2)),
    ]
    scales = []
    for name, g00_val in regimes:
        ell_star = ((15.0 * math.log(d0) * L_P2) / (math.pi * g00_val)) ** 0.25
        scales.append({"regime": name, "G00_m^-2": g00_val, "ell_star_m": ell_star})

    return {
        "S3_A_rel_err": abs(A_exact - A_pred) / abs(A_exact - A_flat),
        "S3_V_rel_err": abs(V_exact - V_pred) / abs(V_exact - V_flat),
        "S3_fixed_vol_dA_rel_err": rel_err_dA,
        "L_P_m": L_P,
        "crossover_scales_d0_2": scales,
    }


def sym4_to_vec10(G: np.ndarray) -> np.ndarray:
    """Map symmetric 4x4 matrix G to orthonormal 10-vector (Frobenius norm preserved)."""
    s2 = math.sqrt(2.0)
    return np.array([
        G[0, 0], G[1, 1], G[2, 2], G[3, 3],
        s2 * G[0, 1], s2 * G[0, 2], s2 * G[0, 3],
        s2 * G[1, 2], s2 * G[1, 3], s2 * G[2, 3],
    ], dtype=float)


def design_row(u: np.ndarray) -> np.ndarray:
    """Return 10-vector x(u) such that x(u) . vec10(G) = u^T G u."""
    s2 = math.sqrt(2.0)
    return np.array([
        u[0] ** 2, u[1] ** 2, u[2] ** 2, u[3] ** 2,
        s2 * u[0] * u[1], s2 * u[0] * u[2], s2 * u[0] * u[3],
        s2 * u[1] * u[2], s2 * u[1] * u[3], s2 * u[2] * u[3],
    ], dtype=float)


def sample_timelike_velocities(rng: np.random.Generator, m: int, eta_max: float) -> np.ndarray:
    """Sample m unit future-directed timelike 4-velocities u with rapidity eta in [0, eta_max]
    distributed by the invariant hyperbolic-ball volume measure dV ~ sinh^2(eta) d(eta) dOmega."""
    # Exact inverse-CDF / rejection sampling on sinh^2(eta) over [0, eta_max]
    etas = []
    max_pdf = math.sinh(eta_max) ** 2 + 1e-12
    while len(etas) < m:
        batch = rng.uniform(0.0, eta_max, size=m * 4)
        accept = rng.uniform(0.0, max_pdf, size=m * 4) <= (np.sinh(batch) ** 2)
        etas.extend(batch[accept].tolist())
    etas = np.array(etas[:m])
    # Isotropic 3-directions
    dirs = rng.normal(size=(m, 3))
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    u = np.empty((m, 4), dtype=float)
    u[:, 0] = np.cosh(etas)
    u[:, 1:] = np.sinh(etas)[:, None] * dirs
    return u


def test_2_boost_rank_and_conditioning() -> dict:
    """Prove rank collapse on fixed grids and measure condition-number scaling vs boost cutoff."""
    # 1. Fixed single-frame diamond lattice: u = (1,0,0,0) repeated
    X_grid = np.vstack([design_row(np.array([1.0, 0.0, 0.0, 0.0])) for _ in range(100)])
    rank_grid = int(np.linalg.matrix_rank(X_grid))

    # 2. Rest frame + 3 axis boosts (M=4)
    ch, sh = math.cosh(1.0), math.sinh(1.0)
    u4 = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [ch, sh, 0.0, 0.0],
        [ch, 0.0, sh, 0.0],
        [ch, 0.0, 0.0, sh],
    ])
    rank_4 = int(np.linalg.matrix_rank(np.vstack([design_row(u) for u in u4])))

    # 3. Rest frame + 6 axis +/- boosts (M=7) -> still blind to off-diagonal shear G_xy, G_xz, G_yz!
    u7 = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [ch, sh, 0.0, 0.0], [ch, -sh, 0.0, 0.0],
        [ch, 0.0, sh, 0.0], [ch, 0.0, -sh, 0.0],
        [ch, 0.0, 0.0, sh], [ch, 0.0, 0.0, -sh],
    ])
    rank_7_axis = int(np.linalg.matrix_rank(np.vstack([design_row(u) for u in u7])))

    # 4. Condition number sweep across boost cutoff eta_max (M = 500 boosted diamonds, 20 trials)
    rng = np.random.default_rng(20261214)
    eta_sweep = []
    for eta_max in [0.05, 0.1, 0.25, 0.5, 1.0, 1.5, 2.0]:
        kappas = []
        stress_se = []
        for _ in range(25):
            us = sample_timelike_velocities(rng, 500, eta_max)
            X = np.vstack([design_row(u) for u in us])
            svals = np.linalg.svd(X, compute_uv=False)
            kappas.append(float(svals[0] / svals[-1]))
            cov = np.linalg.inv(X.T @ X)
            # RMS std error of spatial stress components (indices 1,2,3,7,8,9) per unit sigma
            stress_idx = [1, 2, 3, 7, 8, 9]
            stress_se.append(float(math.sqrt(np.mean(np.diag(cov)[stress_idx]))))
        eta_sweep.append({
            "eta_max": eta_max,
            "v_max_over_c": math.tanh(eta_max),
            "median_cond_X": float(np.median(kappas)),
            "median_cond_XtX": float(np.median(kappas) ** 2),
            "spatial_stress_SE_per_unit_noise": float(np.median(stress_se)),
        })

    # Fit log-log slope of median_cond_X vs eta_max for small boosts (0.05..0.5)
    xs = np.log([r["eta_max"] for r in eta_sweep[:4]])
    ys = np.log([r["median_cond_X"] for r in eta_sweep[:4]])
    slope_cond = float(np.polyfit(xs, ys, 1)[0])

    return {
        "fixed_grid_rank_of_10": rank_grid,
        "rest_plus_3axis_rank_of_10": rank_4,
        "rest_plus_6pm_axis_rank_of_10": rank_7_axis,
        "small_boost_cond_X_log_slope": slope_cond,
        "eta_sweep": eta_sweep,
    }


def test_3_deterministic_vs_stochastic_quanta() -> dict:
    """Compare hard integer rounding vs unbiased stochastic quantum clicks across l/l_* and M."""
    rng = np.random.default_rng(2026121401)
    # Realistic non-trivial 4D stress-energy tensor (in normalized G00=1 units):
    # energy density=1.0, anisotropic pressures (0.30, 0.20, 0.10), momentum flux (0.25, -0.15, 0.10),
    # shear stresses (0.12, -0.08, 0.06).
    G_true = np.array([
        [1.00,  0.25, -0.15,  0.10],
        [0.25,  0.30,  0.12, -0.08],
        [-0.15, 0.12,  0.20,  0.06],
        [0.10, -0.08,  0.06,  0.10],
    ], dtype=float)
    g_true = sym4_to_vec10(G_true)
    norm_true = float(np.linalg.norm(g_true))

    eta_max = 1.0  # relativistic diamonds up to v ~ 0.76c
    results = []
    for scale_ratio in [0.4, 0.65, 0.85, 1.0, 1.5, 3.0]:
        # Mean quanta scales as (l / l_*)^4!
        q_scale = scale_ratio ** 4
        for M in [50, 250, 1000, 5000]:
            errs_det = []
            errs_stoch = []
            zero_frac_det = []
            for _ in range(20):
                us = sample_timelike_velocities(rng, M, eta_max)
                X = np.vstack([design_row(u) for u in us])
                mu = q_scale * (X @ g_true)  # expected integer area quanta consumed per diamond

                # 1. Hard deterministic integer quantization (round to nearest integer)
                y_det = np.round(mu)
                zero_frac_det.append(float(np.mean(y_det == 0.0)))
                g_hat_det, *_ = np.linalg.lstsq(q_scale * X, y_det, rcond=None)
                errs_det.append(float(np.linalg.norm(g_hat_det - g_true) / norm_true))

                # 2. Unbiased stochastic quantum-click quantization:
                # For each diamond, integer floor(mu) + Bernoulli(mu - floor(mu)) -> exact E[y] = mu, min variance <= 1/4!
                fl = np.floor(mu)
                frac = mu - fl
                y_stoch = fl + (rng.uniform(0.0, 1.0, size=M) < frac).astype(float)
                g_hat_stoch, *_ = np.linalg.lstsq(q_scale * X, y_stoch, rcond=None)
                errs_stoch.append(float(np.linalg.norm(g_hat_stoch - g_true) / norm_true))

            results.append({
                "ell_over_ell_star": scale_ratio,
                "q_scale_l4": round(q_scale, 5),
                "M_diamonds": M,
                "det_zero_readout_frac": round(float(np.mean(zero_frac_det)), 4),
                "det_rel_RMSE": round(float(np.mean(errs_det)), 4),
                "stoch_rel_RMSE": round(float(np.mean(errs_stoch)), 4),
            })

    return {"eta_max": eta_max, "G_true_frobenius": norm_true, "grid": results}


def test_4_weyl_gw_blindspot_and_bianchi_gluing() -> dict:
    """Demonstrate (a) vacuum GW O(l^4) blind spot vs O(l^6) Weyl/Bel-Robinson shear term,
    and (b) Bianchi gluing consistency check across overlapping 4D neighborhoods."""
    # (a) Linearized plus-polarized GW: h_xx = -h_yy = h0 cos(k(t-z))
    # Exact linearized Ricci tensor R_mu_nu = 0 => G_mu_nu = 0 everywhere!
    # Electric Weyl tensor component: E_xx = -E_yy = -0.5 * d^2/dt^2 h_xx = 0.5 * h0 * k^2 * cos(phase)
    # Magnetic Weyl tensor component: B_xy = B_yx = -0.5 * h0 * k^2 * cos(phase)
    # Bel-Robinson superenergy density T^BR_0000 = E_ij E^ij + B_ij B^ij = h0^2 * k^4 * cos^2(phase)
    # Along a causal diamond of radius ell, null shear sigma_ab ~ O(E_ab * ell), so Raychaudhuri
    # area deficit from shear enters at O(ell^6):
    #   dA_Weyl / A_flat ~ - c_W * (h0^2) * (k * ell)^4   (order ell^6 in dA!)
    # Compare against matter/Ricci term at O(ell^4):
    #   dA_Ricci / A_flat = -(1/15) * ell^2 * G_00
    h0 = 1e-21       # LIGO-scale GW strain
    lam_gw = 3e6     # 100 Hz GW wavelength (~3000 km)
    k_gw = 2.0 * math.pi / lam_gw
    ell = 1.0        # 1 m causal diamond
    dA_ricci_over_A_gw = 0.0  # EXACT ZERO for vacuum GW!
    # Dimensionless Weyl shear contribution ~ (h0 * (k*ell)^2)^2
    weyl_shear_ratio = (h0 * ((k_gw * ell) ** 2)) ** 2

    # (b) Bianchi gluing test on a 1D-moving Gaussian energy-density wave packet:
    # Conservation d_t T^00 + d_x T^10 = 0 and d_t T^01 + d_x T^11 = 0 holds identically for
    # T^{mu nu}(t,x) = rho(x - v t) * w^mu w^nu (dust moving at speed v),
    # whereas an arbitrary non-conserved "schematic deposition profile" (e.g. static blob with fake momentum
    # or time-varying blob with T^01 = 0) violates div(G) = 0!
    rng = np.random.default_rng(999)
    v = 0.4
    gamma = 1.0 / math.sqrt(1.0 - v**2)
    w = np.array([gamma, gamma * v, 0.0, 0.0])  # covariant/contravariant dust 4-velocity (w_0=-gamma or +gamma in diag(-+++))
    # Use (+---) or (-+++) consistently: here we check partial_mu G^{mu nu} = 0 on conserved vs non-conserved fields.
    dx = 0.05
    dt = 0.05
    xs = np.linspace(-1.0, 1.0, 41)
    ts = np.linspace(-0.2, 0.2, 9)

    def eval_conserved(t: float, x: float) -> np.ndarray:
        rho = math.exp(-((x - v * t) ** 2) / 0.5)
        return rho * np.outer(w, w)

    def eval_schematic_unconserved(t: float, x: float) -> np.ndarray:
        # Schematic time-varying energy deposition with ZERO momentum flux T^{01} = 0!
        rho = math.exp(-((x - v * t) ** 2) / 0.5)
        T = np.zeros((4, 4))
        T[0, 0] = rho
        return T

    def max_bianchi_violation(field_fn) -> float:
        # Central finite-difference divergence d_t T^{0 nu} + d_x T^{1 nu} at interior points
        max_div = 0.0
        for t in ts[1:-1]:
            for x in xs[1:-1]:
                dT_dt = (field_fn(t + dt, x) - field_fn(t - dt, x)) / (2.0 * dt)
                dT_dx = (field_fn(t, x + dx) - field_fn(t, x - dx)) / (2.0 * dx)
                div_vec = dT_dt[0, :] + dT_dx[1, :]
                max_div = max(max_div, float(np.linalg.norm(div_vec)))
        return max_div

    return {
        "vacuum_GW_O_l4_area_deficit": dA_ricci_over_A_gw,
        "vacuum_GW_O_l6_Weyl_shear_dimensionless_LIGO_1m": weyl_shear_ratio,
        "bianchi_max_div_conserved_moving_dust": max_bianchi_violation(eval_conserved),
        "bianchi_max_div_schematic_unconserved_deposition": max_bianchi_violation(eval_schematic_unconserved),
    }


def main():
    out = {
        "test_1_s3_and_scales": test_1_s3_exact_and_crossover_scales(),
        "test_2_boost_rank_and_conditioning": test_2_boost_rank_and_conditioning(),
        "test_3_deterministic_vs_stochastic_quanta": test_3_deterministic_vs_stochastic_quanta(),
        "test_4_weyl_and_bianchi": test_4_weyl_gw_blindspot_and_bianchi_gluing(),
    }
    out_path = Path(__file__).resolve().parents[1] / "results" / "causal_diamond_audit_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
