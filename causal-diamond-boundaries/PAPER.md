# Boundaries That Glue: Four-Dimensional Causal-Diamond Curvature Recovery, Holographic Anti-Correlation, and the Physical Limits of Macroscopic Quantum Scaling

*A Physics Update to The One True Theory (R38)*

**Colin N. Kupitz** (ORCID: `0000-0002-4943-0859`)  
**Version:** `v1.1` (`C3 / Tier 3 Working Paper` · December 14, 2026)  
**Article Type:** Conditional Formal Analysis & Computational Audit  
**Status:** `Version: v1.1 (full audit-closed)` · `Audit: Mira (OpenAI Codex — full independent audit + focused 4-file audit) + fresh-context blind P3 physics audit — all CRITICAL, MAJOR, and MINOR findings repaired and re-executed (v1.1 explicitly resolves the geodesic-sphere vs. light-cone-waist surface distinction and sign flip)` · `Human Sign-Off: Full human approval and public-release authorization by Colin N. Kupitz (2026-12-14)` · `Peer Review: Open (not externally journal peer-reviewed)`  
**Provenance & AI Disclosure:** Research direction, cross-domain conceptual synthesis, structural hypotheses, and human author sign-off by Colin N. Kupitz; exact rational ($\mathbb{Q}$) verifications, geodesic/PDE/causal-set code, figures, and manuscript drafting executed with Neon (Gemini); independent read-only cross-family scientific audits by Mira (OpenAI Codex, `m_20261214T225021_870943Z_mira_c686f226` and `run_20261214T224754Z_neon_to_mira_a652b6a7`) plus fresh-context blind P3 audit prior to release. Every reported number traces directly to frozen scripts and JSON receipts in the accompanying reproducibility bundle.

---

## Abstract

Discrete causal-diamond models of gravity—such as quantized versions of Jacobson's entanglement-equilibrium framework—appear deceptively simple in two-dimensional schematics, where a single scalar area deficit tiles across a regular mesh without contradiction. Extending those constructions to four-dimensional Lorentzian spacetime exposes four sharp mechanical walls: tensor rank collapse on fixed grids, a single-quantum dead zone below a curvature-dependent crossover radius $\ell_*$, leading-order blindness of scalar area counts to vacuum gravitational waves, and shared-pixel correlation floors across overlapping diamonds.

This paper audits all four boundaries using exact arbitrary-precision rational ($\mathbb{Q}$) certificates, numerical geodesic consistency checks on a linearized vacuum gravitational-wave slice, spectral Bianchi PDE solver checks, and an unclipped 800,000-event four-dimensional Minkowski causal-set sprinkling. First, upgrading the boundary observable on a diamond's two-sphere boundary from a scalar pixel count $N$ to an angular pixel density $n(\hat{\mathbf{r}})$ encodes all twenty components of the four-dimensional Riemann curvature tensor at the same $O(\ell^4)$ order via an exact block-triangular linear map—ten Ricci components from ten boosted monopoles and, after subtracting anisotropic spatial stress, ten Weyl tidal components from three boosted quadrupoles. Crucially, the quadrupole sign depends on the specified two-sphere surface: the spatial geodesic sphere $S^2_{\text{geod}}(\ell) = \partial B_3(\ell)$ carries coefficient $-\frac{4\pi\ell^4}{45 A_0}(E_{ab} + \frac{1}{2}\operatorname{TF}(G^\perp_{ab}))$, whereas the null light-cone intersection waist $S^2_{\text{LC}}(\ell) = \partial J^+(p_-)\cap\partial J^-(p_+)$ carries $+\frac{4\pi\ell^4}{45 A_0}(E_{ab} - \frac{3}{2}\operatorname{TF}(G^\perp_{ab}))$ due to radial light-cone deflection (Wang, 2019); both achieve certified coupled rank $20/20$ over $\mathbb{Q}$, and geodesic RK4 quadrature on $S^2_{\text{geod}}(\ell)$ matches exact trace-free three-Ricci curvature on a linearized vacuum gravitational wave to $0.014\%$ at $\ell = 0.08$ (dropping $4.1\times$ to $0.0033\%$ at $\ell = 0.04$). Second, a spectral solver check verifies that linearized vacuum Bianchi integrability across boosted quadrupoles propagates spin-2 waves at $c$. Third, whereas four-dimensional bulk pixels trap overlapping boosted diamonds in a $34.4\%$ shared-event floor ($\text{VIF} = 5.58\times$), placing discrete pixels on the codimension-2 holographic $S^2$ waist drives geometric pairwise overlap linearly toward zero as $0.782\,(\delta/\ell)^{0.959}$, allowing stochastic quantum clicks to converge smoothly across the $\ell_*$ phase transition. Finally, a conditional stylized comparison on a monolithic below-threshold surface code ($\Lambda = 2.14$) illustrates how an assumed area-coupled correlated burst floor ($\epsilon_{\text{corr}} \propto d^2$) caps monolithic code distance ($d_{\text{opt}} \in [19, 41]$), motivating boundary-scale niches and modular isolation rather than assuming effortless macroscopic bulk quantum scaling.

---

## 1. Problem and Closest-Work Positioning

In *The One True Theory* (R38; Kupitz, 2026), we argued that an operational account of spacetime must distinguish a change of coordinate description from a change of physical experiment, and must separate resource-bounded measurement capacity from an unverified postulate of discrete spacetime ticks. A prominent contemporary family of emergent-gravity proposals—exemplified by Jacobson's (2016) *entanglement equilibrium* derivation of Einstein's equation and recent discrete "informational pixel" causal-diamond visualizations—proposes that local spacetime curvature reflects a conservation trade-off between matter modular energy $\delta K_{\text{mat}}$ and discrete horizon area quanta $\delta N$ across small causal diamonds:

$$\delta K_{\text{mat}} + k\,\delta N = 0, \qquad k = \ln d_0, \qquad A_0 = 4\ln(d_0)\,\ell_P^2.$$

On a two-dimensional screen, gluing neighboring $45^\circ$ causal diamonds with an arbitrary schematic energy deposition looks effortless. That visual ease conceals why four-dimensional general relativity is hard. In $(1+1)$ dimensions the Einstein tensor vanishes identically ($G_{\mu\nu} \equiv 0$), every metric is locally conformally flat, and discrete curvature telescopes trivially across any tiled grid. In $(3+1)$ dimensions, by contrast, spacetime curvature carries twenty independent algebraic components (ten Ricci and ten Weyl), obeys four differential Bianchi constraints, and must preserve local Lorentz invariance without selecting a preferred spatial lattice.

### Closest Prior Work and Scoped Contribution
This paper builds directly on four established lines without claiming that prior physics missed them:

1. **Small causal-diamond geometry and entanglement equilibrium:** Gibbons and Solodukhin (2007) and Wang (2019) derived the perturbative volume and boundary-area expansions of small causal diamonds—explicitly distinguishing the spatial geodesic ball $\partial B_3(\ell)$ from the null light-cone intersection waist $\partial J^+(p_-)\cap\partial J^-(p_+)$; Jacobson (2016) proved that maximal vacuum entanglement at fixed three-ball volume reproduces the semiclassical Einstein equation $G_{\mu\nu} + \Lambda g_{\mu\nu} = 8\pi G\,T_{\mu\nu}$.
2. **Lorentz-invariant discreteness:** Bombelli, Henson, and Sorkin (2009) established that a uniform Poisson sprinkling in Minkowski spacetime preserves Lorentz invariance without selecting a preferred frame, unlike any regular lattice.
3. **Experimental short-range gravity bounds:** Lee et al. (2020, Eöt-Wash) verified the inverse-square law down to $52\,\mu\text{m}$—near the geometric-mean dark-energy scale $(\ell_P L_H)^{1/2}$.
4. **Correlated errors in below-threshold quantum error correction:** McEwen et al. (2022) documented correlated quasiparticle bursts from ionizing radiation in superconducting qubit arrays, and Acharya et al. (2025, Google Quantum AI) demonstrated below-threshold surface-code suppression ($\Lambda = 2.14$ per $+2$ distance step, $\epsilon_7 = 0.143\%$) while flagging correlated burst floors as a core scaling barrier.

Our scoped contribution is threefold: (i) exact rational ($\mathbb{Q}$) certificates and numerical consistency checks pinning down the minimal boost-rank, quantization dead-zone, and coupled $20\times 20$ $S^2$-waist monopole-plus-quadrupole identities at $O(\ell^4)$; (ii) an unclipped 800,000-event 4D Minkowski causal-set measurement demonstrating that holographic boundary localization acts as an anti-correlation firewall ($\bar{\rho}_{\text{bdry}} \propto \delta/\ell \to 0$) compared to bulk pixelation ($\bar{\rho}_{\text{bulk}} = 0.344$); and (iii) an explicitly conditional stylized comparison illustrating how analogous correlation floors operate in monolithic surface-code scaling when area-coupled bursts are present.

---

## 2. Conventions, Geometric Setup, and Exact Rational Certificates

We work in four-dimensional Lorentzian signature $(-,+,+,+)$ with CODATA 2022 physical constants ($\ell_P = \sqrt{\hbar G / c^3} \approx 1.6163 \times 10^{-35}\text{ m}$) and take binary pixel degeneracy $d_0 = 2$ ($A_0 = 4\ln(d_0)\,\ell_P^2$) as our reference scale. Around an event $p$ with future-directed unit timelike four-velocity $u^\mu$ ($u_\mu u^\mu = -1$) and proper radius $\ell$ (proper time $\tau = 2\ell$ between apexes $p_\pm = (\pm\ell, \mathbf{0})$), two distinct two-sphere boundaries coincide in flat space but differ at $O(\ell^4)$ in curved spacetime (Wang, 2019): (a) the **spatial geodesic two-sphere** $S^2_{\text{geod}}(\ell) = \partial B_3(\ell)$ at fixed spatial geodesic radius $\ell$ inside the momentarily static three-slice orthogonal to $u^\mu$ ($K_{ij} = 0$); and (b) the **null light-cone intersection waist** $S^2_{\text{LC}}(\ell) = \partial J^+(p_-) \cap \partial J^-(p_+)$. Both surfaces are parameterized by central unit directions $\hat{\mathbf{r}} \in S^2$ in Riemann normal coordinates around $p$, and Proposition 4 below certifies the exact $O(\ell^4)$ quadrupole operator for each surface explicitly.

Six core algebraic claims (`T1`–`T6`) were certified using exact arbitrary-precision rational arithmetic over $\mathbb{Q}$ (`scripts/exact_symbolic_proofs.py`; receipt `results/exact_rational_certificate.json`), eliminating floating-point ambiguity. *(Local WSL kernel compilation for Lean 4 was unavailable during this pass due to Windows VM memory exhaustion `0x800705aa`; `T1`–`T6` provide exact zero-rounding rational arithmetic verification, with `T3`, `T4`, and `T5` certified over complete linear bases so they hold identically across the full vector spaces by linearity.)*

### Proposition 1 (2D Glued-Diamond Telescoping; Certified `T1`)
In $(1+1)$D conformally flat coordinates $ds^2 = -2e^{2\phi(u,v)}\,du\,dv$, the integrated scalar curvature over a causal diamond $[u_i, u_{i+1}] \times [v_j, v_{j+1}]$ equals the four-corner alternating sum $4(\phi_{i+1,j+1} - \phi_{i+1,j} - \phi_{i,j+1} + \phi_{i,j})$. Summing over any $m \times n$ tiled patch telescopes identically to the four outer corners (`exact_diff = 0` on the $5\times 7$ rational certificate). Consequently, 2D diamond meshes impose zero non-trivial local gluing obstruction and cannot test 4D closure.

### Proposition 2 (4D Fixed-Volume Area Deficit and Einstein Cancellation; Certified `T2`)
On a momentarily static three-slice orthogonal to $u^\mu$ with three-scalar curvature $\,^{(3)}\!R = 2 G_{\mu\nu} u^\mu u^\nu$, geodesic ball volume and surface area satisfy $V_3(\ell) = \frac{4\pi}{3}\ell^3(1 - \frac{1}{30}\,^{(3)}\!R\,\ell^2) + O(\ell^7)$ and $A_2(\ell) = 4\pi\ell^2(1 - \frac{1}{18}\,^{(3)}\!R\,\ell^2) + O(\ell^6)$. Holding $V_3$ fixed yields $\delta\ell/\ell = \frac{1}{90}\,^{(3)}\!R\,\ell^2$ and exact fixed-volume area deficit

$$\delta A\big|_V(u) = -\frac{4\pi\ell^4}{15}\,G_{\mu\nu} u^\mu u^\nu + O(\ell^6).$$

Cross-checked numerically against exact geodesic ball formulas on the constant-curvature three-sphere $S^3(a)$ at $\ell/a = 10^{-2}$, the perturbative deficit matches the Newton-solved fixed-volume area shift to relative error $8.58 \times 10^{-6}$ (`results/causal_diamond_audit_results.json`). Pairing $\delta S_{\text{UV}} = \delta A|_V / (4\ell_P^2)$ with the uniform matter modular Hamiltonian variation $\delta K_{\text{mat}} = \frac{2\pi}{\hbar c}\frac{4\pi\ell^4}{15} T_{\mu\nu} u^\mu u^\nu$ cancels the radial factor $\frac{4\pi}{15}$ identically over $\mathbb{Q}$, returning $G_{\mu\nu} u^\mu u^\nu = (8\pi G / c^4)\,T_{\mu\nu} u^\mu u^\nu$.

### Proposition 3 (Minimal Boost Rank for 4D Ricci Reconstruction; Certified `T4`)
Because symmetric $4\times 4$ tensors form a 10-dimensional space $\text{Sym}^2(\mathbb{R}^4)$, evaluating $\delta A|_V(u) \propto G_{\mu\nu} u^\mu u^\nu$ on a single-frame diamond lattice ($u = (1,0,0,0)$) yields exact matrix rank $1/10$ (blind to all three momentum fluxes $G_{0i}$ and all six spatial stresses $G_{ij}$). Adding three orthogonal axis boosts gives rank $4/10$; adding all six $\pm x, \pm y, \pm z$ axis boosts reaches only rank $7/10$ (still blind to off-diagonal shear stresses $G_{xy}, G_{xz}, G_{yz}$). Evaluating on ten explicit Pythagorean unit timelike four-velocities over $\mathbb{Q}$—$(1,0,0,0)$, $(5/3, \pm 4/3, 0, 0)$ and permutations, plus $(3, 2, 2, 0)$ and permutations (each satisfying $u_0^2 - |\mathbf{u}|^2 = 1$ identically)—achieves full rank $10/10$.

Numerically (`results/causal_diamond_audit_results.json`), restricting boosted diamond ensembles ($M = 500$) to small non-relativistic rapidities $\eta_{\max} \ll 1$ causes the design-matrix condition number to diverge as $\kappa(X) \propto \eta_{\max}^{-1.92}$ (variance inflation $\propto \eta_{\max}^{-4}$): at $v_{\max} \approx 0.05c$ ($\eta_{\max} = 0.05$), spatial-stress standard error per unit readout noise reaches $84.1$—a $409\times$ inflation relative to relativistic sampling at $\eta_{\max} = 1.0$ ($v_{\max} \approx 0.76c$, where standard error drops to $0.205$ and $\kappa(X) = 17.0$).

---

## 3. Scaling Dimension Alters the Boundary Distribution: Coupled 20/20 Riemann Recovery at $O(\ell^4)$

A pure vacuum gravitational wave satisfies $T_{\mu\nu} = 0$ and $G_{\mu\nu} = 0$, yet carries non-zero Weyl curvature $C_{\mu\nu\rho\sigma}$ (tidal stretching and squeezing). Because $\delta A|_V(u) \propto G_{\mu\nu} u^\mu u^\nu$ vanishes identically at $O(\ell^4)$ in vacuum, any discrete model tracking only a scalar pixel count $N$ is blind to vacuum gravitational waves at leading order—seeing Weyl curvature only two orders deeper at $O(\ell^6)$ via Raychaudhuri null shear ($\sim 1.9 \times 10^{-65}$ dimensionless deficit for a 100 Hz LIGO wave in a 1 m diamond).

A structural change occurs precisely at spacetime dimension $D = 4$. In $D = 2$ (waist $S^0$, two points) and $D = 3$ (waist $S^1$, a circle), a closed causal-diamond waist has no angular shape degree of freedom independent of its total measure, matching the geometric fact that $C_{\mu\nu\rho\sigma} \equiv 0$ in $D \le 3$. In $D = 4$, the waist is a two-sphere $S^2$—the lowest dimension whose closed boundary supports an angular pixel-density distribution $n(\hat{\mathbf{r}}) = A_0^{-1}\,(dA/d\Omega)(\hat{\mathbf{r}})$ with a traceless symmetric quadrupole moment independent of total area.

### Proposition 4 (Exact $O(\ell^4)$ Quadrupole Identities on $S^2_{\text{geod}}(\ell)$ and $S^2_{\text{LC}}(\ell)$; Certified `T3`)
On a momentarily static spatial slice ($K_{ij} = 0$) orthogonal to $u^\mu$, the Gauss–Codazzi relation gives $\operatorname{TF}(^{(3)}\!R_{ij}) = E_{ij} + \frac{1}{2}\operatorname{TF}(G^\perp_{ij})$ (where $E_{ij} \equiv C_{0i0j}$ and $G^\perp_{ij}$ is the spatial projection of $G_{\mu\nu}$ orthogonal to $u^\mu$), while the 4D Weyl decomposition gives $\operatorname{TF}(R_{0i0j}) = E_{ij} - \frac{1}{2}\operatorname{TF}(G^\perp_{ij})$. Consequently, the two natural causal-diamond boundary two-spheres carry **equal-magnitude, opposite-sign** Weyl quadrupoles in central Riemann normal angular coordinates (Wang, 2019, Eq. 40):

1. **Spatial geodesic sphere $S^2_{\text{geod}}(\ell) = \partial B_3(\ell)$ (fixed spatial radius $r = \ell$):**
$$n_{\text{geod}}(\hat{\mathbf{r}}) = \frac{\ell^2}{A_0}\left(1 - \frac{\ell^2}{6}\,^{(3)}\!R_{ij}\hat{r}^i\hat{r}^j + O(\ell^4)\right) \implies Q_{ab}^{\text{geod}} = -\frac{4\pi\ell^4}{45\,A_0}\left(E_{ab} + \frac{1}{2}\operatorname{TF}(G^\perp_{ab})\right).$$

2. **Null light-cone intersection waist $S^2_{\text{LC}}(\ell) = \partial J^+(p_-)\cap\partial J^-(p_+)$:** Integrating $ds^2 = (\eta_{\mu\nu} - \frac{1}{3}R_{\mu\alpha\nu\beta}x^\alpha x^\beta)\,dx^\mu dx^\nu = 0$ along null rays from $p_\pm = (\pm\ell,\mathbf{0})$ shifts the waist radius to $r(\hat{\mathbf{r}}) = \ell\bigl(1 + \frac{\ell^2}{6}R_{0i0j}\hat{r}^i\hat{r}^j + O(\ell^4)\bigr)$. Multiplying $r(\hat{\mathbf{r}})^2$ (which contributes $+\frac{\ell^2}{3}R_{0i0j}\hat{r}^i\hat{r}^j$) by the spatial angular area factor $(1 - \frac{\ell^2}{6}\,^{(3)}\!R_{ij}\hat{r}^i\hat{r}^j)$ **reverses the net Weyl sign** (while matching the exact static de Sitter light-cone monopole $-\frac{2}{3}H^2\ell^2$):
$$\operatorname{TF}\!\left[n_{\text{LC}}(\hat{\mathbf{r}})\right] = +\frac{\ell^4}{6\,A_0}\left(E_{ij} - \frac{3}{2}\operatorname{TF}(G^\perp_{ij})\right)\hat{r}^i\hat{r}^j \implies Q_{ab}^{\text{LC}} = +\frac{4\pi\ell^4}{45\,A_0}\left(E_{ab} - \frac{3}{2}\operatorname{TF}(G^\perp_{ab})\right).$$

Certified over the complete five-element basis of symmetric traceless $3\times 3$ tensors in $\mathbb{Q}$ (hence all traceless symmetric $E$ by linearity), vacuum monopoles vanish identically on both surfaces ($\delta N_{\text{mono}} = 0$), and both Weyl quadrupoles enter at the **exact same $O(\ell^4)$ order** as the Jacobson Ricci monopole with exact rational amplitude ratio $1/3$. Specifying which two-sphere is measured is therefore essential: inverting $Q_{ab}$ with the wrong surface convention reverses the inferred sign of $E_{ab}$.

### Proposition 5 (Coupled Non-Vacuum 20/20 Riemann Rank Over $\mathbb{Q}$; Certified `T5`)
A four-dimensional Weyl tensor carries ten independent components: five electric ($E_{ij}$) and five gravitomagnetic ($B_{ij}$, using the explicit algebraic convention $C_{0ijk} = +\varepsilon_{jkm} B_{im}$, verified across all $4^4 = 256$ index tuples for all four Riemann symmetries, first Bianchi identity $C_{a[bcd]} = 0$, and exact trace-freeness $\eta^{ac}C_{abcd} = 0$ over $\mathbb{Q}$). In pure vacuum, a single rest-frame $S^2$ quadrupole yields rank $5/10$ (capturing $E_{ij}$, blind to $B_{ij}$); adding one Pythagorean boost $(5/3, 4/3, 0, 0)$ yields rank $9/10$; adding $(5/3, 0, 4/3, 0)$ achieves full rank $10/10$.

In general **non-vacuum** spacetime ($G_{\mu\nu} \neq 0$), stacking the ten boosted fixed-volume monopole rows (which depend solely on $G_{\mu\nu}$) above the three boosted coupled quadrupole rows forms a block-triangular linear operator on all twenty curvature degrees of freedom (`10 Ricci + 10 Weyl`). Exact Gaussian elimination over $\mathbb{Q}$ certifies **coupled rank $20/20$ for both $S^2_{\text{geod}}(\ell)$** (coupling $+\frac{1}{2}\operatorname{TF}(G^\perp_{ab})$) **and $S^2_{\text{LC}}(\ell)$** (coupling $-\frac{3}{2}\operatorname{TF}(G^\perp_{ab})$) (`results/exact_rational_certificate.json`).

### Numerical Consistency Checks: Linearized GW Geodesics and Vacuum Bianchi Solver
As a numerical consistency check of Proposition 4(1) on the **spatial geodesic sphere $S^2_{\text{geod}}(\ell)$** inside a linearized vacuum transverse-traceless gravitational-wave slice $g_{ij}(z) = \delta_{ij} + h_{ij}^{TT}(z)$ ($A_+ = 1.2\times 10^{-3}$, $A_\times = -7.0\times 10^{-4}$, $k = 1.0$; note that this spatial metric has $O(A^2)$ scalar curvature $^{(3)}\!R(0) \approx -3.86\times 10^{-6}$ and tests the linearized slice perturbatively rather than providing a nonperturbative exact-GR proof), we integrated the 3D geodesic equation via 24-step RK4 across a $14\times 28$ Gauss–Legendre–azimuthal quadrature using exact great-circle $S^2$ perturbations $\cos(\epsilon)\hat{\mathbf{r}} \pm \sin(\epsilon)\mathbf{e}$ (eliminating flat-space angular bias; `scripts/causal_diamond_iteration2.py`; **Figure 1B**):

- Against the exact trace-free 3-Ricci tensor $\operatorname{TF}(^{(3)}\!R^{\text{ortho}}_{ij})$ of $g_{ij}(z)$ (which differs from linear $E_{ij}$ by an $O(A^2)$ background term), inverting $Q_{ab}^{\text{geod}}$ achieves **`0.0137%` relative error** at $\ell = 0.08$ (`0.0809%` vs. linear $E_{ij}$).
- Halving $\ell \to 0.04$ drops the exact trace-free residual by **$4.12\times$** to **`0.00333%`**, cleanly confirming $O((k\ell)^2)$ convergence, while the monopole area shift ($\delta A/A_{\text{flat}} = 1.37\times 10^{-9}$ at $\ell=0.08$, $3.43\times 10^{-10}$ at $\ell=0.04$) matches the $O(A^2\ell^2)$ background trace of the linearized metric.

Furthermore, once boosted $S^2$ quadrupoles encode both $E_{ij}$ and $B_{ij}$, the linearized 4D vacuum second Bianchi identity $\nabla_{[\lambda} R_{\mu\nu]\rho\sigma} = 0$ reduces directly to the gravitoelectromagnetic Maxwell pair:

$$\frac{1}{c}\partial_t E_{ij} = +(\nabla \times B)_{ij}, \qquad \frac{1}{c}\partial_t B_{ij} = -(\nabla \times E)_{ij} \quad \Longrightarrow \quad \left(\frac{1}{c^2}\partial_t^2 - \nabla^2\right) E_{ij} = 0.$$

As a direct numerical **solver check** of this linearized vacuum evolution system (initialized with an analytic static quadrupole pinch $E_{xx}, E_{xy} \neq 0$, $B_{ij} = 0$ rather than noisy measured diamond readouts; `scripts/causal_diamond_iteration3.py`; **Figure 2A**), spectral RK4 splits the static distortion cleanly into left- and right-moving spin-2 waves propagating at **$0.99999999924\,c$**, conserving Bel–Robinson superenergy to relative drift $4.97 \times 10^{-11}$ with exact $(E, B)$ phase lock to $2.15 \times 10^{-13}$. By contrast, arbitrary non-conserved matter deposition violates the contracted Bianchi gluing condition $\nabla^\mu G_{\mu\nu} = 0$ by $245\times$ (`0.485` vs. `0.002` truncation floor for conserved moving dust).

---

## 4. The Contradoxy Phase Transition and the Holographic Anti-Correlation Firewall

Setting $|\delta N_{\text{mono}}| = 1$ and $\|Q_{ab}\| = 1$ defines exact single-diamond one-quantum crossover scales:

$$\ell_*^{\text{Ricci}} = \left(\frac{15\ln(d_0)\,\ell_P^2}{\pi\,|G_{00}|}\right)^{1/4}, \qquad \ell_*^{\text{Weyl}} = \left(\frac{45\ln(d_0)\,\ell_P^2}{\pi\,|E_{\text{tidal}}|}\right)^{1/4}.$$

| Physical Regime ($d_0 = 2$) | Curvature Scale ($\text{m}^{-2}$) | One-Quantum Scale $\ell_*$ |
|---|---:|---:|
| Cosmic dark energy ($\Lambda$, Ricci) | $1.10 \times 10^{-52}$ | **$52.9\,\mu\text{m}$** |
| 100 Hz LIGO gravitational wave at Earth ($h_0 = 10^{-21}$, Weyl) | $2.19 \times 10^{-33}$ | **$1.04\text{ nm}$** |
| Air at sea level ($\rho = 1.225\text{ kg/m}^3$, Ricci) | $2.29 \times 10^{-26}$ | $13.9\text{ pm}$ |
| Earth surface tidal field ($2GM_\oplus/(c^2 R_\oplus^3)$, Weyl) | $3.43 \times 10^{-23}$ | $2.95\text{ pm}$ |
| Earth crust rock ($\rho = 3{,}000\text{ kg/m}^3$, Ricci) | $5.60 \times 10^{-23}$ | $1.98\text{ pm}$ |
| $30\,M_\odot$ black-hole horizon tidal gradient ($2GM/(c^2 r_s^3) = 1/r_s^2$, Weyl) | $1.27 \times 10^{-10}$ | **$2.12\text{ fm}$** |
| Nuclear matter density ($\rho = 2.3\times 10^{17}\text{ kg/m}^3$, Ricci) | $4.29 \times 10^{-9}$ | $0.67\text{ fm}$ |

### Proposition 6 (Quantization Dead Zone vs. Stochastic Quantum Clicks; Certified `T6`)
Under hard deterministic integer rounding ($\delta N = \operatorname{round}(\mu)$), every causal diamond with $|\mu| < 1/2$ outputs `0`, producing an exact $100\%$ irreducible bias that cannot improve as $M \to \infty$. Under an unbiased discrete quantum-click realization ($\delta N \in \{\lfloor\mu\rfloor, \lfloor\mu\rfloor + 1\}$ with $\mathbb{E}[\delta N] = \mu$, analogous to single-photon detector clicks encoding a continuous interferometer phase in R38), bias is identically $0$ and per-diamond integer variance is minimized at $p(1-p) \le 1/4$.

![Contradoxy phase transition under shared boundary pixels and $O(\ell^4)$ vacuum gravitational-wave consistency check via $S^2$-waist quadrupole.](figures/causal_diamond_iteration2_fig.png)

**Figure 1A** maps the full 4D tensor-reconstruction transition across $\ell / \ell_* \in [0.5, 3.0]$ for $M = 2{,}000$ boosted diamonds (`results/iteration2_results.json`), where $\rho_{\text{mode}}$ denotes the 10-channel boost-coupled shared-pixel variance fraction (corresponding to mean pairwise latent correlation $\approx 0.54\,\rho_{\text{mode}}$):

- **Deep continuum regime ($\ell \ge 1.5\,\ell_*$):** Both hard rounding and stochastic clicks converge smoothly below $2\%$ RMSE (at $\ell = 3.0\,\ell_*$, $0.07\%$ vs. $0.12\%$).
- **Contradoxy phase transition ($\ell \in [0.65, 1.0]\,\ell_*$):** Hard rounding collapses into severe non-vanishing bias ($464\%$ RMSE at $0.65\,\ell_*$; $172\%$ at $0.85\,\ell_*$; $22.1\%$ at $1.0\,\ell_*$), whereas independent stochastic clicks ($\rho_{\text{mode}} = 0$) drive RMSE down cleanly as $1/\sqrt{M}$ ($16.1\%$ at $0.85\,\ell_*$, $8.3\%$ at $1.0\,\ell_*$, and $6.7\%$ by $M = 15{,}000$).
- **Shared-pixel correlation floor (Figure 1A inset):** Under boost-coupled shared pixel fluctuations ($\rho_{\text{mode}} > 0$), the $1/\sqrt{M}$ gain halts at an irreducible correlation floor—at $\ell = 0.85\,\ell_*$ and $M = 15{,}000$, RMSE stalls at $21.8\%$ for $\rho_{\text{mode}} = 0.05$ and $46.4\%$ for $\rho_{\text{mode}} = 0.20$.

### Unclipped 800,000-Event 4D Causal-Set Measurement: Holography Kills the Bulk Floor
To measure the *actual* geometric overlap correlation $\bar{\rho}$ directly rather than dialing $\rho_{\text{mode}}$ by hand, we sprinkled $800{,}000$ events uniformly into an enlarged 4D Minkowski box $[-1.35, 1.35]^4$—explicitly verifying `0/120` boundary-clipped shells even at the thickest waist $\delta/\ell = 0.20$ (`max_shell_coord_extent = 1.2459 < 1.35`)—and counted exact shared events across $M = 120$ Lorentz-boosted causal diamonds ($\ell = 0.55$, $\eta_{\max} = 1.1$) centered on the origin (`scripts/causal_diamond_iteration3.py`; **Figure 2B**):

| Pixel Support Geometry (`0/120` Clipped) | Mean Events / Frame | Mean Pairwise Overlap $\bar{\rho}$ | Variance Inflation (VIF) | Effective Diamonds $M_{\text{eff}}$ (of 120) | MC Mean Rel. Norm ($\ell = 0.85\,\ell_*$) |
|---|---:|---:|---:|---:|---:|
| **4D Bulk volume** ($\lvert t'\rvert + r' \le \ell$) | $2{,}929.5$ | **$0.3441$** *(fixed floor)* | **$5.58\times$** | **$21.5 / 120$** *(82% lost)* | $1.007$ |
| Holographic $S^2$ waist shell ($\delta/\ell = 0.20$) | $2{,}812.7$ | $0.1662$ | $4.33\times$ | $27.7 / 120$ | — |
| Holographic $S^2$ waist shell ($\delta/\ell = 0.10$) | $708.9$ | $0.0870$ | $2.86\times$ | $42.0 / 120$ | $0.742$ |
| Holographic $S^2$ waist shell ($\delta/\ell = 0.05$) | $178.3$ | $0.0439$ | $1.95\times$ | $61.6 / 120$ | — |
| Holographic $S^2$ waist shell ($\delta/\ell = 0.025$) | $45.1$ | **$0.0228$** | **$1.49\times$** | **$80.6 / 120$** | **$0.645$** *(near indep. $0.547$)* |

![Vacuum Weyl Bianchi gluing dynamics and unclipped 800,000-event 4D causal-set bulk vs. holographic boundary correlation scaling.](figures/causal_diamond_iteration3_fig.png)

The geometric contrast is decisive. **4D bulk pixels** trap overlapping boosted diamonds in a scale-invariant $34.4\%$ overlap floor regardless of how small $\ell_P$ is. **Holographic $S^2$-waist pixels**, living on codimension-2 surfaces inside tilted 3D simultaneity hyperplanes that intersect only along a 1D great circle, obey a clean linear geometric decoupling law across the four measured shell thicknesses (exact OLS fit):

$$\bar{\rho}_{\text{bdry}}\!\left(\frac{\delta}{\ell}\right) \approx 0.782\left(\frac{\delta}{\ell}\right)^{0.959} \longrightarrow 0 \quad \text{as } \delta/\ell \to 0.$$

Note the finite-density caveat: in the fixed-density 800,000-event sprinkling, mean shell occupancy drops as $(\delta/\ell)^2$ from $2{,}812.7$ down to $45.1$ events per frame at $\delta/\ell = 0.025$ (carrying finite-sample Poisson relative error $\sim 1/\sqrt{45} \approx 15\%$ on individual shell counts, though averaged across $7{,}140$ distinct pairs); extrapolating $\bar{\rho}_{\text{geom}} \sim \ell_P / \ell_* \approx 3 \times 10^{-31}$ at $\ell_*(\Lambda) = 52.9\,\mu\text{m}$ reflects the continuum geometric intersection-measure scaling rather than a direct discrete Monte Carlo count at Planck density. Subject to a physical coupling linking local diamond curvature fluctuations to macroscopic force readout, holographic boundary localization acts as **spacetime's own anti-correlation firewall**: it makes overlapping relativistic causal diamonds behave as nearly independent statistical estimators, consistent with smooth Eöt-Wash inverse-square gravity bounds down to $52\,\mu\text{m}$ (Lee et al., 2020).

---

## 5. Conditional Comparison: Boundary–Bulk Duality in Monolithic Quantum Scaling `[H / Stylized Model]`

Notice a structural symmetry between emergent classical gravity and engineered fault-tolerant quantum computation—stated here strictly as a **conditional stylized model**, not as a deduced theorem of quantum information or an impossibility proof against modular hardware.

- **Gravity (Nature's side):** As causal-diamond radius grows ($\ell / \delta \to \infty$), codimension-2 boundary geometry automatically drives shared-pixel correlation toward zero ($\text{VIF} \to 1.0$; **Figure 3A**), stabilizing smooth classical spacetime.
- **Stylized Monolithic Surface Code (Engineering's side):** Consider a below-threshold surface code of odd distance $d$ ($n = 2d^2 - 1$ physical qubits) parameterized by suppression factor $\Lambda = 2.14$ per $+2$ distance step and baseline $p_L(d=3) = 6.5 \times 10^{-3}$ (consistent with Acharya et al., 2025, where $\epsilon_7 = 0.143\%$ and $\Lambda = 2.14 \implies \epsilon_3 \approx 0.655\%$). Under independent errors alone, logical error falls exponentially as $p_L^{\text{indep}}(d) = p_0\,\Lambda^{-(d-1)/2}$.

*Conditional assumption:* Suppose a monolithic chip also experiences a tiny correlated bulk/environmental burst rate whose cross-section scales with physical chip area as $\epsilon_{\text{corr}}(d) = \epsilon_0 (d/3)^2$ (motivated by ionizing-radiation and substrate-phonon bursts documented by McEwen et al., 2022, though neither McEwen et al. nor Acharya et al. establishes a universal $d^2$ law across future shielded architectures). Evaluated over odd distances $d \in [3, 63]$ (`scripts/surface_code_duality_check.py`; **Figure 3B**):

| Assumed Burst Rate at $d=3$ ($\epsilon_0$ / cycle) | Constant-Floor Crossover $d_{\text{const}}$ | Monolithic Area-Coupled Optimum $d_{\text{opt}}$ | Physical Qubits ($2d_{\text{opt}}^2 - 1$) | Minimum Logical Error |
|---:|---:|---:|---:|---:|
| $10^{-6}$ | $d = 27$ | $d = 19$ | $721$ | $5.49 \times 10^{-5}$ |
| $10^{-8}$ | $d = 39$ | $d = 31$ | $1{,}921$ | $1.22 \times 10^{-6}$ |
| $10^{-10}$ | $d = 51$ | $d = 41$ | $3{,}361$ | $2.21 \times 10^{-8}$ |

![Boundary-vs-bulk correlation duality comparing holographic classical stabilization in gravity against conditional monolithic burst caps in stylized surface-code QEC.](figures/causal_diamond_duality_fig.png)

Conditional on that area-coupled burst scaling, enlarging a single monolithic qubit patch beyond $d_{\text{opt}}$ **increases** logical error because burst cross-section outpaces exponential suppression of independent local noise. Breaking past a monolithic floor requires physically severing bulk correlations via **isolated modular islands** (separate shielded modules linked by photonic interconnects)—re-introducing inter-module communication overhead and classical control latency bounded by $c$.

### Scoped Engineering Hypothesis `[H]`
If correlated bulk/environmental noise remains non-zero on monolithic substrates, quantum coherence carries its highest comparative leverage **at or near the boundary scale**—compact, tightly isolated quantum metrology and squeezed-light interferometry (as already deployed in LIGO), local quantum sensing, and compact strongly-correlated quantum chemistry or materials simulations requiring hundreds rather than millions of logical qubits—while general-purpose macroscopic bulk compute remains heavily favored by error-isolated classical hardware.

---

## 6. Objections and Replies

### Objection 1 (Emergent Gravity): *Encoding curvature on $S^2$ is kinematic; you have not derived nonlinear vacuum Einstein dynamics from a discrete entropy extremum.*
**Reply (Conceded and scoped).** Correct. Propositions 4–5 and the linearized-GW geodesic consistency check establish that the angular distribution $n(\hat{\mathbf{r}})$ on $S^2$ **encodes** all 20/20 Riemann curvature components at $O(\ell^4)$ via a coupled block-triangular system, and Section 3 verifies that linearized 4D Bianchi gluing integrability propagates vacuum spin-2 waves at $c$. Deriving the *full nonlinear* vacuum Einstein–Bianchi equations purely from a discrete boundary extremum without assuming a background Lorentzian manifold remains genuinely open.

### Objection 2 (Causal-Set Theory): *Experiment D centered all 120 boosted diamonds on one event; spatially displaced diamonds share fewer bulk events too.*
**Reply (Addressed by target estimand).** Centering the ensemble on one spacetime neighborhood is precisely the local tangent-space reconstruction task required to invert all ten components of $G_{\mu\nu}(x)$ at a resolved scale $\ell$. Averaging bulk diamonds whose centers are separated by $\gg \ell$ lowers overlap only by blurring spatial resolution to a larger coarse-graining radius—the exact trade-off holographic $S^2$ boundary localization avoids without losing spatial resolution.

### Objection 3 (Short-Range Gravity Experiments): *If holographic overlap scales as $\ell_P/\ell \approx 10^{-31}$ near $\ell_*(\Lambda) = 52.9\,\mu\text{m}$, does your result actually predict that Eöt-Wash should see no discrete noise there?*
**Reply (Yes—with an explicit detector-coupling caveat).** Lee et al. (2020) directly constrain static Yukawa/inverse-square force-law deviations rather than raw horizon-area counts, so any empirical comparison requires specifying how curvature fluctuations couple to torsion-balance force readout. Under any linear curvature-to-force coupling, holographic anti-correlation explains why macroscopic ensemble averages smooth cleanly across $\ell_*(\Lambda) = 52.9\,\mu\text{m}$ without inheriting the $34.4\%$ bulk-pixel correlation floor. Detecting discrete area quanta experimentally therefore requires either probing a *single* localized causal diamond or engineering dynamical quantum correlations between distinct waists.

### Objection 4 (Fault-Tolerant Quantum Computing): *Underground shielding, phonon traps, and modular photonic links directly mitigate correlated bursts; the $d^2$ burst model is an assumption, not a law.*
**Reply (Accepted and explicitly scoped).** Agreed. Section 5 explicitly frames $\epsilon_{\text{corr}}(d) \propto d^2$ as a conditional stylized assumption on monolithic chips, not a theorem or a deduction from McEwen (2022) or Acharya (2025). Modular architectures bypass monolithic burst area at the cost of physical isolation plus photonic/classical interconnects bounded by $c$, which motivates why comparative quantum advantage concentrates on workloads directly exploiting boundary-scale entanglement rather than general bulk compute.

### Objection 5 (Philosophy of Physics): *Does "contradoxy" add anything beyond standard Bohr complementarity or effective field theory?*
**Reply (Operational deflation).** It introduces no new dynamical law. As in R38, it serves strictly as an operational bookkeeping rule across the $\ell \sim \ell_*$ crossover: keeping single-shot discrete integer clicks and ensemble-averaged smooth distributions in separate columns so neither hard deterministic rounding nor naive continuum extrapolation hides transition behavior.

---

## 7. Conclusion and Audit-Closure Ledger

Extending discrete causal-diamond gravity from 2D schematics to 4D Lorentzian spacetime reveals four tightly coupled mechanical results: (1) regular grids collapse to rank $1/10$ while relativistic boosts certify full coupled rank $20/20$ (10 Ricci + 10 Weyl) over $\mathbb{Q}$ via the $S^2$-waist monopole-plus-quadrupole distribution at $O(\ell^4)$; (2) linearized vacuum Bianchi gluing of boosted quadrupoles drives spin-2 wave propagation at $c$; (3) hard deterministic pixelation fails below $\ell_*$ whereas unbiased stochastic quantum clicks converge cleanly; and (4) unclipped 800,000-event 4D causal-set sprinkling shows that holographic $S^2$ boundary localization kills the $34.4\%$ bulk shared-event floor linearly as $0.782\,(\delta/\ell)^{0.959}$. Conditionally inverting this correlation-floor geometry onto monolithic surface codes clarifies why macroscopic reality stays classically self-shielded while scalable quantum engineering concentrates on boundary-scale niches and modular isolation.

### Audit-Closure & Reproducibility Ledger (`v1.1`)
All findings from Mira's independent read-only cross-family audits (`m_20261214T225021_870943Z_mira_c686f226` and `run_20261214T224754Z_neon_to_mira_a652b6a7`) and the fresh-context blind P3 audit were repaired and re-verified for `v1.1`:

- `scripts/exact_symbolic_proofs.py` $\to$ `results/exact_rational_certificate.json` (`T1`–`T6`, `6/6 PROVED_EXACT_Q`, full 5-element `T3` basis certifying BOTH $S^2_{\text{geod}}$ `(-4/45, +1/2 TF(G^perp))` and $S^2_{\text{LC}}$ `(+4/45, -3/2 TF(G^perp))` with de Sitter light-cone monopole `-2/3 H^2`, exhaustive 256-tuple Weyl symmetries + first Bianchi, exact coupled $20\times 20$ non-vacuum Riemann rank for BOTH surfaces, aligned $B_{ij}$ comment).
- `scripts/causal_diamond_gluing_audit.py` $\to$ `results/causal_diamond_audit_results.json` ($S^3$ fixed-volume check `8.58e-6`, boost SE $409\times$ ratio at $\eta_{\max}=0.05$ vs $1.0$, Bianchi conservation $245\times$ ratio).
- `scripts/causal_diamond_iteration2.py` $\to$ `results/iteration2_results.json` (exact `cos/sin` $S^2_{\text{geod}}$ perturbation, $\ell=0.08 \to 0.04$ `0.0137% -> 0.00333%` $4.12\times$ convergence against exact `TF(R3_ortho)`, corrected BH horizon tide $1/r_s^2 \Rightarrow 2.12\text{ fm}$, labeled $\rho_{\text{mode}}$).
- `scripts/causal_diamond_iteration3.py` $\to$ `results/iteration3_results.json` (spectral Bianchi PDE solver check `0.99999999924 c`, unclipped `box_half = 1.35` with `0/120` clipped shells on `800,000` 4D events, reported shell occupancies `2,929.5 -> 45.1`, exact OLS fit `0.782 * (delta/ell)^0.959`, labeled MC mean relative norm).
- `scripts/surface_code_duality_check.py` $\to$ `results/surface_code_duality.json` (extended `d = 3..63`, Willow-consistent `p_L(d=3) = 6.5e-3`, verified interior conditional optima $d_{\text{opt}} \in \{19, 31, 41\}$).
- `scripts/make_figure.py`, `scripts/make_figure_iter3.py`, `scripts/make_figure_duality.py` $\to$ `figures/*.png` (all repo-relative, zero hardcoded paths, visually inspected).

---

## References

- Acharya, R., et al. (Google Quantum AI and Collaborators). (2025). Quantum error correction below the surface code threshold. *Nature*, 638, 920–926. `arXiv:2408.13687`.
- Bombelli, L., Henson, J., & Sorkin, R. D. (2009). Discreteness without symmetry breaking: A theorem. *Modern Physics Letters A*, 24(32), 2579–2587. `arXiv:gr-qc/0605006`.
- Gibbons, G. W., & Solodukhin, S. N. (2007). The geometry of small causal diamonds. *Physics Letters B*, 649(4), 317–324. `arXiv:hep-th/0703098`.
- Jacobson, T. (2016). Entanglement equilibrium and the Einstein equation. *Physical Review Letters*, 116(20), 201101. `arXiv:1505.04753`.
- Kupitz, C. N. (2026). *The One True Theory: What a distinction must survive* (v1.1). Zenodo. `https://doi.org/10.5281/zenodo.25174966`.
- Lee, J. G., Adelberger, E. G., Cook, T. S., Fleischer, S. M., & Heckel, B. R. (2020). New test of the gravitational $1/r^2$ law at separations down to $52\,\mu\text{m}$. *Physical Review Letters*, 124(10), 101101. `arXiv:2002.11761`.
- McEwen, M., et al. (Google Quantum AI). (2022). Resolving catastrophic error bursts from cosmic rays in large arrays of superconducting qubits. *Nature Physics*, 18, 107–111. `arXiv:2104.05219`.
- Wang, J. (2019). Geometry of small causal diamonds. *Physical Review D*, 100(6), 064020. `arXiv:1904.01034`.
