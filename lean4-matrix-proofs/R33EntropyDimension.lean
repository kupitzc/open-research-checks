/-
R33 Formalization: What Can an Entropy Exponent Tell Us About Dimension?
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25167744.

What this file proves (with zero `sorry` and standard axioms only):
1. Full 5x5 SI dimensional-rank theorem (R33 §2):
   - For c^a ħ^b G^g k_B^u N_A^v with [c]=L T⁻¹, [ħ]=M L² T⁻¹, [G]=M⁻¹ L³ T⁻²,
     [k_B]=M L² T⁻² Θ⁻¹, [N_A]=N⁻¹, the 5 SI dimension-balance equations hold
     IF AND ONLY IF (a, b, g, u, v) = (0, 0, 0, 0, 0).
2. Schwarzschild-Tangherlini ratio bounds (R33 §4):
   - Given the power-law ratio ratio q / p = (D - 3) / (D - 2) for D >= 4,
     proves 0 < (D - 3) / (D - 2) < 1 and exact 1 / 2 at D = 4.
3. Three-dimensional radiation-cavity counterexample (R33 §5):
   - Setting temperature scaling y = x^((p - 3) / 3) for any radius/size ratio x > 0
     reproduces EVERY normalized black-hole entropy ratio x^3 * y^3 = x^p in 3D,
     while its normalized energy ratio x^3 * y^4 = x^(4p/3 - 1) differs from the
     black-hole energy ratio x^(p - 1) by the exact factor x^(p / 3), strictly exceeding
     it for x > 1 (and strictly falling below for 0 < x < 1) whenever p > 0.
-/
import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum

namespace R33EntropyDimension

/-- R33 §2 Full 5x5 SI Dimensional-Rank Theorem (`↔`):
Under SI units `[c]=L T⁻¹`, `[ħ]=M L² T⁻¹`, `[G]=M⁻¹ L³ T⁻²`, `[k_B]=M L² T⁻² Θ⁻¹`, `[N_A]=N⁻¹`,
the product `c^a ħ^b G^g k_B^u N_A^v` is dimensionless iff all five exponents vanish. -/
theorem si_five_constants_independent_iff (a b g u v : ℝ) :
    (b - g + u = 0 ∧
     a + 2 * b + 3 * g + 2 * u = 0 ∧
     -a - b - 2 * g - 2 * u = 0 ∧
     -u = 0 ∧
     -v = 0) ↔
    (a = 0 ∧ b = 0 ∧ g = 0 ∧ u = 0 ∧ v = 0) := by
  constructor
  · rintro ⟨hM, hL, hT, hTheta, hN⟩
    refine ⟨?_, ?_, ?_, ?_, ?_⟩ <;> linarith
  · rintro ⟨rfl, rfl, rfl, rfl, rfl⟩
    norm_num

/-- R33 §4 rational ratio bounds: for `D >= 4`, the Smarr exponent ratio `(D - 3) / (D - 2)`
lies strictly in `(0, 1)`, and equals `1 / 2` in `D = 4`. -/
theorem smarr_ratio_bounds {D : ℝ} (hD : 4 ≤ D) :
    0 < (D - 3) / (D - 2) ∧ (D - 3) / (D - 2) < 1 := by
  have hpos : 0 < D - 2 := by linarith
  constructor
  · exact div_pos (by linarith) hpos
  · rw [div_lt_one hpos]
    linarith

theorem smarr_ratio_4D : ((4 : ℝ) - 3) / ((4 : ℝ) - 2) = 1 / 2 := by norm_num

/-- R33 §5: Cavity temperature ratio `y(x, p) = x ^ ((p - 3) / 3)` chosen to match
black-hole entropy exponent `p = D - 2` in 3 spatial dimensions. -/
noncomputable def cavityTempRatio (x p : ℝ) : ℝ := x ^ ((p - 3) / 3)

/-- R33 §5 Counterexample Part 1 (exact entropy curve match):
For every `x > 0` and target exponent `p`, a 3D thermal radiation cavity (`S ∝ L^3 T^3`)
with temperature scaling `y = x^((p - 3)/3)` matches `S_2 / S_1 = x^p` identically. -/
theorem cavity_matches_bh_entropy {x : ℝ} (hx : 0 < x) (p : ℝ) :
    x ^ (3 : ℝ) * (cavityTempRatio x p) ^ (3 : ℝ) = x ^ p := by
  unfold cavityTempRatio
  rw [← Real.rpow_mul hx.le, ← Real.rpow_add hx]
  congr 1
  ring

/-- R33 §5 Counterexample Part 2 (exact energy exponent formula):
Under the same thermostat curve, the cavity's energy ratio (`E ∝ L^3 T^4`) equals `x^(4p/3 - 1)`. -/
theorem cavity_energy_ratio {x : ℝ} (hx : 0 < x) (p : ℝ) :
    x ^ (3 : ℝ) * (cavityTempRatio x p) ^ (4 : ℝ) = x ^ (4 * p / 3 - 1) := by
  unfold cavityTempRatio
  rw [← Real.rpow_mul hx.le, ← Real.rpow_add hx]
  congr 1
  ring

/-- R33 §5 Counterexample Part 3a (strict energy excess for `x > 1`, `p > 0`). -/
theorem cavity_energy_gt_bh_of_gt_one {x p : ℝ} (hx1 : 1 < x) (hp : 0 < p) :
    x ^ (p - 1) < x ^ (3 : ℝ) * (cavityTempRatio x p) ^ (4 : ℝ) := by
  rw [cavity_energy_ratio (by linarith) p]
  exact Real.rpow_lt_rpow_of_exponent_lt hx1 (by linarith)

/-- R33 §5 Counterexample Part 3b (strict energy deficit for `0 < x < 1`, `p > 0`). -/
theorem cavity_energy_lt_bh_of_lt_one {x p : ℝ} (hx : 0 < x) (hx1 : x < 1) (hp : 0 < p) :
    x ^ (3 : ℝ) * (cavityTempRatio x p) ^ (4 : ℝ) < x ^ (p - 1) := by
  rw [cavity_energy_ratio hx p]
  exact Real.rpow_lt_rpow_of_exponent_gt hx hx1 (by linarith)

/-- R33 §5 Counterexample Part 3c (energy separation at every `x != 1`, `x > 0`, `p > 0`). -/
theorem cavity_energy_separates_from_bh {x p : ℝ} (hx : 0 < x) (hx1 : x ≠ 1) (hp : 0 < p) :
    x ^ (3 : ℝ) * (cavityTempRatio x p) ^ (4 : ℝ) ≠ x ^ (p - 1) := by
  rcases lt_or_gt_of_ne hx1 with hlt | hgt
  · exact (cavity_energy_lt_bh_of_lt_one hx hlt hp).ne
  · exact (cavity_energy_gt_bh_of_gt_one hgt hp).ne'

/-- Explicit energy ratio factor `x^(p / 3)` (strictly `> 1` for `x > 1`, `< 1` for `0 < x < 1`). -/
theorem cavity_to_bh_energy_factor {x : ℝ} (hx : 0 < x) (p : ℝ) :
    (x ^ (3 : ℝ) * (cavityTempRatio x p) ^ (4 : ℝ)) / (x ^ (p - 1)) = x ^ (p / 3) := by
  rw [cavity_energy_ratio hx p, ← Real.rpow_sub hx]
  congr 1
  ring

end R33EntropyDimension
