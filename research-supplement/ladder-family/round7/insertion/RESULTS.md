# Two-gate pendant insertions on three fixed circuits

A new shared bit b can cover both the attachment corner and its new pendant. That pendant also has its own exterior v. Its coverage clause is b OR v. At each of the four corners, the saved paired-rung circuits of widths 3, 6 and 8 admit **zero** extensions in the enumerated family.

| Old circuit | Gates | Histories, both orders | Corner targets | Initial assignments | Assignments sufficient for every rejection |
|---|---:|---:|---:|---:|---:|
| Three-rung ladder | 16 | 11,544 | 4 | 432 | 5 |
| Six-rung ladder | 37 | 59,160 | 4 | 1,176 | 5 |
| Eight-rung ladder | 51 | 111,384 | 4 | 1,672 | 5 |
| Three-vertex path control | 5 | 1,344 | 2 | 80 | 4 |

Both insertion orders are tested. An insertion can target any currently used input or gate output, including the first insertion's raw input or gate output on the second pass. Any nonempty subset of outgoing pin occurrences is eligible, including the final output pin. Signs on rewritten occurrences are preserved. With b=0 as the neutral value the choices are w OR b and w AND NOT b. With v=1 they are w AND v and w OR NOT v. The two commutative input orders denote the same gate. The counts enumerate insertion histories; several histories may implement the same function.

The 182,088 ladder histories give 728,352 comparisons with corner targets. On each width the same five explicit assignments reject every incorrect candidate at every corner. Their integer masks are in `results.json`. The original input bits occupy the low positions, followed by b and v. The compact replay enumerates the full history family again using only those five assignments per ladder.

On the three-vertex path with its right edge matched, the previously unmatched end vertex has an exposed clause w. Replacing it by b OR (v AND w) adds precisely two gates and computes the desired path on four vertices. Each order found one history for this function, and a reduced ordered Boolean decision diagram confirmed equality across all 128 assignments. The opposite, matched endpoint yielded zero on that particular oriented circuit.

The exhaustive exclusion applies to neutral lifts of these three concrete DAGs. Even if successive restrictions of a hypothetical cheap extension each remove exactly one gate, there is no guarantee that the resulting optimal old DAG equals the saved paired-rung wiring. A general exclusion would have to control all relevant optimal DAGs or justify a representative that covers them.

Run with Python 3.10 or later and the three saved JSON netlists in width order:

```sh
python -B check.py ladder2x3.json ladder2x6.json ladder2x8.json
python -B check.py ladder2x3.json ladder2x6.json ladder2x8.json --witnesses results.json
```

The checker records the input netlist SHA-256 hashes. The first run derives finite counterexamples and checks surviving candidates by canonical decision diagrams. The second uses the saved counterexamples. Timings are host dependent.
