"""
High-Precision Numerical Audits for 'The Closure Obstruction' (v1.0 — Audit-Closed).

Four independent quantitative experiments testing the trade-off between coarse-graining closure and leakage:
  Audit 1: Finite-N Unitary Arrow-of-Time (Friedrichs discrete bath N = 8, 32, 128, 256 on [-W, W], W = 6.0).
           Verifies short-time Zeno quadratic flatness (g_total^2 * t^2), mid-time FGR exponential window
           ([2.0, min(12.0, 0.7*T_rev)]), true pre-revival minimum over t <= T_rev (full scientific precision),
           and interior first Poincare revival peak in [T_rev, min(T_rev + 4/Gamma, t_max)] with boundary assert.
  Audit 2: Periodic Ring (L = 64) under 2-site block coarse-graining comparing conserved Laplacian L_cons
           against strictly passive staggered loss V_loss = diag(0, -0.5, 0, -0.5, ...) (max eigenvalue <= 0).
           Verifies exact sin^2(4*pi*k/L) leakage across k = 0..16 (including BOTH the k=0 IR zero AND the
           k=L/4=16 fast UV block-aliasing zero), plus exact Schur-complement IR diffusion renormalization
           (naive closed -2*q^2 + Schur feedback +q^2 = true -q^2).
  Audit 3: 1D vs. 2D Ising Decimation vs. Onsager Exact K_c = (1/2) ln(1 + sqrt(2)):
           Includes exact 1D contraction, 2D naive 1-param closure failure, Maris-Kadanoff bond-moving
           (K_* = 0.5070, y_t = 1.070), genuine 2-parameter (K_1, K_2) flow (K_1* = 0.5070, y_t = 0.8213),
           K_4'-folded energy check (K_* = 0.5937), and the Berker-Ostlund diamond hierarchical lattice
           counterexample (exact 1-param closure K' = ln cosh(2K) WITH finite critical point K* = 0.6094).
  Audit 4: CPTP Bus-Plus-Classical-Broadcast Witness Scaling (k = 1..20, independent vs. block-4 vs. shared bus)
           and Markov Non-Lumpability Memory / Conditional Mutual Information vs. exact analytical (128/(9 ln 2))*eps^4.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from scipy.optimize import brentq

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"


def audit_1_unitary_zeno_fgr_poincare():
    """Exact diagonalization of 1 macro mode coupled to N equally-spaced bath modes on [-W, W] (W = 6.0)."""
    W = 6.0
    g_total = 0.65
    gamma_fgr = math.pi * (g_total ** 2) / W

    t_grid = np.linspace(0.0, 90.0, 3601)
    short_t = np.array([0.005, 0.01, 0.02, 0.05])
    out_n = {}
    profiles = {"t": t_grid, "fgr_exp": np.exp(-gamma_fgr * t_grid)}

    for N in (8, 32, 128, 256):
        dw = (2.0 * W) / N
        freqs = np.linspace(-W + 0.5 * dw, W - 0.5 * dw, N)
        g = g_total / math.sqrt(N)
        H = np.zeros((N + 1, N + 1), dtype=np.float64)
        H[1:, 1:] = np.diag(freqs)
        H[0, 1:] = g
        H[1:, 0] = g

        evals, evecs = np.linalg.eigh(H)
        c0_sq = evecs[0, :] ** 2

        amp = np.exp(-1j * np.outer(t_grid, evals)) @ c0_sq
        S_t = np.abs(amp) ** 2
        profiles[f"S_N{N}"] = S_t

        # Exact short-time Zeno verification: 1 - S(t) ~ g_total^2 * t^2
        S_short = np.abs(np.exp(-1j * np.outer(short_t, evals)) @ c0_sq) ** 2
        zeno_pred = (g_total ** 2) * (short_t ** 2)
        zeno_rel_err_0p01 = abs((1.0 - S_short[1]) - zeno_pred[1]) / zeno_pred[1]

        # Expected revival onset T_rev = 2*pi / dw; first echo peaks near T_rev + 2/Gamma (~ T_rev + 9.04)
        T_rev_pred = 2.0 * math.pi / dw
        win_hi = T_rev_pred + 4.0 / gamma_fgr
        revival_peak = None
        revival_t = None
        if win_hi <= t_grid[-1]:
            mask = (t_grid >= T_rev_pred) & (t_grid <= win_hi)
            sub_S = S_t[mask]
            sub_t = t_grid[mask]
            idx = int(np.argmax(sub_S))
            assert 0 < idx < len(sub_S) - 1, f"Revival peak clipped at window edge for N={N}"
            revival_peak = float(sub_S[idx])
            revival_t = float(sub_t[idx])

        # Mid-time FGR exponential window agreement t in [2.0, min(12.0, 0.7*T_rev)]
        t_hi = min(12.0, 0.7 * T_rev_pred)
        fgr_mae = None
        if t_hi > 2.5:
            m_fgr = (t_grid >= 2.0) & (t_grid <= t_hi)
            fgr_mae = float(np.mean(np.abs(S_t[m_fgr] - np.exp(-gamma_fgr * t_grid[m_fgr]))))

        # True minimum before revival onset t <= min(T_rev_pred, t_grid[-1])
        pre_mask = t_grid <= min(T_rev_pred, t_grid[-1])
        min_S_pre = float(np.min(S_t[pre_mask]))

        out_n[str(N)] = {
            "bath_modes_N": N,
            "level_spacing_dw": round(dw, 6),
            "predicted_revival_onset_T_rev": round(T_rev_pred, 4),
            "measured_first_revival_time": round(revival_t, 4) if revival_t is not None else None,
            "measured_first_revival_peak_S": round(revival_peak, 6) if revival_peak is not None else None,
            "zeno_t0p01_rel_err_vs_g2t2": float(f"{zeno_rel_err_0p01:.3e}"),
            "fgr_window_upper_t": round(t_hi, 4),
            "fgr_window_MAE": round(fgr_mae, 6) if fgr_mae is not None else None,
            "min_S_for_t_le_T_rev": float(f"{min_S_pre:.4e}"),
        }

    np.savez_compressed(RESULTS_DIR / "audit1_unitary_profiles.npz", **profiles)
    return {
        "half_bandwidth_W": W,
        "coupling_norm_g_total": g_total,
        "exact_zeno_d2S_dt2_0": round(-2.0 * g_total ** 2, 6),
        "continuum_FGR_rate_Gamma": round(gamma_fgr, 6),
        "N_sweep": out_n,
    }


def audit_2_ring_passive_loss_and_schur():
    """L=64 ring under 2-site block projection: exact sin^2(4*pi*k/L) across k=0..16 (showing both k=0 and k=16
    UV zero), passive staggered loss (max eig <= 0), and Schur-complement IR diffusion renormalization."""
    L = 64
    L_cons = np.zeros((L, L), dtype=np.float64)
    for i in range(L):
        L_cons[i, i] = -2.0
        L_cons[i, (i + 1) % L] = 1.0
        L_cons[i, (i - 1) % L] = 1.0

    # Strictly passive non-conserved loss: gamma = 0.5 on odd sites (identical to C2!)
    gamma = 0.5
    V_loss = np.diag([0.0 if i % 2 == 0 else -gamma for i in range(L)])
    L_passive = L_cons + V_loss
    max_eig_passive = float(np.max(np.linalg.eigvalsh(L_passive)))
    assert max_eig_passive <= 1e-12, f"Non-passive eigenvalue: {max_eig_passive}"

    P_blk = np.zeros((L, L), dtype=np.float64)
    for j in range(L // 2):
        P_blk[2 * j : 2 * j + 2, 2 * j : 2 * j + 2] = 0.5
    Q_blk = np.eye(L) - P_blk

    # Compute exact Schur-complement effective generator on the 32-dim block subspace:
    # Build orthonormal basis U_P (64x32) for P_blk and U_Q (64x32) for Q_blk
    U_P = np.zeros((L, L // 2), dtype=np.float64)
    U_Q = np.zeros((L, L // 2), dtype=np.float64)
    inv_rt2 = 1.0 / math.sqrt(2.0)
    for j in range(L // 2):
        U_P[2 * j, j] = inv_rt2
        U_P[2 * j + 1, j] = inv_rt2
        U_Q[2 * j, j] = inv_rt2
        U_Q[2 * j + 1, j] = -inv_rt2

    L_PP = U_P.T @ L_cons @ U_P
    L_PQ = U_P.T @ L_cons @ U_Q
    L_QQ = U_Q.T @ L_cons @ U_Q
    # Static Schur-complement effective operator (eliminating fast hidden modes at omega=0):
    L_schur = L_PP - L_PQ @ np.linalg.solve(L_QQ, L_PQ.T)

    ks = list(range(0, 17))
    cons_leak = []
    pass_leak = []
    naive_rate = []
    schur_rate = []
    true_rate = []
    x = np.arange(L)
    for k in ks:
        q = 2.0 * math.pi * k / L
        psi = np.exp(1j * q * x) / math.sqrt(L)
        psi_macro = P_blk @ psi
        norm_sq = float(np.vdot(psi_macro, psi_macro).real)
        lc = Q_blk @ (L_cons @ psi_macro)
        lp = Q_blk @ (L_passive @ psi_macro)
        cons_leak.append(float(np.vdot(lc, lc).real / norm_sq))
        pass_leak.append(float(np.vdot(lp, lp).real / norm_sq))

        # Rayleigh quotients on macro Fourier mode in 32-dim basis
        v_p = U_P.T @ psi_macro
        vp_norm_sq = float(np.vdot(v_p, v_p).real)
        r_naive = float((np.vdot(v_p, L_PP @ v_p) / vp_norm_sq).real)
        r_schur = float((np.vdot(v_p, L_schur @ v_p) / vp_norm_sq).real)
        r_true = -4.0 * (math.sin(0.5 * q) ** 2)
        naive_rate.append(r_naive)
        schur_rate.append(r_schur)
        true_rate.append(r_true)

    exact_formula = [math.sin(4.0 * math.pi * k / L) ** 2 for k in ks]
    max_abs_err = max(abs(a - b) for a, b in zip(cons_leak, exact_formula))
    assert max_abs_err < 1e-13
    assert cons_leak[0] < 1e-28 and cons_leak[16] < 1e-28  # BOTH k=0 and k=L/4=16 exact zeros!

    # Compare k=1 IR diffusion constant ratios
    ratio_naive_to_true_k1 = naive_rate[1] / true_rate[1]
    ratio_schur_to_true_k1 = schur_rate[1] / true_rate[1]

    return {
        "ring_size_L": L,
        "passive_loss_gamma": gamma,
        "passive_max_eigenvalue": float(f"{max_eig_passive:.4e}"),
        "k_values": ks,
        "conserved_leakage_norm_sq": [float(f"{v:.6e}") for v in cons_leak],
        "passive_loss_leakage_norm_sq": [float(f"{v:.6e}") for v in pass_leak],
        "conserved_k0_exact_zero": cons_leak[0] < 1e-28,
        "conserved_k16_uv_aliasing_exact_zero": cons_leak[16] < 1e-28,
        "passive_loss_k0_floor": round(pass_leak[0], 6),
        "exact_formula_sin2_4pik_over_L_max_err": float(f"{max_abs_err:.3e}"),
        "ir_k1_naive_rate": round(naive_rate[1], 7),
        "ir_k1_schur_rate": round(schur_rate[1], 7),
        "ir_k1_true_rate": round(true_rate[1], 7),
        "ir_k1_naive_over_true_ratio": round(ratio_naive_to_true_k1, 5),
        "ir_k1_schur_over_true_ratio": round(ratio_schur_to_true_k1, 5),
    }


def audit_3_ising_rg_and_counterexample():
    """1D Ising, 2D square-lattice decimation (naive, Maris-Kadanoff, 2-param flow, K4'-folded), and
    Berker-Ostlund diamond hierarchical lattice exact-closure counterexample."""
    K_onsager = 0.5 * math.log(1.0 + math.sqrt(2.0))
    K_grid = np.linspace(0.05, 1.4, 28)

    k1d_next = [0.5 * math.log(math.cosh(2.0 * K)) for K in K_grid]
    k2d_nn_naive = [0.25 * math.log(math.cosh(4.0 * K)) for K in K_grid]
    k2d_diag = [0.125 * math.log(math.cosh(4.0 * K)) for K in K_grid]
    k2d_k4 = [0.125 * math.log(1.0 - (math.tanh(2.0 * K) ** 4)) for K in K_grid]
    k2d_bond_moved = [0.375 * math.log(math.cosh(4.0 * K)) for K in K_grid]
    # Berker-Ostlund diamond hierarchical lattice: exact 1-param closure K' = ln cosh(2K)
    k_bo_diamond = [math.log(math.cosh(2.0 * K)) for K in K_grid]

    assert all(kn < K for kn, K in zip(k2d_nn_naive, K_grid))
    assert all(k1 < K for k1, K in zip(k1d_next, K_grid))
    assert all(k4 < 0.0 for k4 in k2d_k4)

    # 1. Maris-Kadanoff bond-moving (K_eff' = K_nn' + K_diag' = (3/8) ln cosh 4K)
    K_star_bm = brentq(lambda K: 0.375 * math.log(math.cosh(4.0 * K)) - K, 0.2, 1.2)
    lambda_t_bm = 1.5 * math.tanh(4.0 * K_star_bm)
    yt_bm = math.log(lambda_t_bm) / math.log(math.sqrt(2.0))

    # 2. Genuine 2-parameter (K1, K2) flow: K1' = K2 + (1/4) ln cosh(4*K1), K2' = (1/8) ln cosh(4*K1)
    # Fixed point has K1* = K_star_bm, K2* = (1/8) ln cosh(4*K1*); Jacobian J = [[tanh(4*K1*), 1], [0.5*tanh(4*K1*), 0]]
    t4 = math.tanh(4.0 * K_star_bm)
    J_2p = np.array([[t4, 1.0], [0.5 * t4, 0.0]], dtype=np.float64)
    lam_2p = float(np.max(np.linalg.eigvals(J_2p).real))
    yt_2p = math.log(lam_2p) / math.log(math.sqrt(2.0))

    # 3. K4'-folded ferromagnetic energy check: K_eff' = K_nn' + K_diag' + 0.5*K4'
    K_star_k4 = brentq(
        lambda K: 0.375 * math.log(math.cosh(4.0 * K)) + 0.0625 * math.log(1.0 - math.tanh(2.0 * K) ** 4) - K,
        0.2, 1.4,
    )

    # 4. Berker-Ostlund diamond hierarchical lattice fixed point (b = 2): ln cosh(2K) = K
    K_star_bo = brentq(lambda K: math.log(math.cosh(2.0 * K)) - K, 0.2, 1.2)
    lam_bo = 2.0 * math.tanh(2.0 * K_star_bo)
    yt_bo = math.log(lam_bo) / math.log(2.0)

    return {
        "onsager_exact_Kc": round(K_onsager, 7),
        "onsager_exact_yt": 1.0,
        "naive_closed_2d_has_finite_fixed_point": False,
        "exact_2d_K_nn_at_Kc": round(0.25 * math.log(math.cosh(4.0 * K_onsager)), 6),
        "exact_2d_K_diag_at_Kc": round(0.125 * math.log(math.cosh(4.0 * K_onsager)), 6),
        "exact_2d_K4_frustration_at_Kc": round(0.125 * math.log(1.0 - math.tanh(2.0 * K_onsager) ** 4), 6),
        "maris_kadanoff_bond_moved_Kc": round(K_star_bm, 6),
        "maris_kadanoff_Kc_rel_err_pct": round(100.0 * abs(K_star_bm - K_onsager) / K_onsager, 2),
        "maris_kadanoff_yt": round(yt_bm, 4),
        "maris_kadanoff_nu": round(1.0 / yt_bm, 4),
        "two_param_K1_K2_flow_K1_star": round(K_star_bm, 6),
        "two_param_K1_K2_flow_K2_star": round(0.125 * math.log(math.cosh(4.0 * K_star_bm)), 6),
        "two_param_K1_K2_flow_yt": round(yt_2p, 4),
        "two_param_K1_K2_flow_nu": round(1.0 / yt_2p, 4),
        "k4_folded_energy_Kc": round(K_star_k4, 6),
        "k4_folded_Kc_rel_err_pct": round(100.0 * abs(K_star_k4 - K_onsager) / K_onsager, 2),
        "berker_ostlund_exact_closure_Kc": round(K_star_bo, 6),
        "berker_ostlund_yt": round(yt_bo, 4),
        "K_grid": [round(float(K), 4) for K in K_grid],
        "K_1d_next": [round(v, 6) for v in k1d_next],
        "K_2d_nn_naive": [round(v, 6) for v in k2d_nn_naive],
        "K_2d_diag": [round(v, 6) for v in k2d_diag],
        "K_2d_k4": [round(v, 6) for v in k2d_k4],
        "K_2d_bond_moved": [round(v, 6) for v in k2d_bond_moved],
        "K_bo_diamond": [round(v, 6) for v in k_bo_diamond],
    }


def audit_4_cptp_witness_and_markov():
    """CPTP bus+classical-broadcast witness scaling (k=1..20) + Markov CMI vs exact (128/(9 ln 2))*eps^4."""
    c = 0.6
    ks = list(range(1, 21))
    witness_table = []
    for k in ks:
        m_blk4 = math.ceil(k / 4.0)
        def metrics(m_bus: int):
            cm = c ** m_bus
            return 0.5 * cm, 0.5 * (1.0 + cm ** 2), 0.5 * (1.0 - math.sqrt(1.0 - cm ** 2))

        g_i, f_i, e_i = metrics(k)
        g_b, f_b, e_b = metrics(m_blk4)
        g_s, f_s, e_s = metrics(1)
        witness_table.append({
            "k": k,
            "gamma_indep": g_i, "petz_F2_indep": f_i, "helstrom_err_indep": e_i,
            "gamma_blk4": g_b, "petz_F2_blk4": f_b, "helstrom_err_blk4": e_b,
            "gamma_shared": g_s, "petz_F2_shared": f_s, "helstrom_err_shared": e_s,
        })

    eps_vals = np.linspace(0.0, 0.25, 26)
    markov_rows = []
    cmi_analytic_coeff = 128.0 / (9.0 * math.log(2.0))  # exact leading O(eps^4) coefficient in bits!
    for eps in eps_vals:
        T = np.array([
            [0.5 - eps, 0.25, 0.25 + eps, 0.0],
            [0.25, 0.5 + eps, 0.0, 0.25 - eps],
            [0.25 + eps, 0.0, 0.5 - eps, 0.25],
            [0.0, 0.25 - eps, 0.25, 0.5 + eps],
        ], dtype=np.float64)
        groups = [[0, 1], [2, 3]]
        P3 = np.zeros((2, 2, 2), dtype=np.float64)
        for a in range(2):
            for b in range(2):
                for d in range(2):
                    val = 0.0
                    for i in groups[a]:
                        for j in groups[b]:
                            for m in groups[d]:
                                val += 0.25 * T[i, j] * T[j, m]
                    P3[a, b, d] = val

        P_ab = P3.sum(axis=2)
        P_bd = P3.sum(axis=0)
        P_b = P3.sum(axis=(0, 2))
        cmi_bits = 0.0
        for a in range(2):
            for b in range(2):
                for d in range(2):
                    if P3[a, b, d] > 0:
                        cmi_bits += P3[a, b, d] * math.log2(P3[a, b, d] * P_b[b] / (P_ab[a, b] * P_bd[b, d]))

        markov_rows.append({
            "eps": round(float(eps), 4),
            "Delta_frob_sq": round(4.0 * eps ** 2, 6),
            "delta_mem": round((16.0 / 3.0) * eps ** 2, 6),
            "cmi_bits": float(f"{cmi_bits:.8e}"),
            "cmi_leading_analytic_bits": float(f"{cmi_analytic_coeff * (eps ** 4):.8e}"),
        })

    small = [r for r in markov_rows if 0.01 <= r["eps"] <= 0.08]
    cmi_slope, _ = np.polyfit(np.log([r["eps"] for r in small]), np.log([r["cmi_bits"] for r in small]), 1)
    r_0p01 = [r for r in markov_rows if abs(r["eps"] - 0.01) < 1e-9][0]
    ratio_0p01 = r_0p01["cmi_bits"] / r_0p01["cmi_leading_analytic_bits"]

    return {
        "witness_overlap_c": c,
        "witness_k_sweep": witness_table,
        "markov_cmi_analytic_leading_coeff_bits": round(cmi_analytic_coeff, 6),
        "markov_cmi_ratio_vs_analytic_at_eps_0p01": round(ratio_0p01, 6),
        "markov_cmi_empirical_slope_0p01_to_0p08": round(float(cmi_slope), 4),
        "markov_max_eps_0p25_delta_mem": markov_rows[-1]["delta_mem"],
        "markov_max_eps_0p25_cmi_bits": markov_rows[-1]["cmi_bits"],
        "markov_sweep": markov_rows,
    }


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    res = {
        "audit_1_unitary_zeno_fgr_poincare": audit_1_unitary_zeno_fgr_poincare(),
        "audit_2_ring_passive_loss_and_schur": audit_2_ring_passive_loss_and_schur(),
        "audit_3_ising_rg_and_counterexample": audit_3_ising_rg_and_counterexample(),
        "audit_4_cptp_witness_and_markov": audit_4_cptp_witness_and_markov(),
    }
    out = RESULTS_DIR / "closure_numerical_results.json"
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("Audit 1:", json.dumps(res["audit_1_unitary_zeno_fgr_poincare"]["N_sweep"], indent=2))
    print("Audit 2:", {k: v for k, v in res["audit_2_ring_passive_loss_and_schur"].items() if not isinstance(v, list)})
    print("Audit 3:", {k: v for k, v in res["audit_3_ising_rg_and_counterexample"].items() if not isinstance(v, list)})
    print("Audit 4:", {k: v for k, v in res["audit_4_cptp_witness_and_markov"].items() if not isinstance(v, list)})


if __name__ == "__main__":
    main()
