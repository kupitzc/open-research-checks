# The 13-input ladder cover function needs exactly 16 gates

The six-vertex ladder from the connected-piece sweep has six independent exterior-OR inputs and seven independent internal-edge inputs. Its output is 1 when all six vertices are covered. In the basis of binary AND, binary OR and counted unary NOT, with unrestricted sharing, constants and projections, its exact minimum is **16 gates**.

## Terminals and upper bound

Inputs 0–5 represent the exterior OR at each vertex. Inputs 6–12 represent edges 01, 02, 03, 14, 15, 24, 35 in that order. Each vertex is covered when its exterior input or an incident internal edge is 1. This convention treats each exterior OR as a given wire. It excludes the external gates that compute these signals and any shared gates in the surrounding cube circuit.

Pair vertices along edges 01, 24 and 35. If the shared edge of a pair is e and its endpoints' other coverage conditions are A and B, the pair condition is e OR (A AND B). The middle pair takes six gates, each end pair takes four, and two ANDs join the three results. The explicit 16-gate circuit in `ladder16.json` agrees with direct incidence evaluation on all 8,192 terminal assignments, 4,541 of which cover every vertex.

## Lower bound

Let B(f) count only binary gates and grant all wire and output complements for free. The round-two rules yield B(f) ≥ 15. Here is the argument used in this replay. For a positive CNF reduce the clauses by removing supersets. Its essential variables are exactly the union of the remaining clauses. In a circuit depending on n of them, connectivity requires at least n−1 binary gates. At equality the output cone is a read-once tree. Pushing complements to its leaves leaves all essential literals positive for a monotone function. The graph joining variables that occur together in a minimal clause of a positive read-once formula grows by disjoint union at AND and graph join at OR. An induced four-vertex path, whose graph and complement are both connected, is impossible in this construction. Such a path raises the bound to n.

For any essential input x with n≥2, either restriction simplifies at least one binary gate. For n≥3, at least one restriction simplifies two: if x feeds two gates both simplify, and otherwise its sole consumer can be made constant, simplifying a successor. If the constant gate was the output, the whole function collapses and the original circuit had at least two gates. The checker applies these rules recursively on both cofactors. It obtains 15 even in the stronger free-complement model.

## Checking all four first-gate polarities

The stronger first-gate argument gives **16 binary gates even when every complement is free**. In that model any first gate, up to its output polarity, can be written as the AND of two input literals. Let the underlying projections be x and y. Each has a controlling value, denoted cₓ and cᵧ, that makes its literal false. The four polarity choices permit all four pairs of controlling values. Work in a minimum circuit after simplifying constants, duplicated operands and unused gates. The first gate g uses distinct essential projections.

- If x remains essential after fixing y=cᵧ, at least one other direct consumer reads x. Otherwise the constant g would cut every path from x to the output. Write m=2 when this dependence persists and m=1 otherwise. Either value of x simplifies at least m gates.
- Fix x=cₓ. The first gate becomes constant. For m=1 a successor of g also simplifies; g cannot be the output while three or more inputs are essential. For m=2 we need three deletions. If x has at least three direct consumers they all simplify. If x has exactly two, call them g and h. A consumer of g other than h supplies the third. In the remaining case h uses both x and g. Fixing x=cₓ then fixes both inputs of h, so h too becomes constant. Since h depends only on x and y, it cannot be the output. Its live successor is a third gate that simplifies. This argument allows arbitrary edge polarities and fan-out.
- Interchanging x and y gives the companion restrictions. If a cofactor requires k gates and that restriction guarantees d deletions for this choice of first gate, the original circuit needs at least k+d under that assumption. The verifier proves a target only if one successful restriction exists for *every* possible first gate; then it applies the same logic recursively. Each restriction removes an essential variable. The initial free-complement rule supplies the terminal bounds.

The 78 pairs times four polarities give **312 initial cases**. All close at target 16. In the deterministic replay, 242 cases use a three-gate deletion, 64 use two and six use one. No paid NOT is needed for the matching 16-gate construction. The simpler positive-gate pass, also included in the replay, closes its 156 first gates. The result is exact for this core. A lower bound on the complete cube must also account for gates shared outside the core.

## Reproduce

Run from the directory containing these files, using Python 3.10 or later and its standard library.

```sh
python -B check_ladder.py
python -B check_phased.py
python -B stress_ladder.py
```

The first command replays the preliminary bounds from the ladder incidence definition and checks the saved circuit. The second verifies all 312 signed first-gate cases, using 10,750 distinct function/threshold states. The third explicitly enumerates small circuits with unrestricted wire reuse and checks that no realized optimum is excluded. The positive run through five gates attained 162 monotone functions of four projections, including 144 with at least three essential inputs and 444 realized first-gate/function pairs for those functions. The free-complement runs covered 115 complement classes on three variables through four gates and 627 on four variables through three gates. Together they checked 5,904 realized first-gate/branch combinations. The negative control (x AND y) OR z illustrates the extra fan-out condition: fixing x=0 can eliminate only two gates. These finite checks supplement the general proof.

The counted result was replayed with CPython 3.13.1. The netlist SHA-256 (UTF-8, LF) is `a406df590e3361ac4f44ee1349067bbc4caad707c037236159e7018b20c55d0a`.
