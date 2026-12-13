# Equality constraints after the first gate

Write $s=S(N)$ for the minimum number of binary AND/OR gates with free complements and assume $s=S(N-1)+6$. A rigid input has one distinct direct consumer, passes its other operand at zero, and forces a constant at one. Up to complement, its gate is $G_x=x\lor H_x$. Distinct rigid inputs have distinct consumer gates by the established first-gate exclusions. Work in the live cone of a minimum circuit. The claims below apply to either end.

## Terminal private bits

For each terminal private $u$, the cofactor at one costs at least $S(N-1)+4$. In the one-rung proof put $u=1$ first, then set the same joining rail and opposite private pair to zero, and finally set the terminal rung to one. All four subsequent pins are essential and recover the old ladder. After fixing $u=1$, the joining rail $a$ still matters at the old upper vertex. Setting $a=0$ and the two opposite private bits to zero leaves the new lower clause $b\lor r$. Pinning $r=1$ recovers the old ladder with $b$ in place of $q$.

Thus $u=1$ costs exactly two gates. Its own gate becomes constant. Consequently $G_u$ has exactly one direct successor $H$. That successor must pass its other operand, since a constant $H$ would simplify a third gate or make the output constant. After choosing internal wire phases the first two gates on every terminal-private path therefore have the form

$$G_u=u\lor B,\qquad H=G_u\land J.$$

Here $B,J$ do not depend on $u$. This $H$ cannot be the direct consumer $G_t$ of any other rigid selector $t$. If it were, normalize it with respect to $t$. This gives $G_t=t\lor\neg G_u$ because $G_u=1$ must pass the other input. Neither $t$ nor $u$ reaches the remaining circuit except through this single bit. Since $u$ is essential, some setting of the other inputs has $B=0$ and a nonconstant downstream response. On that setting the output is either $t\lor\neg u$ or its complement. Both violate coordinatewise monotonicity.

This constrains each terminal-private path beyond the first gate. It does not force two different private paths to have different second gates. For example an AND on both private gates passes the other operand when either is one. If both private gates are $u\lor r$ and $v\lor r$ on the same rung and have the same second gate, they can be normalized to an AND there. Factoring the common $r$ saves one gate, ruling out that specific meeting in a minimum circuit.

## Joining rail pinned to one

Let $a$ join two vertices with rigid privates $p,u$. At $a=1$ those privates are irrelevant, so both can also be fixed to zero. The three distinct gates $G_a,G_p,G_u$ simplify. Any downstream consumer of $G_a$ outside this set also simplifies. If there is no such consumer, both $G_p$ and $G_u$ consume $G_a$. Otherwise setting the sole downstream private input to one masks $a$, contradicting its continued essentiality. In that case fixing the three inputs makes $G_p,G_u$ constant, so a downstream gate outside the set simplifies. The cofactor needs at most $s-4$ gates.

For $N\ge3$ this alone cannot rule out equality. Both upper vertices incident to a selected upper joining rail disappear. In the surviving $F_{N-2}$ prefix, OR the two incoming rails into the two last private inputs (two gates). Call the lower rail into the middle column $c$ and the lower joining rail $b$. The two remaining bottom clauses contribute $b\lor((q_m\lor z_m\lor c)\land(q_r\lor z_r))$, five gates, followed by one AND with the prefix. This gives at most $S(N-2)+8$, already below the allowance $s-4=S(N-2)+9$.

## OR-twin obstruction

Pinning the terminal rung to one yields exactly $S(N-1)+2$. Each of two old private inputs is replaced by an OR of itself with the corresponding joining rail. Two gates realize that substitution. Pinning the two introduced copies to zero, each while essential, recovers the old function and proves the converse bound.

Exact twin overhead does not oblige the two selectors to share a gate or to occur on nested paths. For the increasing six-input function $p\lor a\lor(b\land c)\lor(d\land e)$, a minimum circuit computes $p\lor(b\land c)$ and $a\lor(d\land e)$ separately and ORs the results. The five-gate support bound is attained. Merging $p,a$ gives a five-input function with a four-gate optimum. The twin overhead is exactly one despite the incomparable direct gates. This example tests the generic claim about twins. The stronger question for ladder cofactors remains open.

The seventh gate in general remains open. For the six-rung numerical replay in the supplied round-seven checker, private zero-cofactor lower guarantees are 36 in the outer two columns at each end and 35 in the central two columns. The equality assumption would allow 35 for the rigid outer privates.
