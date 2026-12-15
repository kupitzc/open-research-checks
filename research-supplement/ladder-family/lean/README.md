# Lean: ladder upper bound for every k

`LadderUpper.lean` proves, in core Lean 4 (no Mathlib), that for every k ≥ 1 the
2 × k protected ladder cover function F_k is computed by a monotone AND/OR
formula with exactly 7k − 5 binary gates.

Main theorem:

```lean
theorem upper_bound_all_k (k : Nat) (hk : 1 ≤ k) :
    ∃ φ : Formula LVar, size φ = 7 * k - 5 ∧ nots φ = 0 ∧ ∀ ν, eval ν φ = F k ν
```

- `F k ν` is the ladder cover function: every vertex (r, c), c < k, has its private
  bit on, or its rung on, or one of its rails on (5k − 2 inputs).
- `ladder k` is the explicit construction: per column, `rung ∨ (A ∧ B)`, where A and
  B are OR-chains of each endpoint's private bit and rails; then AND the k terms.
- `ladder_correct`, `ladder_size`, `ladder_monotone` are proved by induction for all k.
- Zero `sorry`. `#print axioms` gives only `propext`, `Classical.choice`, `Quot.sound`.

A formula is a circuit with fan-out 1, so this gives S(k) ≤ 7k − 5 in the
fan-in-2 AND/OR model with free complements for every k ≥ 1.

**Scope.** Upper bound only. The matching lower bound S(k) ≥ 7k − 5 is certified
for k = 1..9 by the gate-elimination certificates elsewhere in this folder; it is
not in Lean, and the all-k lower bound is open.

## Check

```
lean LadderUpper.lean     # Lean 4 v4.34.1, the toolchain in ../../../lean4-matrix-proofs
```

Expected output: one line,
`'LadderUpper.upper_bound_all_k' depends on axioms: [propext, Classical.choice, Quot.sound]`.
