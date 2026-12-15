/-
R30 Formalization: When Violation Counts Determine Satisfiability
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25167399.

What this file proves (with zero `sorry` and standard axioms only):
1. Combinatorial threshold identities (R30 §2):
   - Width-3 formula: H(n, 3) = 2 * C(n - 1, 2) - C(n - 2, 1) = (n - 2)^2 for all n >= 3.
   - General width identity: H(n, w) = 2 * E(n, w) + R(n, w) for 2 <= w <= n.
   - General regime bound: for 2 <= w <= n, H > 4 * R <-> 2 * n > 5 * w - 3;
     and for w >= 3 with 2 * n > 5 * w - 3, we have R(n, w) >= 2 (in fact >= 5).
   - Exact Table 2 parameters at n = 10, w = 3: D = 36, R = 8, E = 28, H = 64, T = 7.
2. Selector-level lower-bound obstruction of Theorem 1 for ALL 1 <= q < H (R30 §2.1):
   - Proves scope-budget feasibility (`allocA <= E`, `2*allocA + allocB = q`, `allocB + 1 <= R`)
     for every valid `(n, w, q)` with `3 <= w`, `5 * w - 3 < 2 * n`, `1 <= q < H n w`.
   - For the 2-selector violation-count model `(costF, costG)` (representing formulas whose
     remaining `n - 2` variables are unconstrained, so each selector cell carries `2^(n - 2)`
     assignments), proves pointwise mod-`q` agreement, identical 4-cell violation sum,
     satisfiability of `F` (`2^(n - 2)` solutions) vs. unsatisfiability of `G` (`0` solutions).
3. Selector-level search obstruction at `q = H` (R30 §2.1):
   - For `(costFH, costGH)`, proves pointwise mod-`H` agreement, exact histogram-swap bijection
     (`costFH x y = costGH (!y) (!x)`), identical 4-cell violation sum, and disjoint nonempty
     solution sets (`(false, false)` vs `(true, true)`, each representing `2^(n - 2)` assignments).
4. Exact Table 2 check at `n = 10, w = 3` (`q = 63` and `q = 64`), including clause-count
   formula `m = 8 * a + 2 * b + 6` (`244` for `q = 63`; `8 * E + 2 * R = 240` for `q = 64`, which
   needs no extra scope)
   and `2^8 = 256` solution-cell multiplicity.

Scope note: `costF/costG` formalize the exact 2-selector arithmetic count functions of R30 §2.1
rather than an explicit `n`-variable signed-clause CNF hypergraph; the upper side of Theorem 1
(`q >= H` identifiability), public-scope persistence, and Theorems 2–4 are not formalized here.
-/
import Mathlib.Data.Nat.Choose.Basic
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Zify

namespace R30ViolationCounts

/-- Scopes touching a given axis: `D = C(n - 1, w - 1)`. -/
def D (n w : ℕ) : ℕ := Nat.choose (n - 1) (w - 1)

/-- Scopes touching two given axes: `R = C(n - 2, w - 2)`. -/
def R (n w : ℕ) : ℕ := Nat.choose (n - 2) (w - 2)

/-- Scopes touching a specified axis alone: `E = D - R`. -/
def E (n w : ℕ) : ℕ := D n w - R n w

/-- Decision / histogram threshold: `H = 2D - R`. -/
def H (n w : ℕ) : ℕ := 2 * D n w - R n w

/-- Scopes through two axes avoiding a third: `T = C(n - 3, w - 2)`. -/
def T (n w : ℕ) : ℕ := Nat.choose (n - 3) (w - 2)

/-- `R(n, w) <= D(n, w)` whenever `2 <= w <= n`. -/
theorem R_le_D {n w : ℕ} (hw : 2 ≤ w) (hn : w ≤ n) : R n w ≤ D n w := by
  unfold R D
  have h1 : n - 1 = (n - 2) + 1 := by omega
  have h2 : w - 1 = (w - 2) + 1 := by omega
  rw [h1, h2, Nat.choose_succ_succ]
  omega

/-- R30 §2 identity: `H(n, w) = 2 * E(n, w) + R(n, w)` whenever `2 <= w <= n`. -/
theorem H_eq_two_E_add_R {n w : ℕ} (hw : 2 ≤ w) (hn : w ≤ n) :
    H n w = 2 * E n w + R n w := by
  have hle := R_le_D hw hn
  unfold H E
  omega

/-- R30 §2.1: For width `w = 3` and any `n >= 3`, `H(n, 3) = (n - 2)^2`. -/
theorem H_width_three {n : ℕ} (hn : 3 ≤ n) : H n 3 = (n - 2) ^ 2 := by
  unfold H D R
  have h1 : n - 1 = (n - 2) + 1 := by omega
  rw [h1]
  have hC2 : Nat.choose ((n - 2) + 1) 2 = ((n - 2) + 1) * (n - 2) / 2 := by
    rw [Nat.choose_two_right]
    simp
  have hC1 : Nat.choose (n - 2) 1 = n - 2 := Nat.choose_one_right (n - 2)
  change 2 * Nat.choose ((n - 2) + 1) 2 - Nat.choose (n - 2) 1 = (n - 2) ^ 2
  rw [hC2, hC1]
  have heven : 2 ∣ ((n - 2) + 1) * (n - 2) := by
    rcases Nat.even_or_odd (n - 2) with ⟨k, hk⟩ | ⟨k, hk⟩
    · exact ⟨((n - 2) + 1) * k, by nlinarith⟩
    · exact ⟨(k + 1) * (n - 2), by nlinarith⟩
  have hmul : 2 * (((n - 2) + 1) * (n - 2) / 2) = ((n - 2) + 1) * (n - 2) :=
    Nat.mul_div_cancel' heven
  rw [hmul]
  have hge : n - 2 ≤ ((n - 2) + 1) * (n - 2) := by nlinarith
  zify [hge]
  ring

/-- Pascal absorption identity: `(w - 1) * D(n, w) = (n - 1) * R(n, w)` for `2 <= w <= n`. -/
theorem w_mul_D_eq_n_mul_R {n w : ℕ} (hw : 2 ≤ w) (hn : w ≤ n) :
    (w - 1) * D n w = (n - 1) * R n w := by
  unfold D R
  have h1 : n - 1 = (n - 2) + 1 := by omega
  have h2 : w - 1 = (w - 2) + 1 := by omega
  rw [h1, h2]
  have h := Nat.add_one_mul_choose_eq (n - 2) (w - 2)
  linarith

/-- R30 §2 condition: for `2 <= w <= n`, `H > 4 * R` iff `2 * n > 5 * w - 3` (i.e. `n > (5w - 3)/2`). -/
theorem H_gt_four_R_iff {n w : ℕ} (hw : 2 ≤ w) (hn : w ≤ n) :
    4 * R n w < H n w ↔ 5 * w - 3 < 2 * n := by
  have hRleD := R_le_D hw hn
  have hRpos : 0 < R n w := Nat.choose_pos (by omega)
  have hrel := w_mul_D_eq_n_mul_R hw hn
  have hH : H n w = 2 * D n w - R n w := rfl
  rw [hH]
  have hstep : 4 * R n w < 2 * D n w - R n w ↔ 5 * R n w < 2 * D n w := by omega
  rw [hstep]
  have hwpos : 0 < w - 1 := by omega
  have hmul_iff : 5 * R n w < 2 * D n w ↔ (w - 1) * (5 * R n w) < (w - 1) * (2 * D n w) :=
    (Nat.mul_lt_mul_left hwpos).symm
  rw [hmul_iff]
  have hlhs : (w - 1) * (5 * R n w) = (5 * (w - 1)) * R n w := by ring
  have hrhs : (w - 1) * (2 * D n w) = (2 * (n - 1)) * R n w := by
    calc (w - 1) * (2 * D n w) = 2 * ((w - 1) * D n w) := by ring
      _ = 2 * ((n - 1) * R n w) := by rw [hrel]
      _ = (2 * (n - 1)) * R n w := by ring
  rw [hlhs, hrhs, Nat.mul_lt_mul_right hRpos]
  omega

/-- In R30's regime (`w >= 3` and `2 * n > 5 * w - 3`), `R(n, w) >= 2` (in fact `>= 5`). -/
theorem two_le_R_in_regime {n w : ℕ} (hw : 3 ≤ w) (hreg : 5 * w - 3 < 2 * n) :
    2 ≤ R n w := by
  unfold R
  have ha : n - 2 = (n - 3) + 1 := by omega
  have hb : w - 2 = (w - 3) + 1 := by omega
  rw [ha, hb, Nat.choose_succ_succ]
  have hc1 : 1 ≤ Nat.choose (n - 3) (w - 3) := Nat.choose_pos (by omega)
  have hc2 : 1 ≤ Nat.choose (n - 3) (w - 3).succ := Nat.choose_pos (by omega)
  omega

/-- Exact R30 Table 2 parameters at `n = 10, w = 3`. -/
theorem params_n10_w3 :
    D 10 3 = 36 ∧ R 10 3 = 8 ∧ E 10 3 = 28 ∧ H 10 3 = 64 ∧ T 10 3 = 7 := by
  decide

/-! ### General Lower-Bound Construction of Theorem 1 (`1 <= q < H`) -/

/-- Scope allocation `a = min E (q / 2)` for the R30 §2.1 lower-bound construction. -/
def allocA (E_val q : ℕ) : ℕ := min E_val (q / 2)

/-- Shared-scope allocation `b = q - 2 * a`. -/
def allocB (E_val q : ℕ) : ℕ := q - 2 * allocA E_val q

/-- Feasibility of scope allocation for every `(n, w, q)` in R30's regime (`w >= 3`,
`5w - 3 < 2n`, `q < H n w`): `a <= E`, `2a + b = q`, and `b + 1 <= R`. -/
theorem alloc_feasible_in_regime {n w q : ℕ} (hw : 3 ≤ w) (hreg : 5 * w - 3 < 2 * n)
    (hq : q < H n w) :
    allocA (E n w) q ≤ E n w ∧
    2 * allocA (E n w) q + allocB (E n w) q = q ∧
    allocB (E n w) q + 1 ≤ R n w := by
  have hn : w ≤ n := by omega
  have hH := H_eq_two_E_add_R (by omega) hn
  have hR := two_le_R_in_regime hw hreg
  rw [hH] at hq
  unfold allocB allocA
  refine ⟨Nat.min_le_left _ _, ?_, ?_⟩
  · have : 2 * min (E n w) (q / 2) ≤ q := by omega
    omega
  · by_cases h : E n w ≤ q / 2
    · have hm : min (E n w) (q / 2) = E n w := Nat.min_eq_left h
      rw [hm]
      omega
    · have hm : min (E n w) (q / 2) = q / 2 := Nat.min_eq_right (by omega)
      rw [hm]
      omega

/-- Selector-level violation count of formula `F_q` on coordinates `(x, y)` (constant on the
other `n - 2` bits, so each `(x, y)` cell represents `2^(n - 2)` full assignments). -/
def costF (a b : ℕ) (x y : Bool) : ℕ :=
  (if x then a else 0) + (if y then a else 0) +
  (if x && y then b else 0) + (if x || y then 1 else 0)

/-- Selector-level violation count of formula `G_q` on coordinates `(x, y)`. -/
def costG (a b : ℕ) (x y : Bool) : ℕ :=
  (if x then 0 else a) + (if y then 0 else a) +
  (if (!x) && (!y) then b else 0) + (if x || y then 1 else 0)

/-- General Theorem 1 (selector-level decision obstruction below `H`):
Whenever `2a + b = q` with `q >= 1`, `F_q` and `G_q` agree modulo `q` on every selector setting,
have identical 4-cell violation sum, yet `F_q(false, false) = 0` while `G_q(x, y) > 0` everywhere. -/
theorem decision_obstruction_below_H {a b q : ℕ} (hq : 1 ≤ q) (hab : 2 * a + b = q) :
    (∀ x y : Bool, costF a b x y % q = costG a b x y % q) ∧
    (costF a b false false + costF a b false true + costF a b true false + costF a b true true =
     costG a b false false + costG a b false true + costG a b true false + costG a b true true) ∧
    (costF a b false false = 0) ∧
    (∀ x y : Bool, 0 < costG a b x y) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro x y
    cases x <;> cases y <;> simp [costF, costG]
    · rw [show a + a + b = q by omega, Nat.mod_self]
    · rw [show a + a + b + 1 = q + 1 by omega, Nat.add_mod_left]
  · simp [costF, costG]
    omega
  · simp [costF]
  · intro x y
    cases x <;> cases y <;> (simp [costG]; try omega)

/-- Selector-level violation counts at `q = H = 2E + R` (no extra `x ∨ y` scope). -/
def costFH (E_val R_val : ℕ) (x y : Bool) : ℕ :=
  (if x then E_val else 0) + (if y then E_val else 0) + (if x && y then R_val else 0)

def costGH (E_val R_val : ℕ) (x y : Bool) : ℕ :=
  (if x then 0 else E_val) + (if y then 0 else E_val) + (if (!x) && (!y) then R_val else 0)

/-- General Theorem 1 (selector-level search obstruction at `q = H`):
For any `E_val >= 1` and `R_val`, with `H_val = 2 * E_val + R_val`, `F_H` and `G_H` agree
pointwise modulo `H_val`, satisfy the exact histogram-swap bijection `costFH x y = costGH (!y) (!x)`,
have identical 4-cell violation sums, and have disjoint nonempty solution sets (`(false, false)`
vs `(true, true)`). -/
theorem search_obstruction_at_H {E_val R_val : ℕ} (hE : 1 ≤ E_val) :
    let H_val := 2 * E_val + R_val
    (∀ x y : Bool, costFH E_val R_val x y % H_val = costGH E_val R_val x y % H_val) ∧
    (∀ x y : Bool, costFH E_val R_val x y = costGH E_val R_val (!y) (!x)) ∧
    (costFH E_val R_val false false + costFH E_val R_val false true +
     costFH E_val R_val true false + costFH E_val R_val true true =
     costGH E_val R_val false false + costGH E_val R_val false true +
     costGH E_val R_val true false + costGH E_val R_val true true) ∧
    (costFH E_val R_val false false = 0 ∧ costGH E_val R_val true true = 0) ∧
    (∀ x y : Bool, ¬ (costFH E_val R_val x y = 0 ∧ costGH E_val R_val x y = 0)) := by
  intro H_val
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro x y
    cases x <;> cases y <;> simp [costFH, costGH, H_val]
    · rw [show E_val + E_val + R_val = 2 * E_val + R_val by omega, Nat.mod_self]
    · rw [show E_val + E_val + R_val = 2 * E_val + R_val by omega, Nat.mod_self]
  · intro x y
    cases x <;> cases y <;> simp [costFH, costGH]
  · simp [costFH, costGH]
    omega
  · simp [costFH, costGH]
  · intro x y ⟨h1, h2⟩
    cases x <;> cases y <;> simp [costFH, costGH] at h1 h2 <;> omega

/-- Exact verification of R30 Table 2 (`n = 10, w = 3`, `q = 63` and `q = 64`), linking
`allocA/allocB` directly to `E 10 3, R 10 3`, verifying the 4 selector costs, total width-3
clause counts (`4*a + 4*a + 2*b + 6 = 8*28 + 2*7 + 6 = 244`,
`4*E + 4*E + 2*R = 240`), and `2^8 = 256` assignments per selector cell. -/
theorem table2_exact :
    let a63 := allocA (E 10 3) 63
    let b63 := allocB (E 10 3) 63
    (a63 = 28 ∧ b63 = 7) ∧
    (4 * a63 + 4 * a63 + 2 * b63 + 6 = 244) ∧
    (4 * E 10 3 + 4 * E 10 3 + 2 * R 10 3 = 240) ∧
    (2 ^ (10 - 2) = 256) ∧
    (costF a63 b63 false false = 0 ∧ costF a63 b63 false true = 29 ∧
     costF a63 b63 true false = 29 ∧ costF a63 b63 true true = 64) ∧
    (costG a63 b63 false false = 63 ∧ costG a63 b63 false true = 29 ∧
     costG a63 b63 true false = 29 ∧ costG a63 b63 true true = 1) ∧
    (costFH (E 10 3) (R 10 3) false false = 0 ∧ costFH (E 10 3) (R 10 3) false true = 28 ∧
     costFH (E 10 3) (R 10 3) true false = 28 ∧ costFH (E 10 3) (R 10 3) true true = 64) ∧
    (costGH (E 10 3) (R 10 3) false false = 64 ∧ costGH (E 10 3) (R 10 3) false true = 28 ∧
     costGH (E 10 3) (R 10 3) true false = 28 ∧ costGH (E 10 3) (R 10 3) true true = 0) := by
  decide

end R30ViolationCounts
