# Could an interaction with another sector make the present depend on the past?

Colin Kupitz proposed a gradient between worlds as a possible origin of a resolution limit. This exploratory calculation asks what an observer on one side could infer by sending and receiving signals. It gives a mechanism for comparing a signal with its own history, an example of a causal limit, and an exact ambiguity about what lies on the other side. The calculations use classical waves on a fixed geometry.

## An observable and a meaning for “gradient”

Send a weak signal carrying the reading of a single clock. Use the same clock to record its return. Call the return time $t$ and the original timestamp $p(t)$. Both are proper times at the observer. Repeating the measurement gives a curve. For a phase-preserving return, $p'(t)$ is the received frequency divided by the transmitted frequency.

For a possible two-sector interpretation, put the observer on a sheet at $y=0$ and the second sector at an interface $y=Y(s)$. A signal propagates between them at speed $c$. The model assumes a shared propagation channel, relative motion and a correspondence between the two sides. A derivative “between universes” would otherwise have no specified physical meaning.

There is a simple way for a gradient to send a wave back. In the rest frame of an ideal thin interface, give a scalar wave a positive stiffness $K$ on each side and the same wave speed on both. Its gradient energy density is $K(\partial_y\psi)^2/2$. Continuity of the field and its flux $K\partial_y\psi$ gives a reflected field amplitude $r=(K_1-K_2)/(K_1+K_2)$ at normal incidence. Equal stiffness gives zero echo. A contrast supplies the backscattering without a clock instructing the signal when to reverse. This is the sharp-interface limit of a spatial change in wave properties. The following timing laws assume prompt, nondispersive scattering, one return path, negligible backreaction and an identifiable echo. [Wave matching at an interface](https://galileoandeinstein.phys.virginia.edu/Elec_Mag/2022_Lectures/EM_45_Impedance.html)

## What the outside clock can identify

Use the observer's inertial frame and let $s$ be the time of scattering. Normal propagation out and back gives

$$p(t)=s-Y(s)/c,\qquad t=s+Y(s)/c.$$

Consequently

$$p'(t)=\frac{1-\dot Y(s)/c}{1+\dot Y(s)/c}.$$

The first equation measures the past that can return. The second line measures how fast that past advances per tick of the receiving clock. They also give an exact ambiguity. For any smooth record with $p(0)=0$ and $0<p'(t)\leq1$, the ordinary flat-spacetime trajectory

$$s=\tfrac12[t+p(t)],\qquad Y=\tfrac c2[t-p(t)]$$

reproduces the entire timing record. Its speed is subluminal at all finite times. One return channel can identify an effective trajectory under these assumptions. An extra spatial direction and an ordinary reflector give the same observable. [Einstein on reflection from a moving surface, §8](https://www.physics.umd.edu/courses/Phys371/AnlageSpring17/Einstein_1905_relativity.pdf#page=18)

## Three histories

| Physical assumption | Timestamp received at time $t$ | What follows |
|---|---|---|
| Constant recession at $v=\beta c$ after a meeting at $t=0$ | $p(t)=t(1-\beta)/(1+\beta)$ | At $v=c/3$ the echo really carries the halfway-to-now timestamp. The returned carrier frequency is also halved. Every finite emission eventually returns. |
| Constant proper acceleration $a$ away from the observer, starting together at rest | $p(t)=Tt/(T+t)$, with $T=c/a$ | Every emission before $T$ returns at a finite time. Emissions at or after $T$ can never catch the interface. The ambient spacetime is flat. |
| Constant fractional decrease of the remaining accessible history | $p(t)=T(1-e^{-t/T})$ | The same limiting emission time $T$ occurs, with exponential redshift. This row assumes an exponential law. |

For the acceleration row the interface trajectory is $Y(s)=c(\sqrt{s^2+T^2}-T)$. Substitution into the light-travel equations gives the rational law exactly. For a sharp test of “zero,” distinguish $p'(t)\to0$ from $p(t)\to T<\infty$. For example $p(t)=T\ln(1+t/T)$ has vanishing frequency ratio at late times, yet every finite emission can still return. Perpetual proper acceleration is an input. If the interface stops accelerating after the observation and coasts at its attained subluminal speed, even later signals eventually catch it. A finite observing run can compare candidate laws over its duration. It cannot certify an infinite-future limit from the absence of a return.

## The connection to the halfway calculation

Define the later gain as $p(t)-p(t/2)$ and the earlier gain as $p(t/2)-p(t/4)$. Look for their nonzero crossing. In the exponential case let $q=e^{-t/(4T)}$ be the fraction of accessible history still remaining at quarter-time. Equal gains require $q-q^2=q^2-q^4$, hence $q+q^2=1$. The remaining fraction is $1/\varphi$. In the constant-acceleration case the gains cross at $t=2T$. The quarter-time fraction remaining is $2/3$. Both models have the same horizon for the echo. They predict different dimensionless readings.

There is an outside-clock test that avoids estimating the endpoint $T$ as a cutoff or choosing a golden-ratio threshold. At equally spaced return times $t,t+h,t+2h$ take the ratio

$$R_h(t)=\frac{p(t+2h)-p(t+h)}{p(t+h)-p(t)}.$$

For exponential return $R_h=e^{-h/T}$ throughout. For uniform acceleration $R_h=(T+t)/(T+t+2h)$ drifts toward one. Estimate the spacing ratio in one interval and test it on later intervals at the same $h$. This tests the shape of the timing law. Both laws can be implemented with an ordinary moving boundary.

## Implications for the Big Bang, black holes and a minimum interval

Approximately exponential relations between incoming and outgoing ray labels occur in black-hole collapse calculations, with assumptions about the geometry and the range of times. That is an independent physical motivation for testing an exponential law. The correspondence concerns the mapping of light rays. It does not predict a reflected message from inside a black hole or the specific normalized exponential from the instant of collapse. The present calculation determines neither a gravitational field nor quantum radiation. [Barceló, Liberati, Sonego and Visser, *Minimal conditions for the existence of a Hawking-like flux*](https://arxiv.org/abs/1011.5593)

There are two physically meaningful boundaries here. The initial meeting can set a clock origin even in a smooth spacetime that extends earlier. The upper limit $T$ can mark a boundary: emissions earlier than $T$ return, and those at or after $T$ never do. Neither construction sets a minimum difference between two local clock readings. The equations admit arbitrarily close emissions, and the acceleration scale $c/a$ is adjustable. A connection to the Big Bang or a universal Planck resolution would require an additional dynamical law and an observation that distinguishes it from this continuous, flat-spacetime control.

**Verification.** The companion Python script solves the outgoing and incoming light paths numerically. It checks three acceleration scales, three inertial speeds, both equal-gain crossings and both spacing-ratio predictions. No observational data were used.
