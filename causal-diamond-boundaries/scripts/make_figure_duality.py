"""Generate Figure 3: Boundary-vs-Bulk Correlation Duality (Spacetime Holography vs Monolithic QEC)."""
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
duality = json.loads((RESULTS / "surface_code_duality.json").read_text(encoding="utf-8"))
iter3 = json.loads((RESULTS / "iteration3_results.json").read_text(encoding="utf-8"))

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

fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.7), dpi=220)

# --- Panel A: Nature's side — Holographic Boundary Decoupling Protects Smooth Classicality ---
ax = axes[0]
rows = iter3["experiment_d_4d_causal_set_holography"]["overlap_and_VIF_table"]
bulk_vif = rows[0]["tensor_variance_inflation_VIF"]
deltas = np.array([0.20, 0.10, 0.05, 0.025])
bdry_vifs = np.array([r["tensor_variance_inflation_VIF"] for r in rows[1:]])
ell_over_delta = 1.0 / deltas  # scale ratio ell / delta

ax.plot(ell_over_delta, bdry_vifs, "o-", color=TEAL, lw=2.4, ms=6.5, label=r"Holographic $S^2$ waist (VIF $\to 1.0$ as $\ell/\delta \to \infty$)")
ax.axhline(bulk_vif, color=ORANGE, ls="--", lw=2.2, label=rf"4D Bulk volume (VIF $= {bulk_vif:.2f}\times$, invariant floor)")
ax.axhline(1.0, color=MUTED, ls=":", lw=1.2, label="Ideal independent reviewers (VIF = 1.0)")
ax.set_xscale("log")
ax.set_xticks([5, 10, 20, 40])
ax.set_xticklabels(["5×", "10×", "20×", "40×"])
ax.xaxis.set_minor_formatter(plt.NullFormatter())
ax.set_ylim(0.7, 6.3)
ax.set_xlabel(r"Macroscopic scale ratio $\ell / \delta$  (larger causal diamond $\longrightarrow$)")
ax.set_ylabel("4D Einstein tensor variance inflation (VIF)")
ax.set_title("A. Gravity: Boundary Isolation Stabilizes Classicality", fontweight="bold", pad=9)
ax.legend(frameon=True, facecolor="white", framealpha=0.95, fontsize=7.8, loc="center right")

# --- Panel B: Engineering's side — Monolithic QEC Hits Correlated Burst Floor ---
ax2 = axes[1]
c6 = duality["curves"]["eps0_1e-06"]["area_coupled"]
c8 = duality["curves"]["eps0_1e-08"]["area_coupled"]
c10 = duality["curves"]["eps0_1e-10"]["area_coupled"]
ds = [r["d"] for r in c6]

s6, s8, s10 = duality["summary"]
ax2.semilogy(ds, [r["p_indep"] for r in c6], "--", color=DARK, lw=1.9, label=r"Independent errors only ($\Lambda = 2.14$)")
ax2.semilogy(ds, [r["p_total_area_floor"] for r in c6], "o-", color=ORANGE, lw=2.1, ms=4.0, label=rf"Area-coupled bursts ($\epsilon_0 = 10^{{-6}}$): opt $d={s6['d_optimal_monolithic_area_coupled']}$")
ax2.semilogy(ds, [r["p_total_area_floor"] for r in c8], "s-", color=LAVENDER, lw=2.1, ms=4.0, label=rf"Area-coupled bursts ($\epsilon_0 = 10^{{-8}}$): opt $d={s8['d_optimal_monolithic_area_coupled']}$")
ax2.semilogy(ds, [r["p_total_area_floor"] for r in c10], "^-", color=TEAL, lw=2.1, ms=4.0, label=rf"Area-coupled bursts ($\epsilon_0 = 10^{{-10}}$): opt $d={s10['d_optimal_monolithic_area_coupled']}$")

ax2.set_xlim(2, 55)
ax2.set_ylim(1e-10, 2e-2)
ax2.set_xlabel(r"Surface-code distance $d$  (assumed monolithic footprint $\propto d^2$)")
ax2.set_ylabel("Logical error rate per cycle (conditional stylized model)")
ax2.set_title(r"B. Stylized QEC: Assumed $d^2$ Bursts Cap Monolithic Scale", fontweight="bold", pad=9)
ax2.legend(frameon=True, facecolor="white", framealpha=0.95, fontsize=7.6, loc="lower left")

fig.tight_layout()
out_png = FIGURES / "causal_diamond_duality_fig.png"
fig.savefig(out_png, dpi=220)
print(f"Saved -> {out_png} ({out_png.stat().st_size} bytes)")
