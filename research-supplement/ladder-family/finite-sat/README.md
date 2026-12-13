# P versus NP · R34 replication checks

**Colin N. Kupitz · December 12, 2026**

Colin proposed investigating how information loss relates to SAT. Mira (ChatGPT) wrote this companion code. The tests examine specific constructions and failed shortcuts. They supply no general SAT algorithm, asymptotic lower bound or independent certification.

## Reproduce

Unzip this package. From its directory, use Python 3.9 or newer with assertions on. No extra packages or network access are needed.

```sh
python3 checks.py
```

The script checks the formulas and prints JSON. A successful run ends with exit status zero. The script checks its output against the included results.json. Any failed assertion exits with an error. To save a fresh copy, redirect output to a *different* filename. SHA256SUMS lists the hashes of the four files in the kit.

For the additional clause-for-clause comparison, download the [R30 code archive](https://kupitzc.github.io/blog/measurement-and-choice/kupitz-replication.zip) into the same directory, keep it zipped and run

```sh
python3 checks.py --r30 kupitz-replication.zip
```

That option reads the four DIMACS files only. It never runs code from the other archive. The R30 archive used here had SHA-256 `d03db43936d59952b3e868785748018497411651ee50698ce72f7ea8b8fb8ce4`. For the canonical fingerprints in results.json, sort literals by variable index within a clause, order clauses by lexicographic order of their signed integer triples, write each as three signed integers followed by 0, single spaces and LF, and hash without a header.

## What to inspect

### 1. Check every reading

See [R30, Table 2](https://kupitzc.github.io/blog/e20-violation-counts.html) and the functions build and table_two. A clause forbids the one setting on which all its literals are false. For each of four regenerated ten-variable formulas the program directly evaluates all 1,024 assignments. The first two variables select a cost in the order 00, 01, 10, 11. The other eight can be anything.

| Instance | Clauses | Costs | Solutions | Signed counts at the two selectors |
|---|---:|---|---:|---|
| F63 | 244 | 0, 29, 29, 64 | 256 | −128, −128 |
| G63 | 244 | 63, 29, 29, 1 | 0 | 124, 124 |
| F64 | 240 | 0, 28, 28, 64 | 256 | −128, −128 |
| G64 | 240 | 64, 28, 28, 0 | 256 | 128, 128 |

Reduce each cost modulo the number in its label. Every reading in each pair agrees, even though the first pair differs on existence and the second pair has disjoint solution sets. In the original labeling, the single clause (x1 OR x3 OR x4) occurs in both G formulas and neither F formula. An explicit reader can simply scan for that clause when promised one of a known pair. A person who only observes residues cannot perform that scan.

### 2. Change variable names, signs and clause order

For variable i, d_i counts positive occurrences minus negative occurrences. Set a variable to 1 when d_i is positive and 0 otherwise. Verify the resulting assignment. The two scans and initialization cost O(n + m) word operations for n indexed variables and m three-literal clauses. This concerns the candidate rule, not the exhaustive reference tests.

Write k = n − 2 and H = k². Each selector appears in four rows per private triple and two per ordinary shared triple. The sum 4·choose(k,2) + 2k equals 2H. A reserved shared triple replaces a single constraint on the two selectors with an OR cost. Its net signed count per selector is −2. For F this leaves −2H. For G at q = H − 1 it changes +2H to +2H − 4. The other variables have zero bias because each auxiliary bit occurs with both signs equally often.

The construction uses k ≥ 2. At q = H, F needs selector bits 00 and G needs 11. At q = H − 1 the reserved constraint forces both to zero in any solution. This works for F. For G it incurs H − 1 violations on the remaining scopes, ruling out every assignment. The majority candidate 11 incurs just the reserved violation. A variable complement reverses the sign of its bias and a permutation carries the bias along. Arbitrary choices for the balanced variables leave these costs unchanged. At q = H even the original F/G label can be lost by complementing both selectors.

The seeded checks use 64 shuffles per formula at n = 10 and eight per formula at each of n = 18, 34 and 66. They change signs and names and shuffle clauses. Of 352 transformed cases, 264 yielded verified witnesses and 88 yielded cost one on formulas already known to be unsatisfiable. The larger cases exercise the candidate rule only. They do not enumerate the cube. This family continues to use two selectors as it grows.

The function majority_failure gives a satisfiable formula whose majority candidate also has cost one. The first four clauses force x1 = 1 and the other five can all be satisfied by x4 = 1. Majority picks x1 = 0. A failed candidate alone never licenses a general UNSAT verdict.

### 3. Hide the signed counts

The last control uses the standard Tseitin parity construction on two small connected cubic graphs. Bits live on edges. Each vertex requires the XOR of its three incident bits to equal its charge. Forbid the four wrong-parity rows to write one check as four three-literal clauses. The SAT case sets every charge to zero. The UNSAT case flips the first charge.

The program compares signed one- and two-variable occurrence counts on each scope. It then directly evaluates the CNFs on all assignments and computes exact uniform raw moments of the number of violated clauses. Each failed parity check contributes exactly one violation.

| Graph | Variables | Clauses | SAT solutions | UNSAT solutions | First unequal moment | SAT minus UNSAT at that order |
|---|---:|---:|---:|---:|---:|---:|
| K4 | 6 | 16 | 8 | 0 | 4 | 3 |
| K3,3 | 9 | 24 | 16 | 0 | 6 | 45/2 |

In results.json the SAT array comes first. Histogram indices and moment orders begin at zero. Identical local counts and several identical moments coexist with a cheap global check. Any one forbidden row on a scope reveals the opposite of its charge by parity. XOR all charges. A 1 contradicts the fact that every edge occurs twice. For all-zero charges the all-zero assignment works. More generally on a connected graph, set all edges outside a spanning tree to zero and process the leaves toward a root, choosing each parent edge to satisfy its child. Even total charge makes the root consistent.

The examples test particular summaries against an explicit-input algorithm. Neither a long sequence of matching moments nor the failure of a heuristic implies that every polynomial-time algorithm fails.

## Local tables

Run `python3 balance.py` to enumerate all 256 Boolean tables on three distinct inputs. The bit at index 4a + 2b + c marks forbidden row (a,b,c). The pair-flat tables have masks 0, 105, 150 and 255. The same script verifies the NAE split on every four-bit input. These are checks of the small local steps. The reductions and the general parity argument are in the paper.
