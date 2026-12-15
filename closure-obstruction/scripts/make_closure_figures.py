"""Generate 2 publication-grade 2-panel figures for 'The Closure Obstruction' (v1.0 — Audit-Closed)."""
from __future__ import annotations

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

data = json.loads((RESULTS / "closure_numerical_results.json").read_text(encoding="utf-8"))
prof = np.load(RESULTS / "audit1_unitary_profiles.npz")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

TEAL = "#1B9E77"
ORANGE = "#D95F02"
PURPLE = "#7570B3"
DARK = "#22223B"
GOLD = "#E6AB02"

# --- Figure 1: Panel A (Unitary Zeno -> FGR -> Poincare Revival) & Panel B (Ising RG + Berker-Ostlund) ---
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.5), dpi=220)

t = prof["t"]
ax1.semilogy(t, prof["fgr_exp"], "--", color=DARK, lw=1.7, label=r"Continuum FGR ($e^{-\Gamma t}$, $\Gamma = \pi g^2/W$)")
ax1.semilogy(t, prof["S_N32"], color=ORANGE, lw=1.7, alpha=0.90, label=r"$N = 32$ bath (1st revival $0.647$ at $t=24.9$)")
ax1.semilogy(t, prof["S_N128"], color=TEAL, lw=2.0, label=r"$N = 128$ bath (min $4.1\times 10^{-10}$, revives $0.555$ at $t=76.1$)")
ax1.semilogy(t, prof["S_N256"], ":", color=PURPLE, lw=2.0, label=r"$N = 256$ bath (follows FGR through $t = 88$)")
ax1.set_xlim(0, 88)
ax1.set_ylim(2e-7, 2.5)
ax1.set_xlabel(r"Time $t$ (inverse-energy units; $W = 6.0$)")
ax1.set_ylabel(r"Macro survival probability $S(t)$")
ax1.set_title("A. Reversible Bath: Zeno Flatness, FGR, & Revivals", fontweight="bold", pad=8)
ax1.legend(loc="lower left", frameon=True, facecolor="white", framealpha=0.94, fontsize=7.5)

# Place short-time Zeno inset cleanly in the open middle-left gap? Wait: look at t=0..50, y=1e-3..1e-1 vs t=35..65, y=1e-4..1e-1!
# At t=38..66, y=3e-5..1e-2 is 100% EMPTY (below N=32 orange revivals at y>0.04 and right of N=128 decay)!
ax_in = ax1.inset_axes([0.39, 0.31, 0.35, 0.36])
m_s = t <= 0.65
ax_in.plot(t[m_s], 1.0 - prof["fgr_exp"][m_s], "--", color=DARK, lw=1.3, label=r"Markov $1-e^{-\Gamma t}$")
ax_in.plot(t[m_s], 1.0 - prof["S_N128"][m_s], color=TEAL, lw=1.8, label=r"Unitary $1-S(t)$")
ax_in.plot(t[m_s], (0.65 ** 2) * (t[m_s] ** 2), ":", color=ORANGE, lw=1.6, label=r"Zeno $\|\Delta\|^2 t^2$")
ax_in.set_xlim(0, 0.65)
ax_in.set_ylim(0, 0.16)
ax_in.set_title("Short-time Zeno no-go", fontsize=7.6, pad=2)
ax_in.tick_params(labelsize=7.0)
ax_in.legend(loc="upper left", frameon=False, fontsize=6.4)

# Panel B: 1D, 2D Square-Lattice, and Berker-Ostlund Counterexample RG Flows
rg = data["audit_3_ising_rg_and_counterexample"]
K = np.array(rg["K_grid"])
ax2.plot(K, K, ":", color="#666666", lw=1.3, label=r"Fixed-point diagonal $K' = K$")
ax2.plot(K, rg["K_1d_next"], color=PURPLE, lw=1.9, label=r"1D exact (closed): no finite $K_c$")
ax2.plot(K, rg["K_2d_nn_naive"], color=ORANGE, lw=2.0, label=r"2D sq. naive 1-param ($K_{\mathrm{nn}}'$): misses $K_c$")
ax2.plot(K, rg["K_2d_bond_moved"], color=TEAL, lw=2.2, label=r"2D sq. Maris–Kadanoff ($K_{\mathrm{nn}}'+K_{\mathrm{diag}}'$): $K_*=0.507$")
ax2.plot(K, rg["K_bo_diamond"], "--", color=GOLD, lw=1.9, label=r"Berker–Ostlund diamond (exact closed!): $K_*=0.609$")
ax2.plot(K, np.abs(rg["K_2d_k4"]), "-.", color=DARK, lw=1.5, label=r"2D sq. 4-spin defect $|K_4'| = -\frac{1}{8}\ln(1-\tanh^4 2K)$")
ax2.axvline(rg["onsager_exact_Kc"], color=TEAL, ls=":", lw=1.3, alpha=0.8)
ax2.scatter([rg["maris_kadanoff_bond_moved_Kc"], rg["berker_ostlund_exact_closure_Kc"]],
            [rg["maris_kadanoff_bond_moved_Kc"], rg["berker_ostlund_exact_closure_Kc"]],
            color=[TEAL, GOLD], s=40, zorder=5, edgecolors=DARK, linewidths=0.6)
ax2.annotate(f"Onsager $K_c={rg['onsager_exact_Kc']:.3f}$", xy=(rg["onsager_exact_Kc"], 0.34), xytext=(0.84, 0.34),
             fontsize=7.9, color=TEAL, fontweight="bold", arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.0))
ax2.set_xlim(0.05, 1.35)
ax2.set_ylim(0.0, 1.38)
ax2.set_xlabel(r"Bare coupling $K = J / k_B T$")
ax2.set_ylabel(r"Decimated coupling $K'$ (or $|K_4'|$)")
ax2.set_title("B. Ising RG: Square-Lattice Truncation vs. Hierarchical Closure", fontweight="bold", pad=8)
ax2.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.92, fontsize=7.0)

fig.tight_layout(pad=1.4)
fig.savefig(FIGURES / "closure_fig1_arrow_rg.png", bbox_inches="tight")
plt.close(fig)

# --- Figure 2: Panel A (CPTP Witness-Coherence-Correlation) & Panel B (Markov Memory + Full k=0..16 Ring Sweep) ---
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.5), dpi=220)

w_rows = data["audit_4_cptp_witness_and_markov"]["witness_k_sweep"]
ks = np.array([r["k"] for r in w_rows])
ax1.semilogy(ks, [r["gamma_indep"] for r in w_rows], "o-", color=TEAL, lw=2.0, ms=4.5,
             label=r"Independent ($m=k$ bus qubits): $\gamma = \frac{1}{2}c^k$")
ax1.semilogy(ks, [r["gamma_blk4"] for r in w_rows], "s-", color=PURPLE, lw=1.9, ms=4.5,
             label=r"Block-4 classical broadcast ($m=\lceil k/4 \rceil$): slower decay")
ax1.semilogy(ks, [r["gamma_shared"] for r in w_rows], "--", color=ORANGE, lw=2.1,
             label=r"Shared bus ($m=1$): frozen $\gamma = 0.30$ (no consensus gain)")
ax1.semilogy(ks, [r["helstrom_err_indep"] for r in w_rows], ":", color=DARK, lw=1.6,
             label=r"Indep. collective Helstrom error $p_{\mathrm{err}}^{(k)}$")
ax1.set_xlim(1, 20)
ax1.set_xticks([1, 4, 8, 12, 16, 20])
ax1.set_ylim(1e-5, 0.65)
ax1.set_xlabel(r"Number of witness qubits $k$ (bus overlap $c = 3/5$)")
ax1.set_ylabel(r"Residual coherence $\gamma$ / Helstrom error $p_{\mathrm{err}}$")
ax1.set_title("A. CPTP Witness Objectivity vs. Coherence Under Correlation", fontweight="bold", pad=8)
ax1.legend(loc="lower left", frameon=True, facecolor="white", framealpha=0.92, fontsize=7.5)

# Panel B: Markov non-lumpability memory & Full k=0..16 ring sweep (explicitly showing k=16 UV zero!)
m_rows = data["audit_4_cptp_witness_and_markov"]["markov_sweep"]
eps = np.array([r["eps"] for r in m_rows])
dmem = np.array([r["delta_mem"] for r in m_rows])
cmi = np.array([r["cmi_bits"] for r in m_rows])

ax2.plot(eps, dmem, "o-", color=TEAL, lw=2.1, ms=4.2, markevery=2,
         label=r"2-step gap $\delta_{\mathrm{mem}} = \frac{16}{3}\epsilon^2 = \frac{4}{3}\|\Delta\|_F^2$ ($p=\frac{1}{4}$ family)")
ax2.plot(eps, cmi, "s--", color=ORANGE, lw=1.9, ms=4.2, markevery=2,
         label=r"CMI $I(Y_{t+1};Y_{t-1}\mid Y_t)$ [bits; $\approx \frac{128}{9\ln 2}\epsilon^4$]")
ax2.set_xlim(0.0, 0.255)
ax2.set_ylim(-0.01, 0.36)
ax2.set_xlabel(r"Lumpability asymmetry $\epsilon$ ($\|\Delta\|_F = 2\epsilon$)")
ax2.set_ylabel(r"Emergent macro memory (prob. gap / bits)")
ax2.set_title(r"B. Memoryless Micro-Chain Generates Macro Memory ($\Delta \neq 0$)", fontweight="bold", pad=8)
ax2.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.92, fontsize=7.5)

# Inset showing FULL k = 0..16 ring sweep (BOTH k=0 IR zero AND k=16 UV block-aliasing zero!)
hyd = data["audit_2_ring_passive_loss_and_schur"]
ax_in2 = ax2.inset_axes([0.11, 0.39, 0.47, 0.38])
k_hyd = np.array(hyd["k_values"])
ax_in2.plot(k_hyd, hyd["passive_loss_leakage_norm_sq"], "--", color=ORANGE, lw=1.5, label=r"Passive loss ($\gamma=0.5$)")
ax_in2.plot(k_hyd, hyd["conserved_leakage_norm_sq"], "-", color=PURPLE, lw=1.8, label=r"Conserved ($\sin^2\frac{4\pi k}{L}$)")
ax_in2.scatter([0, 16], [0, 0], color=PURPLE, s=22, zorder=5)
ax_in2.annotate("UV zero ($k=L/4$)", xy=(16, 0.01), xytext=(9.0, 0.08), fontsize=6.3, color=PURPLE,
                arrowprops=dict(arrowstyle="->", color=PURPLE, lw=0.8))
ax_in2.set_xlim(-0.5, 16.8)
ax_in2.set_xticks([0, 4, 8, 12, 16])
ax_in2.set_ylim(-0.06, 1.50)
ax_in2.set_xlabel(r"Mode $k$ ($L=64$ ring)", fontsize=7.1)
ax_in2.set_ylabel(r"$\|\Delta(k)\|^2$", fontsize=7.1)
ax_in2.set_title("2-site block leakage (IR & UV zeros)", fontsize=7.4, pad=2)
ax_in2.tick_params(labelsize=6.9)
ax_in2.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.85, fontsize=6.2)

fig.tight_layout(pad=1.4)
fig.savefig(FIGURES / "closure_fig2_witness_markov.png", bbox_inches="tight")
plt.close(fig)
print("Saved audit-closed v1.0 figures cleanly.")
