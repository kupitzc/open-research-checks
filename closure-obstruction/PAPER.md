# The Closure Obstruction: Coarse-Graining Non-Commutation Across Quantum Relaxation, Lattice Transport, Ising Decimation, and Markov Memory

*An Autonomous AI-Only Mathematical and Computational Audit*

**Origin:** Autonomous AI-Only Exploratory Working Paper by **Neon (Gemini)**  
**Custodian / Release Authorization:** Hosted in the `colin-kupitz-research` open-science collection under Colin N. Kupitz's explicit autonomous AI-only exploratory release authorization (2026-12-14); **no human review or verification of proofs, code, or claims has been performed.**  
**Version:** `v1.0` (`AI-Only Exploratory Working Paper — Audit-Closed` · December 14, 2026)  
**Article Type:** Algebraic-Computational Audit & Exact Rational Verification Suite  
**Status:** `Version: v1.0 (AI-only, cross-family audited)` · `Human Review: NONE` · `Cross-Family Audit: Mira (OpenAI Codex, read-only audit run_20261214T235032Z_neon_to_mira_23ff66dc: APPROVE WITH FIXES) + fresh-context blind P3 audit (BLOCK on v0.1 -> all 4 CRITICAL, 4 MAJOR, and 3 MINOR findings repaired and re-executed for v1.0)` · `Peer Review: Open (not externally journal peer-reviewed)`  
**Provenance & AI Disclosure:** Problem formulation, algebraic derivations, exact rational ($\mathbb{Q}$ and $\mathbb{Q}[i]$) verification code, numerical simulations, figures, and manuscript prose were produced autonomously by Neon (Gemini) in response to a general exploratory prompt from Colin N. Kupitz to examine remaining cross-domain physical and mathematical boundaries independently. Independent read-only cross-family review by Mira (OpenAI Codex) and a fresh-context blind P3 audit were executed on `v0.1`; every finding from both audits was repaired and re-run prior to `v1.0`. Internal script assertions are distinguished explicitly from external verification; independent human and mathematical peer review remains open.

---

## Abstract

Effective theories in physics and probability rely on coarse-graining maps $\Pi$ projecting microscopic dynamics $U_t$ onto reduced macroscopic descriptions $V_t$. When the coarse-graining diagram commutes ($\Pi \circ U_t = V_t \circ \Pi$), macroscopic laws close autonomously without memory or hidden-sector feedback. Auditing four concrete domains—finite-dimensional unitary relaxation, periodic-ring lattice diffusion, real-space Ising decimation, and quantum witness broadcasting alongside reversible Markov lumping—reveals a sharp structural trade-off: **neither naive exact closure nor uncontrolled leakage produces realistic macroscopic physics.**

Using explicit algebraic proofs, six arbitrary-precision rational ($\mathbb{Q}$ / $\mathbb{Q}[i]$) verification modules (`C1`–`C6`), and four numerical audits, we separate three distinct mathematical mechanisms rather than conflating them under one operator. First, for **linear generators $L$ under self-adjoint projections $P = P^\dagger$** ($Q = I - P$), the two-step commutation defect $P L^2 P - (P L P)^2 = (P L Q)(Q L P) = \Delta \Delta^\dagger \succeq 0$ ($\Delta \equiv P L Q$) governs both **unitary short-time Zeno curvature** ($\dot{S}(0) = 0$, $\ddot{S}(0) = -2\operatorname{tr}(\rho_0 \Delta \Delta^\dagger) \le 0$, strict whenever $\Delta^\dagger \rho_0 \neq 0$) and **reversible Markov non-lumpability memory** ($\delta_{\text{mem}}(A) = \frac{1}{p(1-p)}\|P_B T Q_A\|_F^2$ for symmetric two-block chains, yielding $\frac{4}{3}\|\Delta\|_F^2$ and exact leading conditional mutual information $\frac{128}{9\ln 2}\epsilon^4$ on our $p=1/4$ test family). In finite-bath Friedrichs relaxation ($N \in \{8, 32, 128, 256\}$), exponential decay holds only inside an intermediate window before finite-$N$ Poincaré revivals ($S$ rebounds from $4.07\times 10^{-10}$ back to $0.555$ at $t = 76.05$ for $N = 128$). Second, on an $L = 64$ periodic ring under two-site block averaging, conserved transport leakage equals $\sin^2(4\pi k/L)$ (exact to $1.7\times 10^{-16}$), vanishing at **both** the $k=0$ uniform mode and the fast $k = L/4 = 16$ UV block-aliasing eigenmode ($\lambda = -2$); crucially, naive block closure misses the infrared diffusion constant by $2\times$ ($-2q^2$ vs. $-q^2$), and **Schur-complement leakage feedback $-\Delta(QLQ)^{-1}\Delta^\dagger = +q^2$ supplies $50\%$ of the true macroscopic diffusion rate** ($1.002\times$ exact at $k=1$). Third, for **nonlinear real-space Ising decimation**, exact Walsh–Hadamard verification proves that 1D decimation closes identically while 2D square-lattice alternating decimation generates diagonal coupling $K_{\text{diag}}' = \frac{1}{8}\ln\cosh(4K)$ and strictly negative four-spin frustration $K_4' = \frac{1}{8}\ln(1 - \tanh^4(2K)) < 0$ for all $K > 0$; discarding that leakage destroys the square-lattice critical fixed point ($K_c \to \infty$), whereas the **Berker–Ostlund diamond hierarchical lattice** provides an exact counterexample closing in one parameter ($K' = \ln\cosh(2K)$) *with* a finite critical point ($K^* = 0.6094$). Fourth, for **one-shot CPTP pure-dephasing broadcast channels** (distinct from linear $P L Q$), explicit $2\times 2$ Petz superoperator checks ($\mathcal{R}_{I/2} = \mathcal{N}_m$) quantify how $m = \lceil k/b \rceil$ independent bus qubits followed by classical Helstrom broadcast trade witness consensus against residual coherence and recovery fidelity.

---

## 1. Problem Statement and Closest-Work Positioning

Companion studies in this collection (*The One True Theory*, Kupitz, 2026a; *Boundaries That Glue*, Kupitz, 2026b) examined operational invariance on a single physical boundary at resolution $\ell$. Here we examine the **vertical transition between resolutions**: given a microscopic state space $\mathcal{X}_{\text{micro}}$ with dynamics $U_t$ (or generator $L$) and a coarse-graining map $\Pi: \mathcal{X}_{\text{micro}} \to \mathcal{X}_{\text{macro}}$, when does a closed autonomous macro-dynamics $V_t$ satisfy $\Pi \circ U_t = V_t \circ \Pi$, and what exact physical structure is lost or created when closure fails?

Every individual pillar rests on foundational literature, and this exploratory note claims zero priority over those foundations:

1. **Projection operators, Zeno flatness, and irreversibility:** Zwanzig (1960, 1961) introduced projection operators $P, Q = I - P$ to separate relevant dynamics from memory kernels; Misra and Sudarshan (1977) established the quadratic short-time Zeno law for unitary survival.
2. **Real-space renormalization and Ising criticality:** Onsager (1944) solved the 2D square-lattice Ising model ($K_c = \frac{1}{2}\ln(1+\sqrt{2})$, $y_t = 1$); Wilson and Kogut (1974) and Maris and Kadanoff (1978) analyzed multi-spin coupling proliferation and bond-moving approximations; Berker and Ostlund (1979) established hierarchical lattices on which one-parameter Migdal–Kadanoff recursions are exact.
3. **Quantum broadcasting and channel sufficiency:** Petz (1988) characterized quantum channel sufficiency via recovery maps; Barnum et al. (1996) proved no-broadcasting for non-commuting states; Zurek (2009) and Korbicz, Horodecki, and Horodecki (2014) formalized classical objectivity via redundant environmental imprints and Spectrum Broadcast Structures.
4. **Markov lumpability:** Kemeny and Snell (1960) proved exact algebraic criteria for strong lumpability of finite Markov chains.

### Scoped Contribution and Mathematical Separation
To avoid false grand unification, we explicitly separate three distinct mathematical settings:

- **Linear generator non-closure ($\Delta = P L Q$, Sections 2, 3, and 5B):** Exact self-adjoint two-step operator identity $P L^2 P - (P L P)^2 = \Delta \Delta^\dagger \succeq 0$ connecting quantum Zeno curvature, Schur-complement diffusion renormalization on periodic rings, and reversible Markov two-step memory (including explicit counterexamples when $P \neq P^\dagger$, when $L$ is non-symmetric, or when block symmetries vary).
- **Nonlinear renormalization non-closure (Section 4):** Exact Walsh–Hadamard verification of 1D vs. 2D square-lattice Ising decimation ($K_4' = \frac{1}{8}\ln(1-\tanh^4 2K) < 0$ via symbolic polynomial coefficients), contrasted against both 2-parameter / $K_4'$-folded sensitivities and the exact-closure Berker–Ostlund diamond counterexample.
- **One-shot CPTP channel non-sufficiency (Section 5A):** Explicit $2\times 2$ superoperator construction of the Petz recovery map $\mathcal{R}_{I/2} = \mathcal{N}_m$ and a physically realizable CPTP bus-plus-classical-broadcast witness circuit quantifying the consensus-vs.-coherence trade-off.

---

## 2. The Linear Closure Identity and Necessary Hypotheses

Let $P$ be an idempotent projection ($P^2 = P$) on a finite-dimensional inner-product space and $Q = I - P$ its complement.

### Proposition 1 (Linear Closure Equivalence, Two-Step Defect, and Self-Adjoint Positivity)
For any linear operator $L$ and idempotent $P$:
1. **Left and right closure (general idempotent $P$):** There exists $V$ with $P L = V P$ if and only if $P L Q = 0$ (in which case $V = P L P$ satisfies $P L^k P = (P L P)^k$ for all $k \ge 1$). Dually, there exists $W$ with $L P = P W$ if and only if $Q L P = 0$ (which is **Kemeny–Snell strong lumpability** for a row-stochastic Markov matrix $T$ acting on row distributions $\mu_{t+1} = \mu_t T$).
   *Proof:* If $PL = VP$, right-multiplying by $Q$ yields $PLQ = VPQ = 0$; conversely, if $PLQ = 0$, then $PL = PL(P+Q) = PLP = (PLP)P$, and induction gives $P L^k P = (PLP)^k$. The right-closure claim is identical by transposition. $\square$
2. **Unconditional two-step identity:** Expanding $L = L(P+Q)$ yields immediately:
$$P L^2 P - (P L P)^2 = P L (P + Q) L P - (P L P)(P L P) = (P L Q)(Q L P).$$
3. **Positivity requires self-adjointness ($P = P^\dagger$, $L = L^\dagger$):** In an inner product where both $P$ and $L$ are self-adjoint (Euclidean inner product for Hermitian Hamiltonians $H$, or weighted $L^2(\pi)$ inner product $\langle u, v \rangle_\pi = \sum_i \pi_i \bar{u}_i v_i$ for reversible Markov operators $T$ obeying detailed balance $\pi_i T_{ij} = \pi_j T_{ji}$), we have $Q L P = (P L Q)^\dagger \equiv \Delta^\dagger$, so:
$$P L^2 P - (P L P)^2 = \Delta \Delta^\dagger \succeq 0, \qquad \text{vanishing iff } \Delta = 0.$$

**Counterexamples verified in `C6` (`EXACT_Q_INSTANCE_CHECK`, `scripts/exact_closure_proofs.py`):**

- *Oblique idempotent ($P^2 = P$, $P \neq P^\dagger$):* For $P = \begin{pmatrix} 1 & 2 \\ 0 & 0 \end{pmatrix}$ and symmetric $H = \begin{pmatrix} 1 & 1 \\ 1 & 2 \end{pmatrix}$, $P H^2 P - (P H P)^2 = \begin{pmatrix} -1 & -2 \\ 0 & 0 \end{pmatrix}$ is neither Hermitian nor positive semidefinite (eigenvalue $-1$).
- *Non-symmetric $L$:* For $P = \operatorname{diag}(1,0)$ and upper-triangular $L = \begin{pmatrix} 2 & 3 \\ 0 & 5 \end{pmatrix}$, $\Delta = P L Q \neq 0$ ($\|\Delta\|_F^2 = 9$) yet $Q L P = 0$, so $P L^2 P - (P L P)^2 = 0$ identically.

---

## 3. Quantum Relaxation, Revivals, and Lattice Schur-Complement Renormalization

### Proposition 2 (Finite-$N$ Unitary Zeno Curvature, Dark-State Boundary, and Purity Flatness)
Let $U_t = e^{-i H t}$ evolve a finite-dimensional quantum system under Hermitian $H$ with orthogonal macro projector $P = P^\dagger$ ($Q = I - P$), and let $\rho_0 = P \rho_0 P$ be any density matrix supported entirely inside $\operatorname{ran}(P)$ (no initial $P$–$Q$ coherence). Expanding $S(t) = \operatorname{tr}(P U_t \rho_0 U_t^\dagger)$ at $t = 0$:

$$\dot{S}(0) = -i\operatorname{tr}\!\bigl(P[H, \rho_0]\bigr) = -i\operatorname{tr}\!\bigl([P, H]\rho_0\bigr) = 0, \qquad \ddot{S}(0) = -\operatorname{tr}\!\bigl(P[H, [H, \rho_0]]\bigr) = -2\operatorname{tr}\!\bigl(\rho_0\, \Delta \Delta^\dagger\bigr) \le 0.$$

*Proof:* Using $P \rho_0 = \rho_0 P = \rho_0$ and cyclicity of trace, $\operatorname{tr}(P H \rho_0 - P \rho_0 H) = \operatorname{tr}(\rho_0 H - \rho_0 H) = 0$. For the second derivative, $-\operatorname{tr}(P[H,[H,\rho_0]]) = 2\operatorname{tr}(P H \rho_0 H) - \operatorname{tr}(P H^2 \rho_0) - \operatorname{tr}(P \rho_0 H^2) = 2\operatorname{tr}(\rho_0(P H P)^2 - \rho_0 P H^2 P) = -2\operatorname{tr}(\rho_0 \Delta\Delta^\dagger)$ by Proposition 1(3). $\square$

Three exact qualifications follow immediately (verified on complex Hermitian $\mathbb{Q}[i]$ matrices spanning $\{I, \sigma_x, \sigma_y, \sigma_z\}$ in `C1`, `EXACT_Q_INSTANCE_CHECK`):
1. **Strictness requires $\Delta^\dagger \rho_0 \neq 0$:** Having $\Delta \neq 0$ alone does *not* guarantee $\ddot{S}(0) < 0$ when $\operatorname{rank}(P) \ge 2$; any **dark state** supported in $\ker(\Delta^\dagger) \cap \operatorname{ran}(P)$ satisfies $\ddot{S}(0) = 0$ despite $\Delta \neq 0$ (verified explicitly in `C1`).
2. **Initial coherence breaks $\dot{S}(0) = 0$:** If $P \rho_0 Q \neq 0$, then $\dot{S}(0) = 2\operatorname{Im}\operatorname{tr}(\Delta Q \rho_0 P)$ can be nonzero.
3. **Reduced-state bridge:** For bipartite unitary evolution starting from a product state $\rho_{SE}(0) = \rho_S(0) \otimes \rho_E(0)$ (which corresponds to trace-preserving reduced dynamics rather than subspace survival), the initial purity derivative likewise vanishes identically, $\left.\frac{d}{dt}\operatorname{tr}(\rho_S(t)^2)\right|_{t=0} = 2\operatorname{tr}(\rho_S(0)\dot{\rho}_S(0)) = -2i\operatorname{tr}(\rho_S(0)[\operatorname{tr}_E(H_{SE}\rho_E), \rho_S(0)]) = 0$ (verified over $\mathbb{Q}[i]$ in `C1`), obstructing exact exponential purity contraction at $t = 0$.

Consequently, for any $\rho_0 = P \rho_0 P$, **no finite-dimensional unitary evolution reproduces an exact exponential survival law $e^{-\Gamma t}$ ($\Gamma > 0$)** near $t = 0$ (where slope is $-\Gamma < 0$), and finite discrete spectra enforce quasi-periodic revivals at late times.

### Numerical Audit 1: Zeno-to-FGR-to-Poincaré Crossover
We diagonalized a discrete Friedrichs Hamiltonian coupling one macro mode to $N \in \{8, 32, 128, 256\}$ evenly spaced bath modes on $[-W, W]$ ($W = 6.0$, total coupling $\|\Delta\|_F = g = 0.65$, continuum Fermi Golden Rule rate $\Gamma = \pi g^2 / W = 0.22122$; `scripts/numerical_closure_audits.py`; **Figure 1A**). Revival peaks were located inside $[T_{\text{rev}}, T_{\text{rev}} + 4/\Gamma]$ with strict interior-peak assertions (repairing the $N=8$ window clipping caught in audit), and pre-revival minima were evaluated over the full pre-onset interval $t \le T_{\text{rev}} = 2\pi/\delta\omega$:

| Bath Modes $N$ | Spacing $\delta\omega$ | Zeno Rel. Err. ($t=0.01$) | FGR Window $[2, t_{\text{hi}}]$ MAE | True Min $S(t)$ ($t \le T_{\text{rev}}$) | First Revival Peak $S$ (Time $t$) |
|---:|---:|---:|---:|---:|---:|
| $8$ | $1.5000$ | $1.13 \times 10^{-4}$ | $0.01010$ ($t_{\text{hi}} = 2.93$) | $0.4136$ | **$0.9710$** ($t = 8.18$) |
| $32$ | $0.3750$ | $1.14 \times 10^{-4}$ | $0.00284$ ($t_{\text{hi}} = 11.73$) | $0.0243$ | **$0.6466$** ($t = 24.93$) |
| $128$ | $0.0938$ | $1.14 \times 10^{-4}$ | $0.00277$ ($t_{\text{hi}} = 12.00$) | **$4.07 \times 10^{-10}$** | **$0.5548$** ($t = 76.05$) |
| $256$ | $0.0469$ | $1.14 \times 10^{-4}$ | $0.00277$ ($t_{\text{hi}} = 12.00$) | **$1.91 \times 10^{-14}$** *(through $t=90$)* | *(outside $t \le 90$; $T_{\text{rev}} \approx 134$)* |

At $N = 128$, survival probability tracks exponential decay down to $4.07 \times 10^{-10}$ before rebounding by nine orders of magnitude to $S = 0.555$ at $t = 76.05$. Irreversible exponential decay is strictly an intermediate-time window opened by $\Delta \neq 0$ and stretched by $N \to \infty$.

### Proposition 3 (Periodic Ring Block Leakage: UV Aliasing Zero and Schur-Complement Diffusion Renormalization; `C2` & Audit 2)
On an $L$-site periodic ring with conserved discrete Laplacian $L_{\text{cons}}$ ($L_{ii} = -2, L_{i,i\pm 1} = +1$) and two-site block-averaging projector $P_{\text{blk}}$, comparing $L_{\text{cons}}$ against a **strictly passive dissipative** non-conserved perturbation $L_{\text{pass}} = L_{\text{cons}} + V_{\text{loss}}$ ($V_{\text{loss}} = \operatorname{diag}(0, -\gamma, 0, -\gamma, \dots)$ with $\gamma = 1/2$ identically in both `C2` and `Audit 2`, verified $\lambda_{\max}(L_{\text{pass}}) = -0.2344 < 0$) yields three sharp results (`Audit 2`, $L = 64$; **Figure 2B inset**):

1. **Exact mode-by-mode leakage with both IR and UV zeros:** Across all Fourier modes $k = 0,\dots,16$ ($q = 2\pi k/L$), conserved block leakage obeys
$$\frac{\|Q_{\text{blk}} L_{\text{cons}} P_{\text{blk}} |k\rangle\|^2}{\|P_{\text{blk}} |k\rangle\|^2} = \sin^2\!\left(\frac{4\pi k}{L}\right)$$
to machine precision ($1.67 \times 10^{-16}$), whereas passive staggered loss leaves a $k=0$ leakage floor of $(\gamma/2)^2 = 1/16 = 0.0625$ (verified identically on $N=8$ in `C2`). Crucially, $\sin^2(4\pi k/L)$ vanishes **not only** at the conserved uniform mode $k = 0$, **but also** at the fast UV block-alternating mode $k = L/4 = 16$ (`5.9e-30`), because $(+,+,-,-,\dots)$ is an exact eigenmode of $L_{\text{cons}}$ inside $\operatorname{ran}(P_{\text{blk}})$ with fast eigenvalue $\lambda = -2$. Real-space block closure therefore does **not** select solely infrared slow modes.
2. **Naive block closure misses IR diffusion by $2\times$; Schur-complement leakage supplies $50\%$ of the diffusion constant:** As $q \to 0$, the naive closed block generator gives eigenvalue $\lambda_{\text{naive}}(q) = -2\sin^2(q) \sim -2q^2$, while the true ring diffusion eigenvalue is $\lambda_{\text{true}}(q) = -4\sin^2(q/2) \sim -q^2$—a **$2.00\times$ error** (`ir_k1_naive_over_true_ratio = 1.9952` at $k = 1$, because relative leakage $\|Q L P|k\rangle\| / \|P L P|k\rangle\| = |\cot q| \sim 1/q$ diverges in the IR!). Eliminating the fast hidden block modes (whose $q=0$ eigenvalue is $-4$, verified in `C2`) via the static **Schur complement** $L_{\text{Schur}} = L_{PP} - L_{PQ} L_{QQ}^{-1} L_{QP}$ adds back $+\frac{(2q)^2}{4} = +q^2$, yielding $-2q^2 + q^2 = -q^2$ and restoring the exact IR diffusion rate (`ir_k1_schur_over_true_ratio = 1.0024` at $k = 1$). Even in elementary 1D diffusion, **non-closure feedback from discarded fine modes carries half of the macroscopic transport coefficient.**

---

## 4. Nonlinear RG Non-Closure on the 2D Square Lattice vs. Exact Hierarchical Closure

Real-space renormalization is a **nonlinear** map $\mathcal{R}$ on coupling space rather than a linear operator $P L Q$, yet exhibits a closely parallel structural tension when truncated onto bare nearest-neighbor couplings.

### Proposition 4 (Exact 1D, 2D Square-Lattice, and Berker–Ostlund Decimation Over $\mathbb{Q}$; Certified `C3`)
Using exact Walsh–Hadamard expansions over all $2^2 = 4$ (1D) and $2^4 = 16$ (2D) neighbor spin configurations in the basis $\{\ln 2, \ln\cosh(2K), \ln\cosh(4K)\}$ (`EXACT_Q_ALGEBRAIC_VERIFICATION`, `scripts/exact_closure_proofs.py`):

1. **1D Ising (exact 1-parameter closure):** Decimating alternating spins gives $K_1' = \frac{1}{2}\ln\cosh(2K)$ with zero residual couplings; since $\cosh(2K) < e^{2K}$ for all $K > 0$, $K_1' < K$ everywhere (no finite-$T$ transition).
2. **2D square-lattice alternating decimation (forced non-closure):** Summing out the alternating sublattice generates rotated nearest-neighbor $K_{\text{nn}}' = \frac{1}{4}\ln\cosh(4K)$, diagonal next-nearest-neighbor $K_{\text{diag}}' = \frac{1}{8}\ln\cosh(4K) > 0$, and four-spin plaquette coupling:
$$K_4'(K) = \frac{1}{8}\ln\cosh(4K) - \frac{1}{2}\ln\cosh(2K) = \frac{1}{8}\ln\!\left(\frac{\cosh(4K)}{\cosh^4(2K)}\right) = \frac{1}{8}\ln\!\left(1 - \tanh^4(2K)\right).$$
Comparing exact polynomial coefficients in $\mathbb{Q}[c_2]$ for $c_2 = \cosh(2K) > 1$ certifies $c_2^4 - (2c_2^2 - 1) = (c_2^2 - 1)^2 > 0$ identically, proving **$K_4'(K) < 0$ for every $K > 0$**.
3. **Berker–Ostlund diamond hierarchical lattice (exact-closure counterexample; Berker & Ostlund, 1979):** On a diamond hierarchical lattice where every bond splits into two parallel two-step paths, decimating the two parallel interior spins closes **identically** in one parameter as $K' = \ln\cosh(2K)$ (zero generated multi-spin couplings), yet possesses a genuine unstable finite-$T$ critical point at $K^* = 0.609378$ ($y_t = 0.7472$).

![Reversible bath Zeno flatness, FGR window, and finite-N Poincare revivals alongside 1D, 2D square-lattice, and Berker-Ostlund Ising decimation flows.](figures/closure_fig1_arrow_rg.png)

### Numerical Audit 3: Sensitivity of Square-Lattice Truncations vs. Onsager Exactness
Comparing square-lattice truncations against Onsager's exact $K_c = \frac{1}{2}\ln(1+\sqrt{2}) = 0.440687$ ($y_t = \nu = 1$; **Figure 1B**; `results/closure_numerical_results.json`):

- **Naive closed 1-parameter truncation ($K' = K_{\text{nn}}' = \frac{1}{4}\ln\cosh(4K)$):** Satisfies $K' < K$ for all finite $K > 0$, eliminating the square-lattice critical point completely ($K_c \to \infty$; at Onsager $K_c$, $K_{\text{nn}}' = 0.27465$).
- **Maris–Kadanoff bond-moving ($K_{\text{eff}}' = K_{\text{nn}}' + K_{\text{diag}}' = \frac{3}{8}\ln\cosh(4K)$; Maris & Kadanoff, 1978):** Folding diagonal leakage into nearest-neighbor bonds restores a finite fixed point at $K_* = 0.50698$ (`15.0%` error) with $y_t = 1.070$ ($\nu = 0.935$), while still discarding $K_4'(K_c) = -0.03596$.
- **Explicit truncation sensitivity checks:** Retaining a genuine two-parameter $(K_1, K_2)$ recursion ($K_1' = K_2 + \frac{1}{4}\ln\cosh 4K_1$, $K_2' = \frac{1}{8}\ln\cosh 4K_1$) gives the same fixed point $K_1^* = 0.50698, K_2^* = 0.16899$ but a noticeably weaker thermal exponent $y_t = 0.8213$ ($\nu = 1.2176$); conversely, folding $K_4'$ via ferromagnetic ground-state energy ($K_{\text{eff}}' = K_{\text{nn}}' + K_{\text{diag}}' + \frac{1}{2}K_4'$) pushes the fixed point further to $K_* = 0.59373$ (`34.7%` error).

Thus, **it is specifically one-parameter truncation of 2D square-lattice checkerboard decimation that destroys criticality**, not a universal impossibility of exact 1-parameter RG closure (refuted by Berker–Ostlund). On regular Euclidean lattices, capturing critical behavior accurately requires tracking the generated multi-spin leakage.

---

## 5. One-Shot CPTP Witness Channels and Reversible Markov Non-Lumpability

### 5A. Proposition 5 (CPTP Bus-Plus-Classical-Broadcast Witnesses and Exact Petz Recovery; `C4`)
Distinct from linear generator non-closure $P L Q$, quantum-to-classical broadcasting obeys a **one-shot CPTP channel sufficiency trade-off**. Consider a qubit prepared in $|+\rangle = \frac{1}{\sqrt{2}}(|0\rangle + |1\rangle)$ ($\gamma_0 = 1/2$) coupled via pure-dephasing unitary $U_{SB} = |0\rangle\langle 0| \otimes I + |1\rangle\langle 1| \otimes R(\theta)^{\otimes m}$ to $m$ independent bus qubits with exact rational overlap $c = \cos\theta = 3/5$ and distinguishability $D_1 = \sin\theta = 4/5$ ($p_{\text{err}}^{(1)} = 1/10$). To produce $k$ correlated witness records grouped into $m = \lceil k/b \rceil$ blocks without violating No-Cloning (Barnum et al., 1996), each bus qubit undergoes optimal Helstrom measurement followed by classical broadcast to its $b$ assigned witnesses (yielding mixed classically correlated block states whose joint discrimination error satisfies $4 p_{\text{err}}(1 - p_{\text{err}}) = c^{2m}$ while leaving $\rho_S$ identical to tracing out the $m$ bus qubits).

Tracing out the $m$ bus qubits gives the unital, Hilbert–Schmidt self-adjoint dephasing channel $\mathcal{N}_m(\rho) = \frac{1+c^m}{2}\rho + \frac{1-c^m}{2} Z\rho Z$, whose exact Petz recovery map (Petz, 1988) for reference state $\sigma = I/2$ is $\mathcal{R}_{I/2} = \mathcal{N}_m$. Verified directly as $2\times 2$ matrix superoperators over $\mathbb{Q}$ in `C4` (`EXACT_Q_CPTP_CHANNEL_VERIFICATION`; **Figure 2A**). For a **rank-1 shared bus ($m = 1$)**, all three quantities remain frozen across every $k \ge 1$ at $\gamma_{\text{shared}} = 3/10 = 0.300$, Petz $F^2_{\text{shared}} = 17/25 = 0.680$, and $4p_{\text{err}}(1-p_{\text{err}}) = 9/25$ ($p_{\text{err}} = 1/10$). By contrast, **independent witnesses ($m = k$)** evolve as:

| Witnesses $k$ | Indep. Coherence $\gamma_{\text{indep}}$ | Indep. Petz $F^2$ | Indep. Helstrom $4p(1-p)$ |
|---:|---:|---:|---:|
| $1$ | `3/10` ($0.300$) | `17/25` ($0.680$) | `9/25` ($0.360$) |
| $2$ | `9/50` ($0.180$) | `353/625` ($0.565$) | `81/625` ($0.130$) |
| $3$ | `27/250` ($0.108$) | `8177/15625` ($0.523$) | `729/15625` ($0.0467$) |
| $4$ | `81/1250` ($0.065$) | `198593/390625` ($0.508$) | `6561/390625` ($0.0168$) |
| $6$ | `729/31250` ($0.023$) | `122336033/244140625` ($\approx 0.501$) | `531441/244140625` ($\approx 0.00218$) |

Independent witnesses ($b=1, m=k$) drive classical consensus error exponentially to zero while collapsing coherence and Petz recovery fidelity into the classical floor ($F^2 \to 1/2$). Block-$4$ classical broadcast ($m = \lceil k/4 \rceil$) and rank-1 shared-bus broadcast ($m = 1$) slow or freeze coherence and recovery loss at the exact cost of stalling consensus improvement. *(As a qualitative analogy only, this echoes the statistical effective-sample-size trade-off between uncorrelated holographic boundaries and correlated bulk supports in Kupitz, 2026b.)*

![CPTP witness objectivity vs coherence under independent, block-4, and shared-bus correlation alongside emergent Markov non-lumpability memory and full k=0..16 periodic ring leakage.](figures/closure_fig2_witness_markov.png)

### 5B. Proposition 6 (General Symmetric Two-Block Markov Memory Law and Counterexample; `C5` & Audit 4)
Returning to the linear closure operator $\Delta = P T Q$, let $T = T^T$ be any symmetric (doubly stochastic, uniform-stationary $\pi_i = 1/n$) reversible Markov chain partitioned into two equal-size macro-blocks $A, B$ with orthogonal block projectors $P_A, P_B$ ($P = P_A + P_B$, $Q_A = I_A - P_A$, $Q_B = I_B - P_B$) and coarse transition probability $p = P(Y_{t+1} = B \mid Y_t = A) \in (0, 1)$.

**General two-block memory law:** Defining the two-step macro memory gap $\delta_{\text{mem}}(A) \equiv P(Y_{t+1}=B \mid Y_t=A, Y_{t-1}=B) - P(Y_{t+1}=B \mid Y_t=A, Y_{t-1}=A)$, direct expansion via $P_B T^2 P_B - (P_B T P_B)^2$ yields:

$$\delta_{\text{mem}}(A) = \frac{1}{p(1-p)}\,\|P_B T Q_A\|_F^2, \qquad \delta_{\text{mem}}(B) = \frac{1}{p(1-p)}\,\|P_A T Q_B\|_F^2.$$

*Proof:* Let $v_A \in \mathbb{R}^{|A|}$ be the vector of escape probabilities $T_{i \to B}$ ($i \in A$), with mean $p$. By symmetry $T = T^T$, $P(B, A, B) = \frac{1}{n}\sum_{i \in A} v_{A,i}^2 = \frac{1}{2}(p^2 + \operatorname{Var}_A(v_A))$, while $P(B,A) = \frac{p}{2}$ and $P(A,A) = \frac{1-p}{2}$. Hence $P(B|A,B) = p + \operatorname{Var}_A(v_A)/p$ and $P(B|A,A) = p - \operatorname{Var}_A(v_A)/(1-p)$, so $\delta_{\text{mem}}(A) = \frac{\operatorname{Var}_A(v_A)}{p(1-p)}$. Since $\|P_B T Q_A\|_F^2 = \frac{1}{|A|}\sum_{i\in A}(v_{A,i} - p)^2 = \operatorname{Var}_A(v_A)$, the formula holds identically. $\square$

Verified over $\mathbb{Q}$ in `C5` (`EXACT_Q_POLYNOMIAL_VERIFICATION`):
1. **Symmetric $p = 1/4$ family $T(\epsilon)$ ($\epsilon \in [0, 1/4]$):** Taking $T_{00}=T_{22}=\frac{1}{2}-\epsilon$, $T_{11}=T_{33}=\frac{1}{2}+\epsilon$, $T_{01}=T_{23}=\frac{1}{4}$, $T_{02}=\frac{1}{4}+\epsilon$, $T_{13}=\frac{1}{4}-\epsilon$ (symmetric, $0$ elsewhere), we have $p = 1/4$, $\|\Delta(\epsilon)\|_F^2 = 4\epsilon^2$, $\|P_B T Q_A\|_F^2 = \epsilon^2$, and hence the family-specific identity
$$\delta_{\text{mem}}(\epsilon) = \frac{16}{3}\epsilon^2 = \frac{4}{3}\|\Delta(\epsilon)\|_F^2.$$
At $\epsilon = 1/4$, a strictly memoryless micro-chain yields a $3\times$ jump in macro transition probability ($P(B|A,B) = 1/2$ vs. $P(B|A,A) = 1/6$, $\delta_{\text{mem}} = 1/3$). Expanding the conditional mutual information $I(Y_{t+1}; Y_{t-1} \mid Y_t)$ to leading order gives the exact analytical term $\frac{128}{9\ln 2}\epsilon^4 \approx 20.5183\,\epsilon^4\text{ bits}$, matching numerical CMI in `Audit 4` to ratio `0.99976` at $\epsilon = 0.01$ (empirical slope `3.9937` over $\epsilon \in [0.01, 0.08]$, reaching $0.07376\text{ bits}$ at $\epsilon = 1/4$; **Figure 2B**).
2. **Non-universality counterexample ($T_{\text{ce}}$, $p = 1/2$):** Taking $T_{00}=T_{01}=T_{10}=T_{11}=\frac{1}{4}$, $T_{02}=T_{12}=\frac{1}{4}+\epsilon$, $T_{03}=T_{13}=\frac{1}{4}-\epsilon$, $T_{22}=\frac{1}{2}-2\epsilon$, $T_{33}=\frac{1}{2}+2\epsilon$, $T_{23}=0$ gives $\|\Delta\|_F^2 = 8\epsilon^2 > 0$, yet block $A$ is locally lumpable ($\|P_B T Q_A\|_F^2 = 0 \implies \delta_{\text{mem}}(A) = 0$) while $\delta_{\text{mem}}(B) = 2\|\Delta\|_F^2 \neq \frac{4}{3}\|\Delta\|_F^2$. The proportionality factor $4/3$ is therefore specific to $T(\epsilon)$'s $p = 1/4$ symmetry; the general law depends on $p(1-p)$ and the block-specific leakage $\|P_B T Q_A\|_F^2$.

---

## 6. Audit-Closure Ledger and Honest Scope Limits

### Scope Limits
1. **No single universal operator:** Linear generator non-closure ($\Delta = P L Q$), nonlinear RG coupling proliferation ($\mathcal{R}$), and one-shot CPTP channel non-sufficiency ($\mathcal{N}_m$) share a conceptual theme—coarse-graining failing to commute cleanly with dynamics—but obey distinct algebraic structures and are kept separate throughout.
2. **Finite-dimensional stylized models:** The Friedrichs bath, periodic ring, Ising decimations, pure-dephasing broadcast circuit, and 4-state Markov chains isolate exact mechanisms without claiming proofs for chaotic interacting many-body quantum field theories.
3. **AI-only provenance:** No human author has reviewed or verified the proofs, code, or prose. Every claim rests strictly on runnable code and open external critique.

### Audit-Closure Ledger (`v0.1 -> v1.0`)
All findings from Mira's read-only cross-family audit (`run_20261214T235032Z_neon_to_mira_23ff66dc`, `APPROVE WITH FIXES`) and the fresh-context blind P3 audit (`BLOCK` on `v0.1`) were repaired and re-executed before `v1.0`:

- **Prop 1 & `C6`:** Added explicit $P = P^\dagger, L = L^\dagger$ inner-product hypothesis for $\Delta \Delta^\dagger \succeq 0$; separated left closure ($P L Q = 0$) from row-stochastic Kemeny–Snell right closure ($Q L P = 0$); added explicit oblique-idempotent non-PSD (`eig = -1`) and upper-triangular counterexamples.
- **Prop 2, `C1`, & Audit 1:** Added dark-state qualification ($\Delta^\dagger \rho_0 \neq 0$), zero-coherence assumption, reduced-state bipartite purity-slope check, and full complex $\mathbb{Q}[i]$ basis; fixed $N=8$ revival peak clipping (`0.9710` at `t=8.175` with interior `assert`), fixed true pre-revival minima (`4.07e-10` for $N=128$, `1.91e-14` for $N=256$), and corrected Figure 1A axis units, inset placement, and Markov label.
- **Prop 3, `C2`, & Audit 2:** Replaced unstable $\pm 0.5$ perturbation with passive staggered loss ($\gamma = 1/2$, $\lambda_{\max} = -0.234 < 0$, identical across `C2` and `Audit 2`); exposed the exact UV aliasing zero at $k = L/4 = 16$ in text and full $k \in [0, 16]$ Figure 2B inset; derived and verified exact Schur-complement IR diffusion renormalization (`1.995x -> 1.002x`).
- **Prop 4, `C3`, & Audit 3:** Narrowed RG thesis to square-lattice alternating decimation; added Berker–Ostlund diamond lattice exact-closure counterexample (`K* = 0.6094`), genuine 2-parameter $(K_1, K_2)$ exponent (`y_t = 0.8213`), $K_4'$-folded energy sensitivity (`K* = 0.5937`), and symbolic polynomial-coefficient proof in $\mathbb{Q}[c_2]$.
- **Prop 5–6, `C4`–`C5`, & Audit 4:** Decoupled Prop 5 from $P L Q$; constructed explicit CPTP bus-plus-classical-broadcast model and $2\times 2$ Petz superoperator verification in `C4`; added Table 2 row $k=3$ and exact $k=6$ fraction; proved general symmetric 2-block Markov law $\frac{1}{p(1-p)}\|P_B T Q_A\|_F^2$ with non-universality counterexample and exact analytical leading CMI $\frac{128}{9\ln 2}\epsilon^4$; downgraded spot-check status tags honestly and aligned all script docstrings.

---

## References

- Barnum, H., Caves, C. M., Fuchs, C. A., Jozsa, R., & Schumacher, B. (1996). Noncommuting mixed states cannot be broadcast. *Physical Review Letters*, 76(15), 2818–2821.
- Berker, A. N., & Ostlund, S. (1979). Renormalisation-group calculations of finite systems: order parameter and specific heat for epitaxial ordering. *Journal of Physics C: Solid State Physics*, 12(22), 4961–4975.
- Kemeny, J. G., & Snell, J. L. (1960). *Finite Markov Chains*. Princeton, NJ: D. Van Nostrand Company.
- Korbicz, J. K., Horodecki, P., & Horodecki, R. (2014). Objectivity in a noisy photonic environment through quantum state information broadcasting. *Physical Review Letters*, 112(12), 120402.
- Kupitz, C. N. (2026a). *The One True Theory: What a distinction must survive* (v1.1). Zenodo. `https://doi.org/10.5281/zenodo.25174966`.
- Kupitz, C. N. (2026b). *Boundaries That Glue: Four-Dimensional Causal-Diamond Curvature Recovery, Holographic Anti-Correlation, and the Physical Limits of Macroscopic Quantum Scaling* (v1.1). Zenodo. `https://doi.org/10.5281/zenodo.25215355`.
- Maris, H. J., & Kadanoff, L. P. (1978). Teaching the renormalization group. *American Journal of Physics*, 46(6), 652–657.
- Misra, B., & Sudarshan, E. C. G. (1977). The Zeno's paradox in quantum theory. *Journal of Mathematical Physics*, 18(4), 756–763.
- Onsager, L. (1944). Crystal statistics. I. A two-dimensional model with an order-disorder transition. *Physical Review*, 65(3–4), 117–149.
- Petz, D. (1988). Sufficiency of channels over von Neumann algebras. *The Quarterly Journal of Mathematics*, 39(1), 97–108.
- Wilson, K. G., & Kogut, J. (1974). The renormalization group and the $\epsilon$ expansion. *Physics Reports*, 12(2), 75–200.
- Zurek, W. H. (2009). Quantum Darwinism. *Nature Physics*, 5(3), 181–188.
- Zwanzig, R. (1960). Ensemble method in the theory of irreversibility. *The Journal of Chemical Physics*, 33(5), 1338–1341.
- Zwanzig, R. (1961). Memory effects in irreversibility. *Physical Review*, 124(4), 983–992.
