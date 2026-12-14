/-
Optional thin bridge connecting `R36Waveguide` to OpenAI's December 11/12 Schanuel formalization
(`openai/math` commit `0a7d702ba75db81ba09de7600adeefcd637588c1`).

This module is CONDITIONAL on OpenAI's upstream theorem `OAI.NumberTheory.Transcendence.schanuel`
and does NOT rebuild or verify OpenAI's 1.4M-line Schanuel closure locally.
Use `test_signature.py` to extract the verbatim theorem signature from GitHub
and verify type-level compatibility, or compile inside a checkout of `openai/math`.
-/
import R36Waveguide
import OAI.NumberTheory.Transcendence.Schanuel

namespace R36Waveguide.OAI

/-- Instantiate `R36Waveguide.Schanuel` directly from OpenAI's formalization. -/
theorem schanuel : R36Waveguide.Schanuel :=
  fun n z hz => OAI.NumberTheory.Transcendence.schanuel n z hz

/-- Conditional on `OAI.NumberTheory.Transcendence.schanuel`: R36 §4 joint algebraic independence. -/
theorem r36_joint_algebraicIndependent {N : ℕ}
    (p : Fin N → ℕ) (hmono : StrictMono p) (hprime : ∀ k, (p k).Prime ∧ 2 < p k) :
    AlgebraicIndependent ℚ (R36Waveguide.generators p) :=
  R36Waveguide.r36_schanuel_joint_algebraicIndependent schanuel p hmono hprime

/-- Conditional on `OAI.NumberTheory.Transcendence.schanuel`: concrete 3-mode corollary `(π, A_1, A_2, A_3)`. -/
theorem r36_first_three :
    AlgebraicIndependent ℚ (R36Waveguide.generators (![3, 5, 7] : Fin 3 → ℕ)) :=
  R36Waveguide.r36_schanuel_first_three schanuel

/-- Conditional on `OAI.NumberTheory.Transcendence.schanuel`: nonzero algebraic position `x`. -/
theorem r36_algebraic_x {N : ℕ} {x : ℝ} (hx0 : x ≠ 0) (hxalg : IsAlgebraic ℚ (x : ℂ))
    (p : Fin N → ℕ) (hmono : StrictMono p) (hprime : ∀ k, (p k).Prime ∧ 2 < p k) :
    AlgebraicIndependent ℚ (fun k : Fin N => R36Waveguide.amplitude x (p k)) :=
  R36Waveguide.r36_schanuel_algebraic_x schanuel hx0 hxalg p hmono hprime

end R36Waveguide.OAI

#print axioms R36Waveguide.OAI.r36_joint_algebraicIndependent
#print axioms R36Waveguide.OAI.r36_first_three
#print axioms R36Waveguide.OAI.r36_algebraic_x
