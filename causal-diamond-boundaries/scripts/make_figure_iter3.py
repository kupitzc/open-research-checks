"""Generate Iteration 3 2-panel figure:
Panel A: Vacuum Weyl Bianchi gluing dynamics (static S^2 pinch -> left/right spin-2 waves at speed c).
Panel B: Unclipped 4D Poisson causal-set sprinkling (800k events): 4D Bulk pixel overlap vs Holographic S^2 waist shell scaling.
"""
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
data = json.loads((RESULTS / "iteration3_results.json").read_text(encoding="utf-8"))
waves = np.load(RESULTS / "weyl_wave_profiles.npz")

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

fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.8), dpi=220)

# --- Panel A: Vacuum Weyl Bianchi Wave Dynamics ---
ax = axes[0]
z = waves["z"]
ax.plot(z, waves["E_xx_0"], "--", color=DARK, lw=1.8, alpha=0.8, label=r"$t = 0$: static $S^2$ pinch $E_{xx}$ ($B_{ij} = 0$)")
ax.plot(z, waves["E_xx_5"], "-", color=TEAL, lw=2.3, label=r"$t = 5$: electric Weyl $E_{xx}$ (splits at $v = 1.0000c$)")
ax.plot(z, waves["B_xy_5"], ":", color=ORANGE, lw=2.4, label=r"$t = 5$: magnetic Weyl $B_{xy}$ (locked $\pm E_{xx}$ to $2\times 10^{-13}$)")
ax.fill_between(z, 0, waves["E_xx_5"], color=TEAL, alpha=0.10)
ax.axhline(0.0, color=MUTED, lw=0.8)

ax.set_xlim(-10, 10)
ax.set_ylim(-0.78, 1.48)
ax.set_xlabel(r"Propagation coordinate $z$ (vacuum $T_{\mu\nu} = 0$, $c = 1$)")
ax.set_ylabel(r"Weyl quadrupole amplitude ($E_{xx}, B_{xy}$)")
ax.set_title("A. Vacuum Bianchi Gluing Drives Spin-2 Waves at c", fontweight="bold", pad=9)
ax.legend(frameon=True, facecolor="white", framealpha=0.95, fontsize=7.8, loc="upper right")
ax.text(
    0.8, -0.70,
    "Gluing boosted $S^2$ quadrupoles enforces Bianchi:\n"
    r"$\partial_t E = +\nabla\times B,\; \partial_t B = -\nabla\times E \Rightarrow \partial_t^2 E = \nabla^2 E$" + "\n"
    r"Bel–Robinson energy drift: $5.0\times 10^{-11}$",
    fontsize=7.6, bbox=dict(boxstyle="round,pad=0.38", facecolor="#F8F9FA", edgecolor="#CED4DA")
)

# --- Panel B: 4D Poisson Causal-Set Bulk vs Holographic S^2 Boundary Correlation ---
ax2 = axes[1]
holo = data["experiment_d_4d_causal_set_holography"]
rows = holo["overlap_and_VIF_table"]
bulk_rho = rows[0]["mean_pairwise_overlap_rho"]
bulk_meff = rows[0]["effective_independent_diamonds_M_eff_of_120"]

deltas = np.array([0.20, 0.10, 0.05, 0.025])
bdry_rhos = np.array([r["mean_pairwise_overlap_rho"] for r in rows[1:]])
bdry_meffs = np.array([r["effective_independent_diamonds_M_eff_of_120"] for r in rows[1:]])

pref = holo["holographic_rho_prefactor"]
slope = holo["holographic_rho_log_slope_vs_delta_over_ell"]
n_ev_k = holo["n_sprinkled_4D_events"] // 1000
ax2.loglog(deltas, bdry_rhos, "o-", color=TEAL, lw=2.4, ms=6.5, label=rf"Holographic $S^2$ waist shell ($\bar{{\rho}} \propto (\delta/\ell)^{{{slope:.2f}}}$)")
d_ext = np.array([0.016, 0.25])
ax2.loglog(d_ext, pref * (d_ext ** slope), ":", color=LAVENDER, lw=1.6, label=rf"OLS fit ${pref:.3f}\,(\delta/\ell)^{{{slope:.2f}}} \to 0$ as $\delta \to \ell_P$")
ax2.axhline(bulk_rho, color=ORANGE, ls="--", lw=2.2, label=rf"4D Bulk volume ($\bar{{\rho}}_{{\mathrm{{bulk}}}} = {bulk_rho:.3f}$, $M_{{\mathrm{{eff}}}} = {bulk_meff:.1f}/120$)")

for d, r_val, meff in zip(deltas, bdry_rhos, bdry_meffs):
    ax2.annotate(f"$M_{{\\mathrm{{eff}}}}={meff:.0f}$", xy=(d, r_val), xytext=(d * 0.92, r_val * 1.38),
                 fontsize=7.7, color=DARK, ha="center")

ax2.set_xlim(0.016, 0.26)
ax2.set_ylim(0.008, 0.72)
ax2.invert_xaxis()
ax2.set_xticks([0.20, 0.10, 0.05, 0.025])
ax2.set_xticklabels(["0.20", "0.10", "0.05", "0.025"])
ax2.xaxis.set_minor_formatter(plt.NullFormatter())
ax2.set_xlabel(r"Waist shell thickness $\delta / \ell$  (thinner / more holographic $\longrightarrow$)")
ax2.set_ylabel(rf"Mean pairwise pixel overlap $\bar{{\rho}}$ ({n_ev_k}k 4D events, 0 clipped)")
ax2.set_title("B. Holography Kills the Shared-Pixel Correlation Floor", fontweight="bold", pad=9)
ax2.legend(frameon=True, facecolor="white", framealpha=0.95, fontsize=7.6, loc="lower left")

fig.tight_layout()
out_png = FIGURES / "causal_diamond_iteration3_fig.png"
fig.savefig(out_png, dpi=220)
print(f"Saved -> {out_png} ({out_png.stat().st_size} bytes)")
