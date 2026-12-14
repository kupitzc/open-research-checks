"""Generate Figure 1: Contradoxy phase transition and O(l^4) vacuum GW quadrupole check (colorblind-safe Orange-Teal-Lavender palette)."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)
data = json.loads((RESULTS / "iteration2_results.json").read_text(encoding="utf-8"))

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

ORANGE = "#D95F02"
TEAL = "#1B9E77"
LAVENDER = "#7570B3"
DARK = "#2B2D42"
MUTED = "#5C6773"

fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.9), dpi=220)

# --- Panel A: Discrete-to-Continuum Contradoxy Phase Transition ---
ax = axes[0]
curve = data["experiment_a_correlated_pixels"]["transition_curve"]
xs = [r["ell_over_ell_star"] for r in curve]
ax.plot(xs, [r["det_round_RMSE"] for r in curve], "o--", color=DARK, lw=2.0, ms=5.5, label="Hard integer pixels (round)")
ax.plot(xs, [r["stoch_rho_0.0_RMSE"] for r in curve], "s-", color=TEAL, lw=2.2, ms=5.5, label=r"Quantum clicks (indep., $\rho_{\mathrm{mode}} = 0$)")
ax.plot(xs, [r["stoch_rho_0.05_RMSE"] for r in curve], "^-", color=LAVENDER, lw=1.8, ms=5.2, label=r"Shared pixels ($\rho_{\mathrm{mode}} = 0.05$)")
ax.plot(xs, [r["stoch_rho_0.2_RMSE"] for r in curve], "d-", color=ORANGE, lw=1.8, ms=5.2, label=r"Shared pixels ($\rho_{\mathrm{mode}} = 0.20$)")
ax.plot(xs, [r["stoch_rho_0.5_RMSE"] for r in curve], "v:", color="#B2182B", lw=1.6, ms=4.8, label=r"Shared pixels ($\rho_{\mathrm{mode}} = 0.50$)")

ax.axvline(1.0, color=MUTED, ls=":", lw=1.2)
ax.axhline(0.10, color=MUTED, ls="-.", lw=1.0, alpha=0.75)
ax.text(1.04, 2.5, "ℓ = ℓ*\n(1-pixel scale)", fontsize=8.0, color=MUTED)
ax.text(0.51, 0.118, "10% RMSE", fontsize=7.8, color=MUTED)
ax.set_yscale("log")
ax.set_xlabel(r"Causal-diamond radius $\ell / \ell_*$ (4D boosted ensemble, $M = 2{,}000$)")
ax.set_ylabel(r"4D Einstein tensor $G_{\mu\nu}$ relative RMSE")
ax.set_title("A. Contradoxy Transition & Shared-Pixel Floor", fontweight="bold", pad=9)
ax.set_ylim(5e-4, 9.0)
ax.legend(frameon=True, facecolor="white", framealpha=0.95, fontsize=7.8, loc="lower left")

# Inset: M-saturation floor at ell = 0.85 ell_*
ins = ax.inset_axes([0.52, 0.54, 0.45, 0.41])
sat = data["experiment_a_correlated_pixels"]["m_saturation_at_0p85_ell_star"]
ms = [r["M_diamonds"] for r in sat]
ins.loglog(ms, [r["rho_0.0_RMSE"] for r in sat], "s-", color=TEAL, lw=1.6, ms=4, label=r"$\rho=0$")
ins.loglog(ms, [r["rho_0.05_RMSE"] for r in sat], "^-", color=LAVENDER, lw=1.5, ms=4, label=r"$\rho=0.05$")
ins.loglog(ms, [r["rho_0.2_RMSE"] for r in sat], "d-", color=ORANGE, lw=1.5, ms=4, label=r"$\rho=0.20$")
ins.set_title(r"Saturation floor at $\ell = 0.85\,\ell_*$", fontsize=7.8, pad=3)
ins.set_xlabel("Overlapping diamonds M", fontsize=7.2)
ins.set_ylabel("RMSE", fontsize=7.2)
ins.tick_params(labelsize=7)
ins.grid(True, alpha=0.25)

# --- Panel B: Exact S^2 Waist Angular Pixel Density on a Vacuum GW (+ & x) ---
ax2 = axes[1]
weyl = data["experiment_b_exact_s2_weyl_quadrupole"]
Exx, Exy = weyl["E_true_xx_xy"]
ell = weyl["geodesic_test_params"]["ell"]

phi = np.linspace(0, 2 * np.pi, 360)
r_x, r_y = np.cos(phi), np.sin(phi)
mod_true = -(ell**2 / 6.0) * (Exx * (r_x**2 - r_y**2) + 2.0 * Exy * r_x * r_y) * 1e6
Exx_r, Exy_r = weyl["E_recovered_from_S2_quadrupole_xx_xy"]
mod_rec = -(ell**2 / 6.0) * (Exx_r * (r_x**2 - r_y**2) + 2.0 * Exy_r * r_x * r_y) * 1e6

mono_val = weyl["monopole_deltaA_over_Aflat"]
q_err_pct = 100.0 * weyl["quadrupole_rel_err_vs_exact_TF_R3_ell08"]
ax2.axhline(0.0, color=DARK, ls="--", lw=1.8, label=rf"Monopole count $N$ (blind: $\delta A/A = {mono_val:.1e}$)")
ax2.plot(np.degrees(phi), mod_true, "-", color=TEAL, lw=2.5, label=r"Linearized vacuum GW tidal field $E_{ij}$ ($+$ & $\times$)")
ax2.plot(np.degrees(phi), mod_rec, ":", color=ORANGE, lw=2.4, label=rf"Recovered from $S^2$ waist quadrupole ({q_err_pct:.3f}% vs exact TF-$R_3$)")
ax2.fill_between(np.degrees(phi), 0, mod_true, color=TEAL, alpha=0.11)

ax2.set_xlim(0, 360)
ax2.set_ylim(-1.18, 1.18)
ax2.set_xticks([0, 90, 180, 270, 360])
ax2.set_xlabel(r"Azimuthal angle $\varphi$ around 2-sphere diamond waist $S^2$ (degrees)")
ax2.set_ylabel(r"Local area-pixel density shift $\delta n(\varphi) / n_0$ (ppm)")
ax2.set_title(r"B. Vacuum GW Recovery via $S^2$ Waist Quadrupole ($O(\ell^4)$)", fontweight="bold", pad=9)
ax2.legend(frameon=True, facecolor="white", framealpha=0.95, fontsize=7.8, loc="upper right")

box_txt = (
    r"Full 4D Riemann = 20/20 DOFs at $O(\ell^4)$:" + "\n"
    + r"• 10 Ricci ($G_{\mu\nu}$) $\leftarrow$ 10 boosted monopoles $N(u)$" + "\n"
    + r"• 10 Weyl ($E_{ij}, B_{ij}$) $\leftarrow$ 3 boosted $S^2$ quadrupoles $Q_{ab}(u)$" + "\n"
    + r"• $D = 2, 3$ waists ($S^0, S^1$): monopole only (0 Weyl)"
)
ax2.text(
    0.03, 0.04, box_txt, transform=ax2.transAxes, fontsize=7.8,
    bbox=dict(boxstyle="round,pad=0.42", facecolor="#F8F9FA", edgecolor="#CED4DA")
)

fig.tight_layout()
out_png = FIGURES / "causal_diamond_iteration2_fig.png"
fig.savefig(out_png, dpi=220)
print(f"Saved -> {out_png} ({out_png.stat().st_size} bytes)")
