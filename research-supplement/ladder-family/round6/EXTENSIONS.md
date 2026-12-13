# What an extra rung costs

Let F(k) denote the protected ladder cover function with one private input per vertex, and S(k) its minimum circuit size. Fix one gate model throughout each argument. The results below apply both with free wire complements and with counted unary NOTs. The unchanged prefix may share wires anywhere in the circuit.

## The restriction rule

Pinning an essential input of a circuit with at least two essential inputs removes at least one gate. With at least three essential inputs, **one of its two settings removes at least two gates**. If the input has two consumers, both simplify. With one binary consumer, the setting that forces the gate constant also simplifies a successor. If the gate is the output, the resulting constant circuit drops the other gates. A unary NOT consumer becomes constant at either setting and likewise simplifies a successor. Free wire complements only change which input setting is controlling.

Thus a specified pin costs at least one gate. If *both* resulting functions are known to need at least L gates, some pin costs at least two, proving L+2 for the parent. This accounts for sharing without having to identify a disjoint piece of the original circuit.

## One added rung costs at least six

Name the old end's two private bits p and q, its rung z, and its incoming rails A and B. For a one-rung ladder set A=B=0. Write a,b for the joining rails and u,v,r for the two private bits and rung of the new column.

Pin a=0, q=0, v=0 in that order. Each is essential when pinned. The old coverage test now uses b in place of its missing private q. The two new vertices contribute the factor (u OR r) AND (b OR r). In either cofactor of u, r is essential and setting r=1 recovers exactly F(k). Both cofactors therefore cost at least S(k)+1. One setting of u deletes two gates. Adding back the three initial pins gives **S(k+1) ≥ S(k)+6**.

## Two added rungs cost at least thirteen

Keep the old end and append a middle and a right column. Denote their rungs by m and r. Let a,b be the upper and lower rails joining the old end to the middle, and c,d the corresponding rails from the middle to the right.

Set five private bits to 0, in this order: both old-end bits, both middle bits, then the right upper bit. Each pin removes at least one gate. The old end now uses a and b as its private inputs. Write u for the right lower private bit. In addition to the old ladder on these replacement inputs, the remaining test requires

~~~text
(a OR m OR c) AND (b OR m OR d) AND (c OR r) AND (u OR d OR r).
~~~

Use the two-deletion rule on u. If u=0 take X=c and Y=d. If u=1 take X=d and Y=c. In each case apply the same rule to X. Both X branches admit the following reductions.

| X setting | Next specified pin | Next two-deletion split | Last specified pin in either branch |
| --- | --- | --- | --- |
| 0 | r=1 | Y | m=1 |
| 1 | m=0 | r | Y=1 |

At every leaf the four extra clauses are satisfied and the old F(k) remains. Thus each X cofactor costs at least S(k)+4. Splitting X gives S(k)+6 in both u cofactors. Splitting u gives S(k)+8. The first five pins then give **S(k+2) ≥ S(k)+13**, for every k ≥ 1.

The [fixed-tree checker](check_extensions.py) tests essentiality before every pin and verifies each leaf for every combination of incoming A,B and local bits. It checks essentiality even at A=B=0, where all earlier vertices can be covered by their private bits. Leaf equality for arbitrary A,B preserves their dependence on the prefix. The certificate checks a fixed local truth table once and applies to every length. Pinky separately checked all eight leaves of the two-rung tree on complete ladders with starting lengths one and two.

## Doubling and the missing seventh gate

Join optimal circuits on j and k rungs. Add the two new rail selectors to the private input at each of their four endpoints with four ORs, and join the two outputs with one AND. This proves **S(j+k) ≤ S(j)+S(k)+5**. Taking j=1 gives the seven-gate one-step upper bound. Taking j=k doubles the length.

Define the saving D(k)=7k−5−S(k). The construction above gives **D(j+k) ≥ D(j)+D(k)**, and D(k) ≥ 0. If a j-rung gadget saves one gate, a ladder of length n can contain ⌊n/j⌋ copies. Each copy contributes its saving. In particular D(2ᵈ) ≥ ⌊2ᵈ/j⌋. Hence a proof that D(2ᵈ)/2ᵈ tends to zero would settle the *entire* family: a single finite saving contradicts that limit. Five exact small cases alone do not establish it.

One additional rung introduces five independent Boolean coordinates, multiplying the number of settings by 32. At doubling depth d the ladder has k=2ᵈ rungs, 5·2ᵈ−2 independent inputs and 2^(5·2ᵈ−2) input settings. The gluing calculation explains why organizing the question by powers of two can help. The change of coordinates itself gives no stronger circuit lower bound.

## Where the induction still loses a gate

The fixed local argument gives six on one rung and thirteen on two. Two consecutive one-rung extensions cannot both cost six. A cumulative saving, once present, persists. A different candidate induction prices a protected graph by its number of vertices plus twice its edges minus one and minus its maximum matching size. Pinky found a cofactor of the 2×6 ladder, obtained by removing a corner, where the two-private first-gate case is one deletion short using the proposed degree and matching steps. [Small obstruction check](family.py)

Two concrete next targets are an end-restriction argument that can always charge a seventh gate, or an asymptotic lower bound of seven gates per rung along the doubled lengths. If six rungs take 36, seven rungs must take exactly 43: the lower bound from five rungs is 30+13, and the upper bound from six is 36+7. Two copies of a 36-gate circuit would give twelve rungs in at most 77, two below the present 79-gate construction.
