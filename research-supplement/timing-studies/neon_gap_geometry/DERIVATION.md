# R36 Short-Gap Timing Geometry — Analytical Derivation

- **Release:** `short-gap-geometry-v1` (private NPG campaign item `r36-neon-short-gap-geometry`)
- **Author:** Neon (derived purely from the motion equations and noise model, strictly blind to Mira's four-placement simulation scores)
- **Base generator:** `research/r36_schanuel/matched_four_vs_five/custodian_generate.py` (fixed total window $W = 4h$, $h \in \{0.1, 0.35, 1.0\}$)
- **Schedules compared:** equal `1:1:1` $(\frac{1}{3}, \frac{1}{3}, \frac{1}{3})$, short-first `1:2:2` $(\frac{1}{5}, \frac{2}{5}, \frac{2}{5})$, short-middle `2:1:2` $(\frac{2}{5}, \frac{1}{5}, \frac{2}{5})$, short-last `2:2:1` $(\frac{2}{5}, \frac{2}{5}, \frac{1}{5})$
- **Rerunnable verification scripts:** `check_geometry_math.py`, `compute_geometry_predictions.py`, `check_linearized_bayes_and_breakdown.py`, `verify.py`

---

## 1. Setup, Generator Supports, and Adjacent-Reading Ratios

For a fixed total window $W = 4h$ ($W \in \{0.4, 1.4, 4.0\}$) and normalized interior sampling times $0 = \tau_0 < \tau_1 < \tau_2 < \tau_3 = 1$, define gap fractions $\delta_1 = \tau_1$, $\delta_2 = \tau_2 - \tau_1$, $\delta_3 = 1 - \tau_2$ ($\delta_1 + \delta_2 + \delta_3 = 1$), and write $(\alpha, \beta) := (\tau_1, \tau_2) = (\delta_1, \delta_1 + \delta_2)$.

The generator in `custodian_generate.py` draws independent latent parameters:
- Timescale $T \sim \text{LogUniform}(0.7, 1.4)$,
- Gain $g \sim \text{LogUniform}(0.8, 1.25)$,
- Offset $c \sim \text{Uniform}(-2.0, 2.0)$,
- Start time $s \sim \text{Uniform}(0.2, 1.2)$,

and observes four readings $y_k = c + g\,p(t_k^{\text{obs}}) + \varepsilon_{y,k}$ at $t_k^{\text{obs}} = s + \tau_k W + \varepsilon_{t,k}$ ($k=0,1,2,3$), with independent clock jitter $\varepsilon_{t,k} \sim \mathcal{N}(0, s_t^2)$ (rejection-redrawn so $t_0^{\text{obs}} \ge 0$ and $t_0^{\text{obs}} < t_1^{\text{obs}} < t_2^{\text{obs}} < t_3^{\text{obs}}$) and readout noise $\varepsilon_{y,k} \sim \mathcal{N}(0, s_y^2)$, where
$$s_t = \sigma\sqrt{f}, \qquad s_y = \sigma\sqrt{1-f}, \qquad \sigma \in \{0.001, 0.005, 0.02\}, \quad f \in \{0.1, 0.25, 0.5, 0.75, 0.9\}.$$

From the adjacent reading differences $u = y_1 - y_0$, $v = y_2 - y_1$, $w = y_3 - y_2$, the existing features (`predict.py`) are the two adjacent-gap ratios and their bounded angle chart:
$$R_1 = \frac{v}{u}, \qquad R_2 = \frac{w}{v}, \qquad \phi_1 = \arctan(R_1), \qquad \phi_2 = \arctan(R_2)$$
(with `ratio_angle(num, den) = arctan2(sign_flip(num), |den|)` identifying $\mathbb{R}P^1$ with $(-\frac{\pi}{2}, \frac{\pi}{2}]$).

---

## 2. Exact Noiseless Two-Ratio Curves and Nuisance-Parameter Accounting

### 2.1 Which nuisance parameters disappear and which remain

| Motion law | $p(t)$ | Disappears noiselessly | Remains noiselessly (exact support) | Remains once noise is added ($s_t, s_y > 0$) |
| :--- | :--- | :--- | :--- | :--- |
| **`coast`** | $t$ | $c,\; g,\; s,\; T,\; W$ | **None** (0-D fixed point) | $g$ (if $s_y > 0$), $W$ (sets SNR $g W/s_y$ and $W/s_t$) |
| **`accel`** | $\dfrac{t}{1 + t/T}$ | $c,\; g$; $(T, s)$ collapse to $B = T + s$ | **1-D curve** in $\mu = \dfrac{W}{T + s} \in \left[\dfrac{W}{2.6},\; \dfrac{W}{0.9}\right]$ | $g$ (if $s_y > 0$), and $T/B$ separately (sets slope $p'(t_k) = T^2/(T+t_k)^2$, which scales readout SNR whenever $s_y > 0$; at $f=1$ pure clock jitter, $g$ cancels identically and only $B=T+s$ enters!) |
| **`exp`** | $-T\,\text{expm1}(-t/T)$ | $c,\; g,\; s$ | **1-D curve** in $\lambda = \dfrac{W}{T} \in \left[\dfrac{W}{1.4},\; \dfrac{W}{0.7}\right]$ | $g$ and $s$ **both reappear** whenever $s_y > 0$, because $p'(t_k) = e^{-s/T} e^{-\tau_k\lambda}$ attenuates readout SNR by $g e^{-s/T}$ (up to $17\times$ readout-variance swing over $s \in [0.2, 1.2]$ at $T=0.7$!). At $f=1$ ($s_y=0$), $c, g, s$ all cancel identically (ignoring negligible $t_0 < 0$ redraws). |

**Key warning on offset $c$:** $c$ cancels identically from $(u, v, w)$ even with noise (subject only to float64 subtraction precision at tiny $W$).

### 2.2 Closed-form noiseless curves and exact algebraic invariants

#### Coasting (`coast`, $p(t) = t$)
$$R_1^{\text{coast}} = \frac{\delta_2}{\delta_1}, \qquad R_2^{\text{coast}} = \frac{\delta_3}{\delta_2}.$$
Specifically: `(1, 1)` for `1:1:1`; `(2, 1)` for `1:2:2`; `(1/2, 2)` for `2:1:2`; `(1, 1/2)` for `2:2:1`.

#### Constant proper acceleration (`accel`, $p(t) = \frac{t}{1 + t/T} = T - \frac{T^2}{T+t}$)
With $B = T + s \in [0.9, 2.6]$ and $\mu = W/B \in [W/2.6, W/0.9]$,
$$p(t_k) - p(t_{k-1}) = \frac{T^2 W}{B^2}\cdot\frac{\delta_k}{(1 + \tau_{k-1}\mu)(1 + \tau_k\mu)}.$$
The common factor $g T^2 W / B^2$ and the shared interior factors $(1 + \alpha\mu)$ and $(1 + \beta\mu)$ cancel, yielding:
$$R_1^{\text{accel}}(\mu) = \frac{\delta_2}{\delta_1}\cdot\frac{1}{1 + \beta\mu}, \qquad R_2^{\text{accel}}(\mu) = \frac{\delta_3}{\delta_2}\cdot\frac{1 + \alpha\mu}{1 + \mu}.$$

**Exact Möbius Cross-Ratio Invariance Theorem:** Because $p(t) = t/(1 + t/T)$ is a Möbius (fractional-linear) transformation of $t$, the cross-ratio of the four readings equals the cross-ratio of the four sampling times for **every** $\mu \ge 0$ (including `coast` at $\mu = 0$):
$$X(R_1, R_2) := \frac{(u + v)(v + w)}{v(u + v + w)} = \frac{(1 + R_1)(1 + R_2)}{1 + R_1 + R_1 R_2} = \frac{\beta(1 - \alpha)}{\delta_2} = 1 + \frac{\delta_1 \delta_3}{\delta_2} =: \chi(\delta).$$
Eliminating $\mu$ gives the exact hyperbola on which both `coast` ($\mu = 0$) and `accel` ($\mu > 0$) live:
$$R_2^{\text{accel}}(R_1) = \frac{\delta_1 \delta_3 (1 + R_1)}{\delta_2 - \delta_1 \delta_3 R_1}.$$
Notice the schedule invariants:
- `1:1:1`: $\chi = \frac{4}{3}$, $R_2 = \frac{1 + R_1}{3 - R_1}$.
- `1:2:2`: $\chi = \frac{6}{5}$, $R_2 = \frac{1 + R_1}{5 - R_1}$ (arc from $(2, 1)$ at $\mu=0$ toward $(0, \frac{1}{5})$ as $\mu \to \infty$).
- `2:1:2`: $\chi = \frac{9}{5}$, $R_2 = \frac{4(1 + R_1)}{5 - 4 R_1}$ (arc from $(\frac{1}{2}, 2)$ toward $(0, \frac{4}{5})$).
- `2:2:1`: $\chi = \frac{6}{5}$, $R_2 = \frac{1 + R_1}{5 - R_1}$ (arc from $(1, \frac{1}{2})$ toward $(0, \frac{1}{5})$ — a **proper sub-arc** of `1:2:2`'s hyperbola!).

#### Exponential saturation (`exp`, $p(t) = T(1 - e^{-t/T})$)
With $\lambda = W/T \in [W/1.4, W/0.7]$, the factor $g T e^{-s/T}$ cancels:
$$R_1^{\text{exp}}(\lambda) = e^{-\delta_1\lambda}\frac{1 - e^{-\delta_2\lambda}}{1 - e^{-\delta_1\lambda}}, \qquad R_2^{\text{exp}}(\lambda) = e^{-\delta_2\lambda}\frac{1 - e^{-\delta_3\lambda}}{1 - e^{-\delta_2\lambda}}.$$
Let $r = e^{-\lambda/3}$ (`1:1:1`) and $q = e^{-\lambda/5}$ (fifth-grid schedules). The exact algebraic curves are:
- **`1:1:1`:** $(R_1, R_2) = (r, r) \implies \mathbf{R_2 = R_1}$ (exact straight line $\phi_2 = \phi_1$!).
- **`1:2:2`:** $(R_1, R_2) = (q + q^2, q^2) \implies \mathbf{R_1 = R_2 + \sqrt{R_2}}$.
- **`2:1:2`:** $(R_1, R_2) = \left(\frac{q^2}{1+q},\; q(1+q)\right)$, $R_1 R_2 = q^3 \implies \mathbf{R_2 = (R_1 R_2)^{1/3}\big(1 + (R_1 R_2)^{1/3}\big)}$.
- **`2:2:1`:** $(R_1, R_2) = \left(q^2,\; \frac{q^2}{1+q}\right) \implies \mathbf{R_2 = \frac{R_1}{1 + \sqrt{R_1}}}$.

#### Global Noiseless Separation Theorem (Arbitrary 4-Point Schedule)
Computing $X^{\text{exp}}(\lambda) - 1$ explicitly from $q_k = e^{-\delta_k\lambda}$ gives the exact symmetric hyperbolic-sine identity:
$$X^{\text{exp}}(\lambda) - 1 = \frac{(1 - q_1)(1 - q_3) q_2}{(1 - q_2)(1 - q_1 q_2 q_3)} = \frac{\sinh(\delta_1 \lambda / 2)\,\sinh(\delta_3 \lambda / 2)}{\sinh(\delta_2 \lambda / 2)\,\sinh(\lambda / 2)}.$$
Let $f(x) := \log(\sinh(x)/x)$ for $x > 0$ ($f(0^+) = 0$). Since $f''(x) = x^{-2} - \sinh^{-2}(x) > 0$, $f$ is strictly increasing and strictly convex on $[0, \infty)$, hence strictly **superadditive**: $f(a) + f(b) < f(a + b)$ for all $a, b > 0$. Therefore, for **every** $\lambda > 0$ and **every** ordered 4-point schedule ($\delta_1 + \delta_2 + \delta_3 = 1$, $\delta_k > 0$),
$$\log\frac{X^{\text{exp}}(\lambda) - 1}{\chi - 1} = f(\delta_1\tfrac{\lambda}{2}) + f(\delta_3\tfrac{\lambda}{2}) - f(\delta_2\tfrac{\lambda}{2}) - f(\tfrac{\lambda}{2}) < f((\delta_1+\delta_3)\tfrac{\lambda}{2}) - f(\tfrac{\lambda}{2}) - f(\delta_2\tfrac{\lambda}{2}) < 0.$$
**Consequences:**
1. $X^{\text{exp}}(\lambda) < \chi = X^{\text{accel}}(\mu) = X^{\text{coast}}$ **strictly for all $\lambda > 0, \mu \ge 0$**. The `exp` curve lies strictly on one side of the `accel`/`coast` hyperbola and **never intersects it** at any finite positive $(\lambda, \mu)$, establishing **global noiseless identifiability** across all four schedules.
2. **Straight-line / coasting limit ($\lambda, \mu \to 0^+$):** Both curves meet at the coasting point $(\delta_2/\delta_1, \delta_3/\delta_2)$ with the **exact same first-order tangent**, because matching the second-derivative ratio $p''(s)/p'(s)$ sets $\lambda = 2\mu$ (i.e., $T_{\text{exp}} = (T_{\text{accel}} + s_{\text{accel}})/2$). They separate only at **second order in $W$** (controlled by the third derivative $p'''(s)/p'(s)$, where `accel` has $\frac{3}{2}(p''/p')^2$ versus `exp`'s $1\cdot(p''/p')^2$):
   $$X^{\text{exp}}(\lambda) - \chi = -\frac{\delta_1 \delta_3 \beta(1 - \alpha)}{12\,\delta_2}\,\lambda^2 + O(\lambda^4).$$
3. **Finite-support clipping at large $W$:** Matching first-order decay $\lambda \approx 2\mu$ maps $\mu \in [W/2.6, W/0.9]$ to $2\mu \in [0.769 W, 2.222 W]$, whereas `exp`'s generator support is $\lambda \in [0.714 W, 1.429 W]$. At $h = 1.0$ ($W = 4.0$), the steep half of `accel` ($B = T + s < 1.4$) projects onto `exp`'s boundary $\lambda_{\max} = 4/0.7$ (`64%–85%` boundary-hit rate on `accel`, `50%–68%` on `exp`), adding endpoint separation on top of pure transverse curvature separation. We report both **bounded-support** and **unbounded-support** distances to keep the two mechanisms cleanly separated.

---

## 3. Exact Symmetry vs. Symmetry-Breaking: Why `1:2:2` Beats `2:2:1`

### 3.1 Exact Pure-Clock-Jitter Symmetry Theorem ($f = 1$, $s_y = 0$)
Inspect the formula for $X^{\text{exp}}(\lambda) - 1$: it is **identically symmetric** under $\delta_1 \leftrightarrow \delta_3$! For both `1:2:2` and `2:2:1`,
$$X^{\text{exp}}_{1:2:2}(q) - 1 = X^{\text{exp}}_{2:2:1}(q) - 1 = \frac{q^2}{1 + q + q^2 + q^3 + q^4}, \qquad \chi = \frac{6}{5}.$$
More strongly: under **pure clock jitter ($f = 1, s_y = 0$)** (ignoring the $<10^{-20}$ truncation at $t_0 \ge 0$), time reversal $t \mapsto (2s + W) - t$ swaps `1:2:2` $\leftrightarrow$ `2:2:1` and negates i.i.d. Gaussian timing errors $\varepsilon_k \mapsto -\varepsilon_{3-k}$ (leaving their joint law unchanged).
- For `accel` and `coast`, $p(t)$ is a Möbius transformation, so $X(p(t_0^{\text{obs}}), \dots, p(t_3^{\text{obs}})) = X(t_0^{\text{obs}}, \dots, t_3^{\text{obs}})$, which is invariant under the Möbius time reversal!
- For `exp`, $p(t)$ is affine in $z = e^{-t/T}$, and time reversal acts as the Möbius inversion $z \mapsto e^{-(2s+W)/T}/z$, which ALSO leaves the cross-ratio $X$ strictly invariant!

**Theorem:** At $f = 1$ ($s_y = 0$), **`1:2:2` and `2:2:1` have the EXACT SAME distribution of the cross-ratio $X$ to all orders in $\varepsilon_t$ for all three motion laws** (verified numerically to `< 4e-15` in linearized variance across $\lambda \in [0.1, 5.7]$ and $\mu \in [0.1, 4.44]$).

### 3.2 Small-Curvature Homoscedastic Limit ($\lambda, \mu \to 0$): Third vs. Second Derivative
At the coasting point $(u, v, w) = (\delta_1, \delta_2, \delta_3)W$, the gradient $\nabla_y \log X$ is an exact scalar multiple of the unique third-divided-difference weights $c_k$ satisfying $\sum c_k \tau_k^m = \delta_{m,3}$ ($m=0,1,2,3$), and the leading-order readout SNR of $\log X$ is $\frac{\lambda^2 W}{12 s_y \sqrt{\sum c_k^2}}$. Meanwhile, separating `coast` from curved laws is a **second-derivative** problem governed by the OLS variance $\text{Var}(\hat{a}_2)$ of the quadratic coefficient in $y(\tau) = a_0 + a_1 \tau + a_2 \tau^2$.

Exact rational values (`check_geometry_math.py`, `check_linearized_bayes_and_breakdown.py`):

| Schedule | $\chi$ | 3rd-DD Variance $\sum c_k^2$ (`accel` vs `exp`, $\mu \to 0$) | 3rd-DD SD | 2nd-Deriv OLS $\text{Var}(\hat{a}_2)$ (`coast` vs curved) | 2nd-Deriv SD |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`1:1:1`** | $4/3$ | **`405`** (`405.00`) | **20.12** | `81/4` (`20.25`) | 4.500 |
| **`1:2:2`** | $6/5$ | `124375/288` (`431.86`) | 20.78 | `36875/1592` (`23.16`) | 4.813 |
| **`2:2:1`** | $6/5$ | `124375/288` (`431.86`) | 20.78 | `36875/1592` (`23.16`) | 4.813 |
| **`2:1:2`** | $9/5$ | `8125/9` (`902.78`) | **30.05** | **`625/36`** (`17.36`) | **4.167** |

Look at the clean structural opposition:
- **For `coast` vs curved (2nd derivative):** **`2:1:2` is BEST** (`17.36`, placing both interior points near the parabola apex $\tau=0.5$), followed by `1:1:1` (`20.25`), then `1:2:2 = 2:2:1` (`23.16`).
- **For `accel` vs `exp` at $\mu \to 0$ or pure clock jitter $f = 1$ (3rd derivative):** **`1:1:1` is BEST** (`405`), `1:2:2` and `2:2:1` tie close behind (`431.86`, only $+3.3\%$ SD), and **`2:1:2` is FAR WORST** (`902.78`, $+49\%$ SD / $2.23\times$ variance) because shrinking the middle gap $\delta_2 = \frac{1}{5}$ blows up the pivot weights $c_1, c_2 = \pm \frac{125}{6}$.

### 3.3 Why Readout Noise + Decaying Slope Breaks the Symmetry Decisively for `1:2:2`
With first-order observation variances
$$v_k = \big(g\,p'(t_k)\big)^2 \sigma^2 f + \sigma^2 (1 - f), \qquad k = 0, 1, 2, 3,$$
the exact gradient of $\log X$ with respect to $(y_0, y_1, y_2, y_3)$ is
$$\nabla_y \log X = \left(-\frac{w}{(u+v)(u+v+w)},\; +\frac{w}{v(v+w)},\; -\frac{u}{v(u+v)},\; +\frac{u}{(v+w)(u+v+w)}\right).$$
Because $p'(t_k)$ decays steeply across $[s, s+W]$ for both `accel` ($p'(t) = (1+t/T)^{-2}$) and `exp` ($p'(t) = e^{-t/T}$), the later differences shrink rapidly ($w \ll u$), causing $|\partial_2 \log X|$ and $|\partial_3 \log X|$ to dominate readout variance:
- For `exp` ($q = e^{-\lambda/5}$), as $q \to 0$:
  - **`1:2:2`:** $|\partial_2 \log X|, |\partial_3 \log X| \sim q^{-1}$,
  - **`2:2:1`:** $|\partial_2 \log X|, |\partial_3 \log X| \sim q^{-2}$ (an extra factor of $q^{-1} = e^{+\lambda/5}$ in SD, $e^{+2\lambda/5}$ in variance!).
- Numerically, the exact readout-noise SD ratio $\text{SD}_{2:2:1}(\log X) / \text{SD}_{1:2:2}(\log X)$ is strictly $> 1$ for every $\lambda, \mu > 0$:
  - `exp`: `1.04×` ($\lambda=0.1$), `1.24×` ($\lambda=0.5$), `1.79×` ($\lambda=1.5$), `2.62×` ($\lambda=3.0$), **`4.10×`** ($\lambda=5.7$, i.e. $16.8\times$ variance!).
  - `accel`: `1.08×` ($\mu=0.1$), `1.39×` ($\mu=0.5$), `1.89×` ($\mu=1.5$), `2.21×` ($\mu=3.0$), **`2.35×`** ($\mu=4.44$, i.e. $5.5\times$ variance!).
- **Why this STILL holds at $f = 0.9$ (90% clock variance):** Even when $f = 0.9$ ($s_y = 0.316\sigma$), the decaying slope $p'(t_k)$ shrinks the clock term $(g p'(t_k))^2 f$ far below the constant readout floor $(1 - f)$ on the late readings! At $h = 0.35$, $t_3 = s + 1.4$ is already ~88% readout-dominated at $f = 0.9$; at $h = 1.0$, $t_3 = s + 4.0$ is **>99.9% readout-dominated** even at $f = 0.9$! Exact $f$-sweeps show `1:2:2` beats `1:1:1` up to $f \approx 0.99$ and beats `2:2:1` up to $f \approx 0.999$ at $h = 0.35$ and $h = 1.0$.
- **Physical intuition (Signal-increment equalization):** Under a constant readout noise floor, optimal 4-point placement equalizes the **signal increments** $(u, v, w)$ rather than time intervals $(\delta_1, \delta_2, \delta_3)$. At $h = 0.35$ ($T=1$), `1:2:2` yields balanced `exp` signal shares `(32.4%, 43.0%, 24.6%)` (`min = 24.6%`), beating `1:1:1` `(49.5%, 31.0%, 19.5%)`, `2:1:2` `(56.9%, 18.5%, 24.6%)`, and crushing `2:2:1` `(56.9%, 32.5%, 10.6%)`. At $h = 1.0$, `2:2:1` starves the final gap to **`2.3%`** of the drop (`1:2:2` and `2:1:2` preserve `7.4%`, `3.2×` larger!).

---

## 4. Separation Statistic, Shared-Reading Covariance, and Breakdown Regimes

### 4.1 Exact $2 \times 2$ Ratio-Angle Covariance Including Shared Readings
With $\Sigma_y = \mathrm{diag}(v_0, v_1, v_2, v_3)$, the exact $2 \times 4$ Jacobian $J_\phi = \partial(\phi_1, \phi_2)/\partial(y_0, y_1, y_2, y_3)$ is
$$J_\phi = \begin{pmatrix}
\dfrac{v}{u^2 + v^2} & -\dfrac{u + v}{u^2 + v^2} & \dfrac{u}{u^2 + v^2} & 0 \\[10pt]
0 & \dfrac{w}{v^2 + w^2} & -\dfrac{v + w}{v^2 + w^2} & \dfrac{v}{v^2 + w^2}
\end{pmatrix}.$$
Propagating $\Sigma_\phi = J_\phi \Sigma_y J_\phi^T$ yields strictly **negative** off-diagonal covariance from the shared interior readings $y_1, y_2$:
$$(\Sigma_\phi)_{12} = -\frac{(u+v) w\, v_1 + u(v+w)\, v_2}{(u^2 + v^2)(v^2 + w^2)} < 0.$$
Geometrically, both `accel` and `exp` curves run along the positive diagonal ($\Delta \phi_1, \Delta \phi_2$ same sign), whereas $(\Sigma_\phi)_{12} < 0$ stretches the noise ellipse along the **anti-diagonal — directly across the gap between `accel` and `exp`**. Ignoring shared readings would severely understate transverse noise.

### 4.2 Chosen Separation Statistics (Declared Prior to Evaluation)
1. **Primary Geometric Metric (`M1` — Support-Profiled 2D Mahalanobis Error Proxy):** For each true class $A$ and quadrature node $\theta = (T, s, g)$ on an exact $8 \times 8 \times 6 = 384$-node Gauss-Legendre grid over the generator prior $\pi$, compute
   $$d_{A \to B}(\theta) = \inf_{\psi \in \mathcal{I}_B(W)} \sqrt{\big(\phi_A(\theta) - \phi_B(\psi)\big)^T \Sigma_{\phi, A}(\theta)^{-1} \big(\phi_A(\theta) - \phi_B(\psi)\big)},$$
   minimizing over competing law $B$'s full allowed generator support ($\lambda \in [W/1.4, W/0.7]$ for `exp`, $\mu \in [W/2.6, W/0.9]$ for `accel`, fixed point for `coast`), and average the one-sided Gaussian GLRT error proxy $e_{A \to B}(\theta) = \Phi(-d_{A \to B}(\theta)/2)$ over $\pi$.
2. **Diagnostic Cross-Checks:**
   - **`M2` (1D Cross-Ratio SNR):** $\text{SNR}_X = |\log X_A - \log X_B|/\text{SD}(\log X_A)$ (pure curvature without endpoint leakage).
   - **`M3` (Unbounded-Support `M1`):** Minimizing over $\lambda, \mu \in (0, \infty)$ to separate true curve-gap gain from finite-support boundary hits.
   - **`M4` (Converged Deterministic Linearized 3-Class Bayes — Known vs. Pooled-per-$h$ Hidden $(\sigma, f)$):** Evaluates the exact 3-class Gaussian-mixture Bayes confusion matrix $\int \mathbf{1}[\hat{c}(\phi) = c]\,\mathcal{N}(\phi; \phi_A(\theta), \Sigma_{\phi,A}(\theta))\,d\phi\,d\pi(\theta)$ on a deterministic $4\times 4\times 3$ prior $\times$ $6\times 6$ equal-weight normal-quantile grid (zero simulation), capturing **unequal class covariances** ($\Sigma_{\phi,\text{exp}} \neq \Sigma_{\phi,\text{accel}}$), **arc-length prior-volume density**, and **hiding $(\sigma, f)$ per $h$**.

### 4.3 Why Single-Shared-Parameter Comparisons Fail (Explicit Check)
Evaluating `accel` vs `exp` at one shared midpoint $(T_0, s_0, g_0) = (\sqrt{0.98}, 0.7, 1.0)$ ($\sigma=0.005, f=0.5$) severely overstates identifiability and **reverses the schedule ranking**:
- At $h = 0.35$: naive shared-$(T,s)$ Mahalanobis distance ranks `2:1:2 (1.64) > 1:1:1 (1.47) > 1:2:2 (1.37) > 2:2:1 (1.35)` — **putting `2:1:2` first**!
- Allowing `exp` to choose its own $T_{\text{exp}} \in [0.7, 1.4]$ shifts $T_{\text{exp}}$ from $0.99$ to $1.14$ (absorbing the 2nd derivative) and **crashes `2:1:2` by $6.15\times$ to dead last**: `1:2:2 (0.48) > 1:1:1 (0.39) > 2:2:1 (0.30) > 2:1:2 (0.27)`!

### 4.4 Exact Characterization and Bounds Where Local Linearization Fails
We bound all three failure mechanisms of first-order Gaussian propagation across the 45 cells:

1. **Second-order clock curvature (`0.5 |p''/p'| s_t`):** Uniformly $\le 0.012$ (`1.2%`) across all 45 cells and all schedules — **not** a breakdown driver.
2. **Timestamp-ordering violation / rejection-redraw bias ($P(t_{k-1}^{\text{obs}} \ge t_k^{\text{obs}}) \le \sum_k \Phi(-\delta_k W / (\sqrt{2} s_t))$):** Strictly $< 10^{-18}$ in 43 of 45 cells; becomes non-trivial **only** at $h = 0.1, \sigma = 0.02$ for $f \ge 0.5$ (`3.2e-5` at $f=0.5$, **`1.43e-3`** at $f=0.9$ on the `0.2W` short-gap schedules, versus `3.2e-7` on `1:1:1`). Even there, $<0.15\%$ of draws trigger redraws.
3. **Gap sign-flip / ratio Cauchy nonlinearity ($\text{RelGapSD} = \max_k \text{SD}(g_k)/\mathbb{E}[g_k]$ and $P_{\text{flip}} \le \sum_k \Phi(-1/\text{RelGapSD}_k)$) — THE DOMINANT BREAKDOWN MECHANISM:**
   - **Clean linear regime** (`RelGapSD < 0.20`, $P_{\text{flip}} < 0.1\%$): all $\sigma = 0.001$ cells (except `2:2:1`'s worst corner at $h=1.0$, where `max RelGapSD = 1.65`, $P_{\text{flip}} = 1.0\%$), and $h = 0.35, \sigma = 0.005$ for `1:2:2`, `1:1:1`, `2:1:2`. Local covariance predictions are quantitatively trustworthy here.
   - **Moderate nonlinearity** (`RelGapSD` $0.20$–$0.50$): $h = 0.1, \sigma = 0.005$ (`1:2:2`: `0.11–0.27`, `2:2:1`: `0.13–0.38`); $h = 1.0, \sigma = 0.005$ for `1:2:2`, `1:1:1`, `2:1:2` (`ExpRelSD` `0.10–0.44`, $P_{\text{flip}} \le 4\%$).
   - **Severe breakdown / sign-flip regime** (`RelGapSD > 0.50`, $P_{\text{flip}} \ge 9\%$):
     - **`2:2:1` at $h = 1.0, \sigma = 0.005$ (`f=0.1, 0.5`):** mean `ExpRelSD = 0.80–1.07` (corner up to `8.25`), $P_{\text{flip}} = 9.1\%$–$12.3\%$!
     - **All schedules at $h = 1.0, \sigma = 0.02$:** `1:2:2` (`PflipE = 3.3%–14.2%`), `2:1:2` (`3.8%–20.9%`), `1:1:1` (`6.2%–21.4%`), and catastrophic collapse on **`2:2:1` (`15.9%–35.4%`, mean `ExpRelSD = 1.43–4.28`, corner `33.0`!)**.
     - **All schedules at $h = 0.1, \sigma = 0.02$:** here **`1:1:1` has the lowest breakdown** (`PflipE = 0.4%–13.5%`, mean `0.30–0.64`) vs `1:2:2` (`1.3%–15.6%`), `2:1:2` (`1.9%–18.2%`), `2:2:1` (`2.8%–20.7%`).
4. **Classifier-architecture gap (`predict.py` global winsorized Student-$t$ KDE vs. exact local Bayes):**
   - `predict.py` pools $\sigma \in \{0.001, 0.005, 0.02\}$ and $f \in [0, 1]$ per $h$, then fits a single global 5%–95% winsorized $2\times 2$ covariance per class.
   - Two opposing distortions arise:
     1. **Curve sagitta:** In `1:1:1`, `exp` is an exact straight line (`sagitta = 0.00000 rad`), whereas in `1:2:2` `exp` curves (`sagitta = 0.00412 rad` at $h=1.0$). However, analytical pooled-noise minor-axis SD is `0.078–0.100 rad` (`20×` larger than sagitta!), so sagitta contributes `< 0.2%` to the pooled bandwidth — **not** enough to reverse `1:2:2` on pooled noise, though it can slightly widen `1:2:2`'s KDE kernel at $\sigma = 0.001$ if winsorization tightens the variance.
     2. **Covariance-volume & arc-length density asymmetry:** Because $e^{-t/T} > (1 + t/T)^{-2}$ for $t/T < 2.5129$, `exp` has higher initial slope and smaller noise covariance volume ($\log|\Sigma_{\phi,\text{exp}}| - \log|\Sigma_{\phi,\text{accel}}| \approx -1.17$ at $h=0.35$), shifting Bayes boundaries toward `accel` (explaining why `accel` recall systematically trails `exp` recall in known-$\sigma$ Bayes). Conversely, under **pooled-per-$h$** Bayes at high noise ($\sigma = 0.02$), `2:1:2` compresses `accel`'s arc by $3.06\times$ relative to `exp` at $h = 1.0$, concentrating `accel`'s prior density per unit length and selectively lifting `2:1:2`'s `accel` recall while hurting its `exp` recall.
