# What a saving at a doubled length would mean

Fix a gate basis and let S(k) be the minimum for a two-by-k ladder with an independent exterior input at each vertex. The rung-pair circuit uses 7k−5 gates. Define its excess over the optimum by D(k)=7k−5−S(k). Joining ladders of lengths a and b uses four endpoint ORs and one final AND. Thus D(a+b)≥D(a)+D(b). The one-rung extension also gives D(k+1)≥D(k).

## Checkable consequences

1. Let J(k)=2S(k)+5−S(2k). This measures gates saved against joining two optimal k-rung circuits. It is nonnegative. Substitution gives D(2k)=2D(k)+J(k). With D(1)=0, dividing by the doubled length and iterating gives D(2^d)/2^d = Σ J(2^i)/2^(i+1), summed over i=0,…,d−1. Every term is nonnegative. The three-plus-three join has J(3)=0 by the exact values 16 and 37.
2. A verified lower bound S(N)≥7N−5−b limits D(N) to b. Repeating a hypothetical one-gate saving at j gives D(N)≥⌊N/j⌋ by concatenation and monotonicity. Therefore D(j)=0 for every j≤⌊N/(b+1)⌋. In particular, equality at N establishes the formula at *every* smaller width. An eight-rung 51-gate lower bound would certify seven rungs at 44 as well.
3. The two-rung lower increment of 13 bounds D(k+2)−D(k) by one. Savings cannot first appear at consecutive additions. It also bounds the limit of the increasing dyadic ratios above by 1/2. A positive saving at any fixed width j forces the limiting ratio to be at least 1/j. Proving that the limit is zero would therefore settle the entire family.

## A test of what the scalar inequalities can settle

For any m≥7, the hypothetical size sequence T(k)=7k−5−⌊k/m⌋ agrees with all six published finite values. Its one-step increments are six or seven, its two-step increments are at least thirteen, and it satisfies the concatenation upper bound because floor is superadditive. This example is an integer sequence, not a Boolean construction. It demonstrates that the known numerical inequalities can accommodate a first saving at any chosen m≥7. Progress on the general question requires additional information about an actual circuit or its restrictions.

## A smaller question about the extra gate

Attach a single vertex and a single edge to an end of the ladder, with a private selector for the new vertex. Write P(k) for its optimum. Three gates suffice to update the old endpoint, check the new one and combine the two outputs. Turning off the joining edge leaves the old ladder conjoined with the new private input. This gives P(k)≥S(k)+2. Hence P(k) is S(k)+2 or S(k)+3.

In the completed added rung, turn the upper new private input on. Its rail becomes a duplicate of the old top private, and its rung becomes a duplicate of the new bottom private. Each duplicate pair costs one OR, with equality because pinning the duplicate to zero removes an essential input while restoring the unsplit version. This cofactor therefore costs exactly P(k)+2. Turning the upper new private off leaves a function costing at least S(k)+5 by the fixed restriction tree. If the pendant costs three, both settings therefore leave at least S(k)+5 gates. At least one setting deletes two gates. That forces the completed rung to cost seven. In particular, finding a six-gate rung requires finding a two-gate pendant on a protected ladder. It remains possible that a two-gate pendant, were one found, would complete to a seven-gate rung.

`python check_pendant.py` checks both identities and the zero tree for every assignment to the local terminal bits and incoming prefix. `python pendant_window.py` searches one through four old local columns up to renaming of all local wires. The best recovered pendant lower increment was two in each case (34, 151, 354 and 647 visited states).

`node pendant_graphs.cjs` compares signed lower bounds to constructive matching upper bounds for connected simple labeled graphs on two through six vertices. Every vertex has its own private input, and the initial graph and pendant extension both have maximum degree at most three. Of 30,014 eligible graph/attachment choices, 24,770 started with a perfect matching. Every one of those 24,770 cost exactly three extra gates. Other graphs included both two- and three-gate increments. These are labeled cases with symmetries, and the sample ends at six base vertices. A proof for all widths requires more.

## Distinct attachment cases

A second enumeration used exact graph isomorphism, marking the attachment vertex and permitting unrestricted relabeling elsewhere. Growing by one non-cut vertex enumerated every eligible connected graph up to eight base vertices. On two, four, six and eight vertices the counts of distinct rooted cases with a perfect matching were 1, 6, 48 and 461. Both bounds met with a three-gate pendant increment in all 516. Several rooted graphs without a perfect matching admitted a two-gate attachment. Run `node pendant_orbits.cjs 8`.

We then tried to insert the two neutral gates at every permitted position in the saved width-three, six and eight DAGs. All 182,088 histories failed at all four corners. Five explicit assignments per width suffice to reject every candidate. The unmatched end of a three-vertex path admits a verified positive control. A competing old optimal circuit might have different wiring. See the [experiment and replay](insertion/RESULTS.md) and the [near-ladder counterexamples](PENDANT_CANDIDATE.md).

## Relevant parallel work

Orchard Math documents a contemporary exact-synthesis project on five- and six-input truth-table benchmarks using gate elimination, SAT refutations and Lean verification. This gives a relevant implementation comparison and a possible route for formalizing an independent checker. Its listed benchmark takes a truth table as the instance. The present note treats a structurally defined ladder with supplied dangling edges. We found no statement of the ladder values in that report. The [earlier review](../round5/PRIOR_ART.md) records the established edge-cover and gate-elimination references. Priority remains open. [Orchard Math, §§2–4](https://math.orchardai.ai/research/hard-swarming-p-vs-np/)
