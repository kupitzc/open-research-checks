/-
R31 Formalization: Positive Infinity is the Goal (§2.1)
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25168230.

What this file proves (with zero `sorry` and standard axioms only):
1. Complete order-preserving compactification bijection [0, ∞) <-> [0, 1) (R31 §2.1):
   - u(x) = x / (1 + x) maps [0, ∞) into [0, 1), is strictly increasing, satisfies
     1 - u(x) = 1 / (1 + x), and uInv(y) = y / (1 - y) maps [0, 1) back into [0, ∞)
     as a two-sided inverse.
   - Equivalence of divergence to +∞ and convergence to 1 for nonnegative sequences:
     TendsToPosInf x <-> TendsToOne (fun n => u (x n)).
2. Two explicit failure modes of "approaching +∞" (R31 §2.1):
   - Monotone bounded sum: s(n) = ∑_{k=0}^{n-1} (1/2)^(k+1) = 1 - (1/2)^n is strictly
     increasing yet bounded strictly below 1, so it does not tend to +∞.
   - Oscillating sequence: osc(2n) = n, osc(2n+1) = 0 exceeds every bound M infinitely often
     (∀ M N, ∃ n >= N, M < osc n) yet fails to tend to +∞.

Scope note: Formalizes R31 §2.1 only; later sections (§4–§5) are not formalized here.
-/
import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity

open BigOperators

namespace R31PositiveInfinity

/-- Compactifying coordinate `u(x) = x / (1 + x)` on `[0, ∞)`. -/
noncomputable def u (x : ℝ) : ℝ := x / (1 + x)

/-- Inverse coordinate `uInv(y) = y / (1 - y)` on `[0, 1)`. -/
noncomputable def uInv (y : ℝ) : ℝ := y / (1 - y)

theorem one_sub_u {x : ℝ} (hx : 0 ≤ x) : 1 - u x = 1 / (1 + x) := by
  unfold u
  have hpos : 1 + x ≠ 0 := by linarith
  field_simp [hpos]
  ring

theorem u_nonneg {x : ℝ} (hx : 0 ≤ x) : 0 ≤ u x := by
  unfold u
  exact div_nonneg hx (by linarith)

theorem u_lt_one {x : ℝ} (hx : 0 ≤ x) : u x < 1 := by
  unfold u
  rw [div_lt_one (by linarith)]
  linarith

theorem uInv_nonneg {y : ℝ} (hy0 : 0 ≤ y) (hy1 : y < 1) : 0 ≤ uInv y := by
  unfold uInv
  exact div_nonneg hy0 (by linarith)

theorem u_strictMono {x y : ℝ} (hx : 0 ≤ x) (hxy : x < y) : u x < u y := by
  unfold u
  have h1 : 0 < 1 + x := by linarith
  have h2 : 0 < 1 + y := by linarith
  rw [div_lt_div_iff₀ h1 h2]
  nlinarith

theorem uInv_u {x : ℝ} (hx : 0 ≤ x) : uInv (u x) = x := by
  unfold uInv
  rw [one_sub_u hx]
  unfold u
  have hpos : 1 + x ≠ 0 := by linarith
  field_simp [hpos]

theorem u_uInv {y : ℝ} (hy1 : y < 1) : u (uInv y) = y := by
  unfold u uInv
  have h1 : 1 - y ≠ 0 := by linarith
  field_simp [h1]
  ring

/-- Definition of a real sequence tending to `+∞` (R31 §2.1). -/
def TendsToPosInf (x : ℕ → ℝ) : Prop :=
  ∀ M : ℝ, ∃ N : ℕ, ∀ n ≥ N, M < x n

/-- Definition of a real sequence tending to `1`. -/
def TendsToOne (y : ℕ → ℝ) : Prop :=
  ∀ ε : ℝ, 0 < ε → ∃ N : ℕ, ∀ n ≥ N, |y n - 1| < ε

/-- R31 §2.1 Equivalence: For a nonnegative sequence `x`, `x n → +∞` iff `u (x n) → 1`. -/
theorem tendsToPosInf_iff_u_tendsToOne {x : ℕ → ℝ} (hx : ∀ n, 0 ≤ x n) :
    TendsToPosInf x ↔ TendsToOne (fun n => u (x n)) := by
  constructor
  · intro hinf ε hε
    obtain ⟨N, hN⟩ := hinf (1 / ε)
    refine ⟨N, fun n hn => ?_⟩
    have hxn := hx n
    have hlt := u_lt_one hxn
    rw [abs_of_neg (by linarith), neg_sub, one_sub_u hxn]
    have hgt : 1 / ε < x n := hN n hn
    have hpos : 0 < 1 + x n := by linarith
    rw [div_lt_iff₀ hpos]
    have h1 : 1 < x n * ε := (div_lt_iff₀ hε).mp hgt
    nlinarith
  · intro hone M
    by_cases hM : M < 0
    · exact ⟨0, fun n _ => lt_of_lt_of_le hM (hx n)⟩
    · have hM : 0 ≤ M := le_of_not_gt hM
      have hε : 0 < 1 / (1 + M) := by positivity
      obtain ⟨N, hN⟩ := hone (1 / (1 + M)) hε
      refine ⟨N, fun n hn => ?_⟩
      have hxn := hx n
      have hlt := u_lt_one hxn
      have habs := hN n hn
      rw [abs_of_neg (by linarith), neg_sub, one_sub_u hxn] at habs
      have hpos1 : 0 < 1 + x n := by linarith
      have hpos2 : 0 < 1 + M := by linarith
      have hinv := (div_lt_div_iff₀ hpos1 hpos2).mp habs
      linarith

/-- Failure mode 1 (R31 §2.1): partial sums of `1/2 + 1/4 + ... + 1/2^n = 1 - 1/2^n`
are strictly increasing yet never exceed 1, hence do not tend to `+∞`. -/
noncomputable def geomPartialSum (n : ℕ) : ℝ :=
  ∑ k ∈ Finset.range n, ((1 : ℝ) / 2) ^ (k + 1)

theorem geomPartialSum_closed_form (n : ℕ) :
    geomPartialSum n = 1 - ((1 : ℝ) / 2) ^ n := by
  induction n with
  | zero => simp [geomPartialSum]
  | succ n ih =>
    unfold geomPartialSum at ih ⊢
    rw [Finset.sum_range_succ, ih]
    ring

theorem geomPartialSum_strictMono : StrictMono geomPartialSum := by
  refine strictMono_nat_of_lt_succ (fun n => ?_)
  rw [geomPartialSum_closed_form, geomPartialSum_closed_form]
  have hpos : (0 : ℝ) < ((1 : ℝ) / 2) ^ n := by positivity
  have hpow : ((1 : ℝ) / 2) ^ (n + 1) = ((1 : ℝ) / 2) ^ n / 2 := by ring
  linarith

theorem geomPartialSum_not_tendsToPosInf : ¬ TendsToPosInf geomPartialSum := by
  intro hinf
  obtain ⟨N, hN⟩ := hinf 1
  have hgt := hN N (le_refl N)
  rw [geomPartialSum_closed_form] at hgt
  have hpos : (0 : ℝ) < ((1 : ℝ) / 2) ^ N := by positivity
  linarith

/-- Failure mode 2 (R31 §2.1): `osc (2n) = n`, `osc (2n + 1) = 0` exceeds every bound `M`
infinitely often yet fails to tend to `+∞`. -/
def osc (n : ℕ) : ℝ := if n % 2 = 0 then ((n / 2 : ℕ) : ℝ) else 0

theorem osc_exceeds_infinitely_often : ∀ M : ℝ, ∀ N : ℕ, ∃ n ≥ N, M < osc n := by
  intro M N
  obtain ⟨k0, hk0⟩ := exists_nat_gt M
  let k := max k0 N
  refine ⟨2 * k, by omega, ?_⟩
  unfold osc
  have heven : (2 * k) % 2 = 0 := by omega
  have hdiv : (2 * k) / 2 = k := by omega
  have hge : (k0 : ℝ) ≤ (k : ℝ) := Nat.cast_le.mpr (le_max_left k0 N)
  simp [heven, hdiv]
  linarith

theorem osc_not_tendsToPosInf : ¬ TendsToPosInf osc := by
  intro hinf
  obtain ⟨N, hN⟩ := hinf 1
  have hgt := hN (2 * N + 1) (by omega)
  unfold osc at hgt
  simp at hgt
  linarith

end R31PositiveInfinity
