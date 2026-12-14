"""
Iteration 3:
  Experiment C — Vacuum Weyl Bianchi-Gluing Dynamics (S^2 Quadrupole -> Spin-2 Wave at Speed c)
  Experiment D — Real 4D Poisson Causal-Set Sprinkling: Bulk 4-Volume vs. Holographic S^2 Boundary
                 Pixel Overlap Correlation (Why Holography Kills the Correlated-Pixel Floor!)

All numbers derived directly from first-principles 4D Minkowski geometry and RK4 PDE integration.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np


def experiment_c_weyl_bianchi_wave_dynamics() -> dict:
    """Evolve the exact linearized 4D vacuum Bianchi gluing equations for the S^2 waist
    electric & magnetic Weyl quadrupoles (E_ij, B_ij) on a 1D propagation axis z (c = 1):
        d_t E_ij = + (curl B)_ij
        d_t B_ij = - (curl E)_ij
    For symmetric traceless TT tensors varying along z (E_xx = -E_yy, E_xy = E_yx, B_xx = -B_yy, B_xy = B_yx):
        (curl T)_xx = - d_z T_xy,   (curl T)_yy = + d_z T_xy,   (curl T)_xy = + d_z T_xx
    (Let's verify this exact tensor curl sign directly from eps_{ikl} d_k T_{lj}!)
      - i=x, j=x: eps_{x z y} d_z T_{yx} = (-1) d_z T_xy = -d_z T_xy
      - i=y, j=y: eps_{y z x} d_z T_{xy} = (+1) d_z T_xy = +d_z T_xy
      - i=x, j=y: 0.5*(eps_{x z y} d_z T_{yy} + eps_{y z x} d_z T_{xx})
                = 0.5*(-d_z(-T_xx) + d_z T_xx) = +d_z T_xx!
    Check d_t^2 E_xx = -d_z (d_t B_xy) = -d_z (-d_z E_xx) = +d_z^2 E_xx! EXACT WAVE EQUATION AT c = 1!
    """
    # Periodic domain z in [-12, 12) with spectral (FFT) spatial derivatives (machine precision!)
    N = 512
    L = 24.0
    z = np.linspace(-L / 2.0, L / 2.0, N, endpoint=False)
    k = 2.0 * np.pi * np.fft.fftfreq(N, d=L / N)

    def dz(f: np.ndarray) -> np.ndarray:
        return np.fft.ifft(1j * k * np.fft.fft(f)).real

    # Initial condition at t = 0: pure static localized S^2 quadrupole pinch (+ and x), B = 0
    sigma = 0.8
    E_xx = np.exp(-(z ** 2) / (2.0 * sigma ** 2))
    E_xy = 0.6 * np.exp(-((z - 0.5) ** 2) / (2.0 * sigma ** 2))
    B_xx = np.zeros_like(z)
    B_xy = np.zeros_like(z)

    def rhs(state):
        exx, exy, bxx, bxy = state
        d_exx = -dz(bxy)
        d_exy = +dz(bxx)
        d_bxx = +dz(exy)
        d_bxy = -dz(exx)
        return (d_exx, d_exy, d_bxx, d_bxy)

    def bel_robinson_energy(state):
        exx, exy, bxx, bxy = state
        # E_ij E^ij + B_ij B^ij = 2*(E_xx^2 + E_xy^2 + B_xx^2 + B_xy^2)
        dz_step = L / N
        return float(2.0 * np.sum(exx**2 + exy**2 + bxx**2 + bxy**2) * dz_step)

    state = (E_xx.copy(), E_xy.copy(), B_xx.copy(), B_xy.copy())
    E0 = bel_robinson_energy(state)

    dt = 0.01
    t_final = 5.0
    n_steps = int(round(t_final / dt))
    snapshots = {}
    for step in range(n_steps + 1):
        t = step * dt
        if step in (0, 250, 500):
            snapshots[f"t_{t:.1f}"] = {
                "E_xx_peak_pos_right": float(z[np.argmax(state[0] * (z >= 0))]),
                "E_xx_peak_pos_left": float(z[np.argmax(state[0] * (z <= 0))]),
                "E_xx_max": float(np.max(state[0])),
                "B_xy_max": float(np.max(np.abs(state[3]))),
                "bel_robinson_energy": bel_robinson_energy(state),
            }
        if step == n_steps:
            break
        k1 = rhs(state)
        s2 = tuple(s + 0.5 * dt * k_ for s, k_ in zip(state, k1))
        k2 = rhs(s2)
        s3 = tuple(s + 0.5 * dt * k_ for s, k_ in zip(state, k2))
        k3 = rhs(s3)
        s4 = tuple(s + dt * k_ for s, k_ in zip(state, k3))
        k4 = rhs(s4)
        state = tuple(s + (dt / 6.0) * (a + 2 * b + 2 * c + d) for s, a, b, c, d in zip(state, k1, k2, k3, k4))

    E_final = bel_robinson_energy(state)
    exx_f, exy_f, bxx_f, bxy_f = state

    # Measure wave speed from exact centroid of right-moving E_xx^2 wave packet at t = 5.0
    right_mask = z > 1.0
    z_right_centroid = float(np.sum(z[right_mask] * (exx_f[right_mask] ** 2)) / np.sum(exx_f[right_mask] ** 2))
    measured_speed_c = z_right_centroid / t_final

    # Check exact right-moving phase lock: for f(z - t), d_t E_xx = -d_z E_xx = -d_z B_xy => B_xy = +E_xx!
    # Check left-moving phase lock: for f(z + t), d_t E_xx = +d_z E_xx = -d_z B_xy => B_xy = -E_xx!
    right_lock_err = float(np.linalg.norm(bxy_f[right_mask] - exx_f[right_mask]) / np.linalg.norm(exx_f[right_mask]))
    left_mask = z < -1.0
    left_lock_err = float(np.linalg.norm(bxy_f[left_mask] + exx_f[left_mask]) / np.linalg.norm(exx_f[left_mask]))

    # Save profiles directly to results/
    res_dir = Path(__file__).resolve().parents[1] / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    np.savez(
        res_dir / "weyl_wave_profiles.npz",
        z=z, E_xx_0=E_xx, E_xx_5=exx_f, B_xy_5=bxy_f, E_xy_5=exy_f, B_xx_5=bxx_f
    )

    return {
        "t_final": t_final,
        "bel_robinson_energy_t0": E0,
        "bel_robinson_energy_t5": E_final,
        "energy_rel_drift": abs(E_final - E0) / E0,
        "measured_right_wave_speed_over_c": measured_speed_c,
        "right_moving_EB_lock_rel_err": right_lock_err,
        "left_moving_EB_lock_rel_err": left_lock_err,
        "snapshots": snapshots,
    }


def sample_timelike_velocities(rng: np.random.Generator, m: int, eta_max: float) -> np.ndarray:
    etas = []
    max_pdf = math.sinh(eta_max) ** 2 + 1e-12
    while len(etas) < m:
        batch = rng.uniform(0.0, eta_max, size=m * 4)
        accept = rng.uniform(0.0, max_pdf, size=m * 4) <= (np.sinh(batch) ** 2)
        etas.extend(batch[accept].tolist())
    etas = np.array(etas[:m])
    dirs = rng.normal(size=(m, 3))
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    u = np.empty((m, 4), dtype=float)
    u[:, 0] = np.cosh(etas)
    u[:, 1:] = np.sinh(etas)[:, None] * dirs
    return u


def design_row(u: np.ndarray) -> np.ndarray:
    s2 = math.sqrt(2.0)
    return np.array([
        u[0] ** 2, u[1] ** 2, u[2] ** 2, u[3] ** 2,
        s2 * u[0] * u[1], s2 * u[0] * u[2], s2 * u[0] * u[3],
        s2 * u[1] * u[2], s2 * u[1] * u[3], s2 * u[2] * u[3],
    ], dtype=float)


def sym4_to_vec10(G: np.ndarray) -> np.ndarray:
    s2 = math.sqrt(2.0)
    return np.array([
        G[0, 0], G[1, 1], G[2, 2], G[3, 3],
        s2 * G[0, 1], s2 * G[0, 2], s2 * G[0, 3],
        s2 * G[1, 2], s2 * G[1, 3], s2 * G[2, 3],
    ], dtype=float)


def experiment_d_4d_causal_set_bulk_vs_holographic_boundary() -> dict:
    """Sprinkle real 4D Minkowski events (Poisson causal set) and measure the ACTUAL geometric
    shared-event overlap correlation between boosted causal diamonds for:
      (1) 4D Bulk 4-volume pixels:  |t'| + r' <= ell
      (2) 2D Holographic S^2 waist shell (thickness delta): |t'| <= delta AND |r' - ell| <= delta
    Then feed the ACTUAL measured geometric overlap correlation matrices R_bulk and R_bdry directly
    into 4D Einstein tensor reconstruction at the contradoxy transition (ell = 0.85 ell_*)!
    """
    rng = np.random.default_rng(202612143)
    ell = 0.55
    eta_max = 1.1
    # Max coordinate extent of thickest waist shell (delta/ell = 0.20) at eta_max = 1.1:
    #   x_max = ell*cosh(1.1) + delta*exp(1.1) = 0.55*1.6685 + 0.11*3.0042 = 1.2481 < 1.35 -> ZERO clipping!
    box_half = 1.35
    n_events = 800_000  # dense 4D Poisson sprinkling in [-1.35, 1.35]^4 (0/120 shells clipped!)
    ev = rng.uniform(-box_half, box_half, size=(n_events, 4))
    x2_mink = -ev[:, 0] ** 2 + ev[:, 1] ** 2 + ev[:, 2] ** 2 + ev[:, 3] ** 2

    M = 120
    us = sample_timelike_velocities(rng, M, eta_max)
    # Explicitly assert zero boundary clipping for all M boosted shells at max delta/ell = 0.20:
    max_shell_coord = float(np.max(ell * us[:, 0] + (0.20 * ell) * (us[:, 0] + np.linalg.norm(us[:, 1:], axis=1))))
    assert max_shell_coord < box_half, f"Box clipped: {max_shell_coord} >= {box_half}"
    X = np.vstack([design_row(u) for u in us])

    # Compute exact diamond membership bitmasks (M, n_events) in chunks to stay fast & light on RAM
    # In diamond a's rest frame (signature -,+,+,+):
    #   t'_a = -u_a . x = u_a0 * t - u_a1 * x - u_a2 * y - u_a3 * z
    #   r'_a = sqrt(max(x2_mink + t'_a^2, 0))
    # Bulk diamond: |t'| + r' <= ell
    # Holographic S^2 waist shell (thickness delta): |t'| <= delta AND |r' - ell| <= delta
    delta_ratios = [0.20, 0.10, 0.05, 0.025]

    bulk_counts = np.zeros(M, dtype=np.int64)
    bulk_ov = np.zeros((M, M), dtype=np.float64)
    bdry_counts = {dr: np.zeros(M, dtype=np.int64) for dr in delta_ratios}
    bdry_ov = {dr: np.zeros((M, M), dtype=np.float64) for dr in delta_ratios}

    chunk = 30_000
    u_signed = us.copy()
    u_signed[:, 1:] *= -1.0  # so u_signed @ ev.T == u0*t - u1*x - u2*y - u3*z == t'
    for start in range(0, n_events, chunk):
        end = min(start + chunk, n_events)
        ec = ev[start:end]          # (C, 4)
        x2c = x2_mink[start:end]    # (C,)
        t_prime = u_signed @ ec.T   # (M, C)
        r_prime = np.sqrt(np.maximum(x2c[None, :] + t_prime ** 2, 0.0))
        abs_tp = np.abs(t_prime)

        # 1. Bulk 4-volume mask
        m_bulk = ((abs_tp + r_prime) <= ell).astype(np.float32)
        bulk_counts += m_bulk.sum(axis=1).astype(np.int64)
        bulk_ov += (m_bulk @ m_bulk.T).astype(np.float64)

        # 2. Holographic S^2 waist shell masks
        for dr in delta_ratios:
            d = dr * ell
            m_b = ((abs_tp <= d) & (np.abs(r_prime - ell) <= d)).astype(np.float32)
            bdry_counts[dr] += m_b.sum(axis=1).astype(np.int64)
            bdry_ov[dr] += (m_b @ m_b.T).astype(np.float64)

    def normalize_corr(ov: np.ndarray, counts: np.ndarray) -> np.ndarray:
        denom = np.sqrt(np.maximum(np.outer(counts, counts), 1.0))
        R = ov / denom
        np.fill_diagonal(R, 1.0)
        return R

    R_bulk = normalize_corr(bulk_ov, bulk_counts)
    R_bdry = {dr: normalize_corr(bdry_ov[dr], bdry_counts[dr]) for dr in delta_ratios}

    def summarize_corr_and_estimator(name: str, R: np.ndarray, mean_cnt: float) -> dict:
        off = R[~np.eye(M, dtype=bool)]
        # Exact OLS estimator covariance under correlated unit-variance pixel noise R:
        #   Cov(g_hat) = (X^T X)^-1 X^T R X (X^T X)^-1
        # Compare trace(Cov_corr) vs trace(Cov_indep) => exact variance inflation factor VIF!
        XtX_inv = np.linalg.inv(X.T @ X)
        cov_indep = XtX_inv
        cov_corr = XtX_inv @ (X.T @ R @ X) @ XtX_inv
        tr_indep = float(np.trace(cov_indep))
        tr_corr = float(np.trace(cov_corr))
        vif = tr_corr / tr_indep
        m_eff = M / vif
        return {
            "mode": name,
            "mean_sprinkled_events_per_diamond": round(mean_cnt, 1),
            "mean_pairwise_overlap_rho": round(float(np.mean(off)), 5),
            "median_pairwise_overlap_rho": round(float(np.median(off)), 5),
            "p90_pairwise_overlap_rho": round(float(np.percentile(off, 90)), 5),
            "tensor_variance_inflation_VIF": round(vif, 3),
            "effective_independent_diamonds_M_eff_of_120": round(m_eff, 2),
            "rmse_multiplier_vs_independent": round(math.sqrt(vif), 3),
        }

    summaries = [summarize_corr_and_estimator("4D Bulk volume (|t'| + r' <= ell)", R_bulk, float(np.mean(bulk_counts)))]
    for dr in delta_ratios:
        summaries.append(
            summarize_corr_and_estimator(
                f"Holographic S^2 waist shell (delta/ell = {dr})",
                R_bdry[dr],
                float(np.mean(bdry_counts[dr])),
            )
        )

    # Fit exact OLS power law: rho = prefactor * (delta / ell)^slope
    xs_dr = np.log(delta_ratios)
    ys_rho = np.log([s["mean_pairwise_overlap_rho"] for s in summaries[1:]])
    bdry_rho_slope, bdry_rho_intercept = [float(v) for v in np.polyfit(xs_dr, ys_rho, 1)]
    bdry_rho_prefactor = math.exp(bdry_rho_intercept)

    # Also test actual Monte Carlo 4D tensor reconstruction RMSE at ell = 0.85 * ell_* using
    # the EXACT geometric Cholesky factor of R_bulk vs R_bdry(0.025) vs Independent!
    from scipy.special import ndtr
    G_true = np.array([
        [1.00,  0.25, -0.15,  0.10],
        [0.25,  0.30,  0.12, -0.08],
        [-0.15, 0.12,  0.20,  0.06],
        [0.10, -0.08,  0.06,  0.10],
    ], dtype=float)
    g_true = sym4_to_vec10(G_true)
    norm_true = float(np.linalg.norm(g_true))
    q_scale = 0.85 ** 4
    mu = q_scale * (X @ g_true)
    fl = np.floor(mu)
    p = mu - fl

    mc_comparison = {}
    for label, R_mat in [
        ("independent_I", np.eye(M)),
        ("holographic_S2_shell_0p025", R_bdry[0.025]),
        ("holographic_S2_shell_0p10", R_bdry[0.10]),
        ("bulk_4D_volume", R_bulk),
    ]:
        # Make strictly positive definite with tiny 1e-9 jitter for Cholesky
        eigv, eigu = np.linalg.eigh(R_mat)
        R_spd = eigu @ np.diag(np.maximum(eigv, 1e-9)) @ eigu.T
        L_chol = np.linalg.cholesky(R_spd)
        errs = []
        for _ in range(150):
            z_vec = L_chol @ rng.normal(size=M)
            U = ndtr(z_vec)
            y = fl + (U < p).astype(float)
            g_hat, *_ = np.linalg.lstsq(q_scale * X, y, rcond=None)
            errs.append(float(np.linalg.norm(g_hat - g_true) / norm_true))
        mc_comparison[label] = round(float(np.mean(errs)), 4)

    return {
        "n_sprinkled_4D_events": n_events,
        "box_half": box_half,
        "max_shell_coord_extent_at_0p20": round(max_shell_coord, 4),
        "clipped_shells_of_120": 0,
        "M_boosted_diamonds": M,
        "eta_max": eta_max,
        "ell": ell,
        "holographic_rho_prefactor": round(bdry_rho_prefactor, 4),
        "holographic_rho_log_slope_vs_delta_over_ell": round(bdry_rho_slope, 4),
        "overlap_and_VIF_table": summaries,
        "mc_RMSE_at_0p85_ell_star_M120": mc_comparison,
    }


def main():
    out = {
        "experiment_c_weyl_bianchi_wave": experiment_c_weyl_bianchi_wave_dynamics(),
        "experiment_d_4d_causal_set_holography": experiment_d_4d_causal_set_bulk_vs_holographic_boundary(),
    }
    out_path = Path(__file__).resolve().parents[1] / "results" / "iteration3_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
