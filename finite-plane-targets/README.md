# Targets of (q+1)-point sets in small affine planes

In the affine plane AG(2, q), take a set S of q + 1 points. A **target** of S is a point outside S such that every one of the q + 1 lines through it meets S. Since those lines partition the other points, each then meets S exactly once. In finite geometry such a point is a nucleus of S. This directory counts targets exhaustively for q = 3, 5 and 7.

The question comes from OpenGoat Note 11, *How six rows force a seventh* (https://opengoat.com/papers/note-11), which counts targets in AG(2, 5) and leaves the odd order q = 7 open.

## Result

**In AG(2, 7), no 8-point set has exactly 5 targets.** The full distribution, where N_t counts the 8-point sets with exactly t targets:

| t | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| N_t | 378,188,370 | 64,308,384 | 7,803,936 | 329,280 | 345,744 | 0 | 2,352 |

The counts sum to C(49, 8) = 450,978,066. Exactly q − 2 targets is impossible at q = 3, 5 and 7 and possible at q = 4 (from Note 11's table). Whether it is impossible for every odd q is open here; we have not found it in the literature. The maximum of q − 1 targets is the theorem of Blokhuis and Wilbrink on nuclei of (q + 1)-sets.

## Two independent checks

Both use that AGL(2, q) is 2-transitive on points.

1. `brute_fixed_pair.py q` (Python 3.9+, NumPy) enumerates every (q + 1)-set containing (0, 0) and (1, 0): C(47, 6) = 10,737,573 sets at q = 7, about 15 seconds. A point is a target exactly when the one-hot directions from it to the points of S OR to all ones. Every (q + 1)-set is equivalent to one containing these two points, and the number containing a given pair is the same for every pair, so each count scales by C(q², 2) / C(q + 1, 2): 42 at q = 7 and 20 at q = 5.
2. `targets.py exists q t` (Python 3.9+, standard library) fixes (0, 0) and (1, 0) as targets, enumerates every choice of t − 2 further required targets (16,215 choices at q = 7, t = 5), and finds every set meeting each line through each required target exactly once by exact cover. All 120 solutions at q = 7, t = 5 have 6 targets. `targets.py brute q` gives the full distribution directly for q ≤ 5.

Controls: at q = 5 both scripts reproduce Note 11's distribution N_0 to N_4 = 103,500, 52,000, 18,000, 0, 3,600, whose weighted sum is the 102,400 that OpenGoat proves in Lean. At q = 3 they give 54 and 72.

```sh
python targets.py brute 5
python targets.py exists 7 5
python brute_fixed_pair.py 7
```

## Scope and credit

Finite computation on the stated planes only; no Lean proof and no all-orders claim. The model and the q = 5 counts are OpenGoat's. The q = 7 computation was written and run by Claude (Anthropic) for Colin N. Kupitz on 14 December 2026. Both checks were written by the same author, so an independent replay by someone else is welcome.
