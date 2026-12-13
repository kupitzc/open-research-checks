# The four-cube needs at least 45 counted gates

The 32 inputs select the possible signed clauses on three distinct variables out of four. Each clause is false on the two endpoints of one edge of the four-cube. Thus COVER, the negation of SAT, is the positive CNF with one incidence clause per vertex. Its value is one exactly when the selected edges cover all 16 vertices. The counted basis has fan-in-two AND and OR and unary NOT, each costing one, with free constants, wires and arbitrary fan-out. Input signs use the ordinary selector encoding.

Write B for the minimum binary cost with free complemented wires, literals and output. For every edge x the certificate proves

| Function | Binary lower bound with free signs |
| --- | ---: |
| COVER at x=0 | 41 |
| COVER at x=1 | 40 |
| COVER | 43 |

## How the replay proves the table

Run `python -B verify45.py` with `verify44.py` and `certificate45.json` alongside the script. It uses only the Python standard library. The definitive certificate SHA-256 is `4d1fcc05413f9d771a4882cd416fdd40ff16cbe996946d019d6d1cc6a08d87dd`.

The verifier builds COVER by testing the signed clauses directly on the 16 assignments. Its cofactors are inclusion-minimal positive CNFs. Their variables are all essential. With n essential inputs, a connected circuit requires at least n−1 binary gates. Equality forces a read-once tree. Push signs to its leaves. For a positive function every essential leaf must then occur positively. The graph joining two variables that share a prime CNF clause is a cograph for such trees: AND takes disjoint unions and OR takes complete joins. An induced four-vertex path therefore raises the bound to n.

A restriction of an essential input removes at least one binary gate for n≥2. For n≥3 at least one of its two settings removes at least two gates. Two direct consumers are enough. If there is only one direct consumer, force it constant and simplify a successor, or simplify the whole circuit if its output is constant. Thus two children each certified at t−2 certify t. A single child certified at t−1 also suffices.

For a stronger rule, select a first binary gate g with raw inputs x,y and controlling values a,b for those inputs. Constants, repeated operands, inessential raw inputs and dead nodes can be removed in a minimum circuit. Put m=1 if x becomes inessential at y=b, and m=2 otherwise. In the latter case x must have another direct consumer, since g becomes constant. Either x restriction removes at least m gates. Fixing x=a removes at least m+1. For m=1, g is constant and has a live successor since n≥3. For m=2, three direct consumers suffice. If the only two direct consumers are g,h, a successor of g outside that pair is a third deletion. In the remaining case h reads both x and g, hence becomes constant. Its function depends only on x,y, so h has a live successor that also simplifies. The same rule applies with x,y interchanged. Free signs allow each of the four pairs (a,b).

The verifier checks the 384 coordinate permutations and bit flips and confirms transitivity of the 32 edges. The subgroup fixing selector 0 has six orbits on the other 31 edges. At selector 0 absent, there are 12 representative two-edge cofactors (six positions times two values). Every one has certified B≥38. The first-gate rule gives ≥41 in each of the 1,860 possible signed first-gate cases on the remaining 31 inputs. The separate selector-present tree proves B≥40. Applying the same rule to the 1,984 signed first-gate cases on 32 inputs proves B≥43. The replay checks 3,434 two-child nodes, 80 single-child nodes, 3,285 induced-path leaves and 162 leaves certified by the signed first-gate rule. Maximum stored tree depth is 18.

## Positive circuits for COVER need at least 44 binary gates

Take a minimum positive circuit and a first gate g on x,y. Either setting of y preserves the essentiality of x, as the verifier checks for all 32 inputs. Hence x has another direct consumer. We show that x=0 deletes at least three gates or x=1 deletes at least four. With the table, either conclusion gives at least 44 binary gates.

If x has at least three direct consumers, fixing it to zero simplifies all three. Otherwise its only direct consumers are g,h. Neither gate can be the output: g depends on just two inputs, and if h were the output its controlling x setting would make a whole x-cofactor constant. Also h cannot read g directly together with x, since idempotence or absorption replaces h with g or x. Thus each of g,h has a live successor outside the pair.

If either g or h is AND, fixing x=0 makes that gate constant, so a third gate simplifies in addition to both direct consumers. The remaining case has g=x OR y and h=x OR z. Setting x=1 forces both gates constant. If they have at least two distinct immediate successors, those successors also simplify, giving four deletions. If they have only one distinct successor k, then both feed k and have no other users. Replace this three-gate subcircuit by two gates using

    (x OR y) AND (x OR z) = x OR (y AND z)
    (x OR y) OR  (x OR z) = x OR (y OR z).

This contradicts minimality. The replacement is acyclic: z cannot descend from g or h through their only successor k, which itself consumes h.

## From one NOT to the counted result

SAT is one at the empty selector mask and zero at the full mask, so it requires a NOT. Two or more NOTs together with the free-sign binary bound already cost at least 45. For a single NOT, let H(x) be its positive input circuit and replace its output in the rest of the circuit by a fresh terminal t. This gives a positive function G(x,t) with SAT(x)=G(x,¬H(x)). H must be nonconstant or SAT would be monotone increasing. Thus H(0)=0 and H(1)=1. The two endpoints give G(0,1)=1 and G(1,0)=0. Monotonicity forces G(x,1)=1 and G(x,0)=0 everywhere. Therefore SAT=¬H and H computes COVER using only positive gates. Its at least 44 binary gates plus the one NOT give the same counted lower bound of 45.

The separate 56-gate witness leaves the exact minimum within [45,56]. This certificate excludes the proposed value 44.
