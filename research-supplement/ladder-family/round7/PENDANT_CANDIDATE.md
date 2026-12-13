# A pendant test for a hypothetical six-gate extension

Private working note, December 12, 2026. The short cofactor reduction below uses the established restriction bounds. The deductions about internal gates are candidate lemmas for independent review. All sizes here count binary AND/OR gates with free complemented wires and unrestricted fan-out.

Write A(k) for the optimum of the protected k-rung ladder. Write P(k) for its optimum after adjoining one new vertex to an end vertex by one new edge. Give the new vertex an independent exterior bit. Q(k) adjoins one such pendant to each vertex of the same end. With old end privates p,q, new joining rails a,b, new privates u,v and new rung r, Q(k) is the r=0 cofactor of the (k+1)-rung ladder.

## Exact cofactor identities

Pin u=1. The upper vertex of the added column is satisfied. Its joining rail a now occurs only at the old upper vertex, where it forms an OR pair with p. The terminal rung r occurs only at the new lower vertex, where it forms a second OR pair with v. Merging each pair gives precisely P(k). Each merger costs exactly one gate in reverse: an OR constructs the pair, and pinning one duplicate to 0 saves at least one gate while the other remains essential. Thus the u=1 cofactor costs P(k)+2. Similarly u=v=1 and r=1 each leave a function of cost A(k)+2.

Always P(k) is at least A(k)+2. In the one-pendant function, pin the new private to 1, leaving the old ladder with one duplicated exterior, at cost A(k)+1. The pinned private was essential. Conversely three new gates suffice: OR the new rail into the old private, OR it with the new private, and AND the results of the two coverage tests.

Assume A(k+1)=A(k)+6. The established tight zero and one cofactor bounds for a terminal private force u=1 to save exactly two gates. The cofactor identity therefore gives **P(k)=A(k)+2**. A universal P(k)≥A(k)+3 would rule out a six-gate step in this model. The finite core solver gave the matching lower/upper values P(1)…P(5)=5,12,19,26,33 and Q(1)…Q(5)=7,14,21,28,35. Thus the observed increments over A(k) are respectively three and five.

## Candidate structural consequence

Under the same equality, the established single-private argument gives each terminal private a sole direct head G_u=u OR B_u with one successor H_u that passes its other operand when G_u=1. Up to phases H_u=G_u AND J_u. B_u and J_u are independent of u: any path from u goes through G_u, and the only edge out of G_u goes to H_u. Repeated or complementary operands at H_u would give a redundant gate. The mixed-polarity argument excludes H_u=G_v and its converse.

Suppose the two privates on this terminal rung have a common successor H. Both private heads pass there at 1, hence H=G_u AND G_v up to phase. Pinning u=v=1 leaves exact cost A(k)+2, permitting four deletions. G_u,G_v,H and a successor disappear. There can be only one such successor, and it must pass its other operand, since another deletion would leave too few gates. The resulting minimum circuit cannot use the now-irrelevant input r: pinning it would eliminate one further gate. Thus all original direct uses of r were in G_u or G_v. The passing input of the fourth gate would otherwise survive. Pinning either private to one alone leaves r essential at the opposite vertex, so each head uses r. When r=0 both privates remain essential, so both heads use positive r. Now (u OR r) AND (v OR r) reduces from three gates to two. This contradicts minimality and excludes the shared successor for this pair under equality.

For distinct successors, first pin u=1. Exactly G_u and H_u disappear; H_u passes its other operand. Pin v=1 next. G_v,H_v account for the remaining two deletions. The end function again has exact size A(k)+2 and is independent of r. Thus in the intermediate circuit all uses of still-essential r enter G_v. Swapping u,v gives the converse. In the original graph either r entered G_v directly, or H_u fed G_v with r as its passing operand. Neither head using r directly would create a directed cycle. If only G_u used r directly, H_u would combine (u OR ±r) with ±r. For every choice of phases the pair costs at most one gate, contradicting minimality because G_u has no other use. Hence both heads must be the ORs of their private and positive r. No further direct use of r can survive the joint pin or enter a passing operand without the same absorption. Pinning r=0 would now delete two gates and leave Q(k)≤A(k)+4. A lower bound Q(k)≥A(k)+4 follows by pinning one joining rail to 0, its terminal private to 1, and applying P(k)≥A(k)+2. This distinct-successor deduction still requires independent review.

## Controls and remaining gap

In the certified optimal seven-rung circuit, two terminal private heads really do share a successor. Gates 33 and 34 OR inputs (0,21) and (1,22), gate 35 ANDs their outputs, and gate 36 ORs that result with rung 14. The actual extension costs seven. Its shared successor disproves an unconditional separation claim.

A connected protected three-vertex path costs five gates. Adding a pendant at a path end gives the four-vertex path, which costs seven. This is P(1) followed by Q(1), so both values are exact. Essentiality of the joining rail and its duplicated role after the private pin coexist with a two-gate pendant extension. The three-vertex path has an unmatched vertex. Every full ladder has a perfect rung matching. A proof of P(k)≥A(k)+3 for ladders needs an additional ladder-specific argument. Neither the finite table nor the candidate wiring consequences establish that inequality.

A stronger control retains complete squares near the attachment. Delete the upper-left vertex and its incident edges from a protected 2-by-k ladder. Retain a private at every remaining vertex. Attach one new vertex to the right-end corner of the larger bipartition class (bottom for k=3,5, top for k=4). The core solver in lower.js returns matching lower and upper costs:

| k | Original | With pendant | Original (edge, private masks) | With pendant |
|---|---:|---:|---|---|
| 3 | 12 | 14 | (230, 62) | (742, 190) |
| 4 | 19 | 21 | (1998, 254) | (4046, 510) |
| 5 | 26 | 28 | (16286, 1022) | (49054, 3070) |

Replay a row with a fresh `new Ladder(k+1)` instance in `lower.js`, evaluating `.bound(edgeMask, privateMask, true)` for each mask pair. At k=5 there are four consecutive complete columns adjacent to the added vertex. Their local incidence still permits a two-gate pendant extension because of the graph beyond them. This is a control for any proof based only on end geometry.
