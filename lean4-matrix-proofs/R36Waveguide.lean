/-
R36 Section 2-5 Formalization: Algebraic Independence with One Adjustable Parameter
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25167893
and Open Science Reply 05, DOI: 10.5281/zenodo.25169707.

What this file proves (with zero `sorry` and standard axioms only):
1. Unconditional waveguide identities (R36 §§2, 3, 5):
   - Mode-index identity: 4 * ((p - 1)/2)^2 - 1 = p * (p - 2) for odd primes p > 2.
   - One-knob identities: A_2 = A_1^(√5), A_3 = A_1^(√(35/3)) at fixed frequency.
   - Failed consecutive-mode extension at m = 13: A_13 = A_1^15 everywhere on the nominal scan.
   - Unlocked-frequency exact third-mode prediction on actual log-amplitudes
     L_m(x, u) = -log(exp(-x * √(4m² - u))): 3 L_3^2 = 8 L_2^2 - 5 L_1^2 for x >= 0, u < 4.
2. Unconditional Besicovitch prime-radicand independence (R36 §3):
   - For any strictly increasing sequence of odd primes p_0 < ... < p_{N-1},
     the decay rates λ_k = √(p_k (p_k - 2)) are ℚ-linearly independent,
     and the complex exponents (iπ, -(π/2) λ_0, ..., -(π/2) λ_{N-1}) are ℚ-linearly independent.
3. Conditional R36 §§2–4 Schanuel theorems:
   - `r36_schanuel_joint_algebraicIndependent` (R36 §4): Assuming `R36Waveguide.Schanuel`,
     π and the N prime-selected waveguide amplitudes A_{m_k}(π/2) are jointly algebraically
     independent over ℚ (plus concrete `N = 3` case `r36_schanuel_first_three`).
   - `r36_schanuel_algebraic_x` (R36 §§2–3, conditional under Schanuel): At any nonzero
     algebraic position x : ℝ, `(A_{m_0}(x), ..., A_{m_{N-1}}(x))` are jointly algebraically
     independent over ℚ. Note: R36 §§2–3 prove this unconditionally via Lindemann–Weierstrass;
     this Lean corollary routes through `Schanuel` because Mathlib `d13f23b7` currently ships
     only `Lindemann/AnalyticalPart.lean`.

Note on scope: This file does NOT prove or re-verify OpenAI's upstream Schanuel proof;
Schanuel's conjecture enters as an explicit hypothesis `hS : Schanuel`.
See `R36WaveguideOAI.lean` for the thin bridge importing OpenAI's theorem.
-/
import Mathlib.RingTheory.AlgebraicIndependent.TranscendenceBasis
import Mathlib.FieldTheory.IntermediateField.Adjoin.Basic
import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Analysis.SpecialFunctions.Trigonometric.Basic
import Mathlib.Analysis.Real.Pi.Bounds
import Mathlib.Data.Nat.Factorization.Basic
import Mathlib.Data.Nat.Prime.Basic

open Real BigOperators

namespace R36Waveguide

/-- Schanuel's conjecture, word-for-word identical to
`OAI.NumberTheory.Transcendence.schanuel` in `openai/math@0a7d702ba75d`. -/
def Schanuel : Prop :=
  ∀ (n : ℕ) (z : Fin n → ℂ), LinearIndependent ℚ z →
    (n : Cardinal) ≤ Algebra.trdeg ℚ
      (IntermediateField.adjoin ℚ (Set.range z ∪ Set.range (Complex.exp ∘ z)))

/-- Mode index `m = (p - 1) / 2` associated with an odd prime `p`. -/
def modeIndex (p : ℕ) : ℕ := (p - 1) / 2

/-- Below-cutoff decay rate `λ_p = √(p(p - 2))` at nominal drive `u = 1`. -/
noncomputable def decayRate (p : ℕ) : ℝ := Real.sqrt ((p * (p - 2) : ℕ) : ℝ)

/-- Evanescent amplitude ratio `A_{m(p)}(x) = exp(-x * λ_p)` at fixed drive `u = 1`. -/
noncomputable def amplitude (x : ℝ) (p : ℕ) : ℝ := Real.exp (-x * decayRate p)

/-- Amplitude ratio evaluated at the physical reading plane `z = a` (`x = π / 2`). -/
noncomputable def amplitudeAtPiHalf (p : ℕ) : ℝ := amplitude (Real.pi / 2) p

/-- Complex Schanuel exponents `(iπ, -(π/2) λ_{p_0}, ..., -(π/2) λ_{p_{N-1}})`. -/
noncomputable def exponents {N : ℕ} (p : Fin N → ℕ) : Fin (N + 1) → ℂ :=
  Fin.cons (Complex.I * (Real.pi : ℂ))
    (fun k => ((-(Real.pi / 2) * decayRate (p k) : ℝ) : ℂ))

/-- Target real generators `(π, A_{m_0}(π/2), ..., A_{m_{N-1}}(π/2))`. -/
noncomputable def generators {N : ℕ} (p : Fin N → ℕ) : Fin (N + 1) → ℝ :=
  Fin.cons Real.pi (fun k => amplitudeAtPiHalf (p k))

/-! ### Part 1: Unconditional Waveguide Identities (R36 §§2, 3, 5) -/

/-- For any odd prime `p` (`p > 2`), the waveguide radicand `4 m^2 - 1` equals `p (p - 2)`. -/
theorem four_mul_modeIndex_sq_sub_one {p : ℕ} (hp : p.Prime) (hgt : 2 < p) :
    4 * (modeIndex p) ^ 2 - 1 = p * (p - 2) := by
  rcases hp.odd_of_ne_two (by omega) with ⟨k, rfl⟩
  have hk : 1 ≤ k := by omega
  have hm : modeIndex (2 * k + 1) = k := by
    unfold modeIndex
    omega
  rw [hm]
  have h1 : 1 ≤ 4 * k ^ 2 := by nlinarith
  have h2 : 2 ≤ 2 * k + 1 := by omega
  zify [h1, h2]
  ring

/-- R36 §2: At fixed drive `u = 1`, `A_2 = A_1^(√5)` for every position `x`. -/
theorem one_knob_mode2 (x : ℝ) :
    amplitude x 5 = (amplitude x 3) ^ Real.sqrt 5 := by
  unfold amplitude decayRate
  rw [Real.rpow_def_of_pos (Real.exp_pos _), Real.log_exp]
  congr 1
  have h15 : Real.sqrt ((5 * (5 - 2) : ℕ) : ℝ) = Real.sqrt ((3 * (3 - 2) : ℕ) : ℝ) * Real.sqrt 5 := by
    rw [← Real.sqrt_mul (by norm_num)]
    norm_num
  rw [h15]
  ring

/-- R36 §2: At fixed drive `u = 1`, `A_3 = A_1^(√(35/3))` for every position `x`. -/
theorem one_knob_mode3 (x : ℝ) :
    amplitude x 7 = (amplitude x 3) ^ Real.sqrt (35 / 3 : ℝ) := by
  unfold amplitude decayRate
  rw [Real.rpow_def_of_pos (Real.exp_pos _), Real.log_exp]
  congr 1
  have h35 : Real.sqrt ((7 * (7 - 2) : ℕ) : ℝ) =
      Real.sqrt ((3 * (3 - 2) : ℕ) : ℝ) * Real.sqrt (35 / 3 : ℝ) := by
    rw [← Real.sqrt_mul (by norm_num)]
    norm_num
  rw [h35]
  ring

/-- R36 §3: Failed consecutive-mode extension at `m = 13`: `A_13(x) = A_1(x)^15`. -/
theorem failed_consecutive_mode_thirteen (x : ℝ) :
    Real.exp (-x * Real.sqrt ((4 * 13 ^ 2 - 1 : ℕ) : ℝ)) = (amplitude x 3) ^ (15 : ℕ) := by
  unfold amplitude decayRate
  rw [← Real.exp_nat_mul]
  congr 1
  have h675 : Real.sqrt ((4 * 13 ^ 2 - 1 : ℕ) : ℝ) = 15 * Real.sqrt ((3 * (3 - 2) : ℕ) : ℝ) := by
    have h1 : ((4 * 13 ^ 2 - 1 : ℕ) : ℝ) = (15 : ℝ) ^ 2 * ((3 * (3 - 2) : ℕ) : ℝ) := by norm_num
    rw [h1, Real.sqrt_mul (by positivity), Real.sqrt_sq (by positivity)]
  rw [h675]
  ring

/-- Below-cutoff two-parameter amplitude `A_m(x, u) = exp(-x * √(4m² - u))` (R36 §1 & §5). -/
noncomputable def amplitudeTwoParam (m : ℕ) (x u : ℝ) : ℝ :=
  Real.exp (-x * Real.sqrt (4 * (m : ℝ) ^ 2 - u))

/-- Log-attenuation observable `L_m(x, u) = -log A_m(x, u)` (R36 §5). -/
noncomputable def logAtten (m : ℕ) (x u : ℝ) : ℝ :=
  -Real.log (amplitudeTwoParam m x u)

/-- R36 §5: With frequency unlocked (`0 < u < 4`, `x >= 0`), the exact log-attenuation
observables `L_m = -log A_m(x, u)` satisfy `3 L_3^2 = 8 L_2^2 - 5 L_1^2` without further fitting. -/
theorem unlocked_frequency_third_mode {x u : ℝ} (hu : u < 4) :
    3 * (logAtten 3 x u) ^ 2 =
      8 * (logAtten 2 x u) ^ 2 - 5 * (logAtten 1 x u) ^ 2 := by
  have hL : ∀ m : ℕ, 1 ≤ m → (logAtten m x u) ^ 2 = x ^ 2 * (4 * (m : ℝ) ^ 2 - u) := by
    intro m hm
    unfold logAtten amplitudeTwoParam
    rw [Real.log_exp, neg_mul, neg_neg, mul_pow, Real.sq_sqrt]
    have hm1 : (1 : ℝ) ≤ (m : ℝ) := Nat.one_le_cast.mpr hm
    nlinarith
  rw [hL 3 (by norm_num), hL 2 (by norm_num), hL 1 (by norm_num)]
  push_cast
  ring

/-! ### Part 2: Besicovitch Prime-Radicand Independence (R36 §3) -/

/-- The intermediate field `ℚ({√q | q ∈ P}) ⊆ ℝ`. -/
noncomputable def primeSqrtField (P : Finset ℕ) : IntermediateField ℚ ℝ :=
  IntermediateField.adjoin ℚ ((fun q : ℕ => Real.sqrt (q : ℝ)) '' (P : Set ℕ))

/-- Base case: if `p` is prime and divides `d` to an odd exponent, then `√d ∉ ℚ`. -/
theorem sqrt_not_rat_of_odd_factorization {d p : ℕ} (_hp : p.Prime)
    (hodd : Odd (d.factorization p)) : ¬ ∃ q : ℚ, (q : ℝ) = Real.sqrt (d : ℝ) := by
  rintro ⟨q, hq⟩
  have hd0 : d ≠ 0 := by
    intro h0
    subst h0
    simp at hodd
  have hsq : (q : ℝ) ^ 2 = (d : ℝ) := by
    rw [hq, Real.sq_sqrt (Nat.cast_nonneg d)]
  have hsqQ : q ^ 2 = (d : ℚ) := by exact_mod_cast hsq
  have hnat : q.num.natAbs ^ 2 = d * q.den ^ 2 := by
    have h1 : (q.num : ℚ) ^ 2 = (d : ℚ) * (q.den : ℚ) ^ 2 := by
      have hqden : (q.den : ℚ) ≠ 0 := Nat.cast_ne_zero.mpr q.den_nz
      have hqdef : q = (q.num : ℚ) / (q.den : ℚ) := (Rat.num_div_den q).symm
      rw [hqdef, div_pow, div_eq_iff (pow_ne_zero 2 hqden)] at hsqQ
      exact hsqQ
    have h2 : (q.num : ℤ) ^ 2 = (d : ℤ) * (q.den : ℤ) ^ 2 := by exact_mod_cast h1
    have h3 : ((q.num.natAbs ^ 2 : ℕ) : ℤ) = ((d * q.den ^ 2 : ℕ) : ℤ) := by
      push_cast
      rw [sq_abs]
      exact h2
    exact_mod_cast h3
  have hnum0 : q.num.natAbs ≠ 0 := by
    intro h0
    rw [h0, zero_pow (by norm_num)] at hnat
    have := mul_eq_zero.mp hnat.symm
    rcases this with h | h
    · exact hd0 h
    · exact pow_ne_zero 2 q.den_nz h
  have hfac := congrArg (fun n : ℕ => n.factorization p) hnat
  rw [Nat.factorization_pow, Nat.factorization_mul hd0 (pow_ne_zero 2 q.den_nz),
      Nat.factorization_pow] at hfac
  simp only [Finsupp.coe_smul, Finsupp.coe_add, Pi.smul_apply, Pi.add_apply, smul_eq_mul] at hfac
  rcases hodd with ⟨k, hk⟩
  omega

/-- Quadratic extension description: if `√q ∉ F`, then every element of `F(√q)` has the form
`a + b √q` with `a, b ∈ F`. -/
theorem mem_adjoin_sqrt_quadratic {F : IntermediateField ℚ ℝ} {q : ℕ}
    (hq : Real.sqrt (q : ℝ) ∉ F) {y : ℝ}
    (hy : y ∈ IntermediateField.adjoin ℚ ((F : Set ℝ) ∪ {Real.sqrt (q : ℝ)})) :
    ∃ a ∈ F, ∃ b ∈ F, y = a + b * Real.sqrt (q : ℝ) := by
  let S : Subfield ℝ :=
    { carrier := { x : ℝ | ∃ a ∈ F, ∃ b ∈ F, x = a + b * Real.sqrt (q : ℝ) }
      zero_mem' := ⟨0, F.zero_mem, 0, F.zero_mem, by ring⟩
      one_mem' := ⟨1, F.one_mem, 0, F.zero_mem, by ring⟩
      add_mem' := by
        rintro _ _ ⟨a1, ha1, b1, hb1, rfl⟩ ⟨a2, ha2, b2, hb2, rfl⟩
        exact ⟨a1 + a2, F.add_mem ha1 ha2, b1 + b2, F.add_mem hb1 hb2, by ring⟩
      neg_mem' := by
        rintro _ ⟨a, ha, b, hb, rfl⟩
        exact ⟨-a, F.neg_mem ha, -b, F.neg_mem hb, by ring⟩
      mul_mem' := by
        rintro _ _ ⟨a1, ha1, b1, hb1, rfl⟩ ⟨a2, ha2, b2, hb2, rfl⟩
        have hqF : (q : ℝ) ∈ F := F.natCast_mem q
        refine ⟨a1 * a2 + b1 * b2 * (q : ℝ),
          F.add_mem (F.mul_mem ha1 ha2) (F.mul_mem (F.mul_mem hb1 hb2) hqF),
          a1 * b2 + b1 * a2,
          F.add_mem (F.mul_mem ha1 hb2) (F.mul_mem hb1 ha2), ?_⟩
        have hsq : Real.sqrt (q : ℝ) * Real.sqrt (q : ℝ) = (q : ℝ) :=
          Real.mul_self_sqrt (Nat.cast_nonneg q)
        linear_combination (b1 * b2) * hsq
      inv_mem' := by
        rintro x ⟨a, ha, b, hb, rfl⟩
        by_cases hx : a + b * Real.sqrt (q : ℝ) = 0
        · rw [hx, inv_zero]
          exact ⟨0, F.zero_mem, 0, F.zero_mem, by ring⟩
        · have hconj : a - b * Real.sqrt (q : ℝ) ≠ 0 := by
            intro h0
            by_cases hb0 : b = 0
            · rw [hb0, zero_mul, sub_zero] at h0
              rw [h0, hb0, zero_mul, add_zero] at hx
              exact hx rfl
            · have hsq : Real.sqrt (q : ℝ) = a / b := by
                field_simp [hb0]
                linarith
              rw [hsq] at hq
              exact hq (F.div_mem ha hb)
          have hden : a ^ 2 - b ^ 2 * (q : ℝ) ≠ 0 := by
            have hfac : (a + b * Real.sqrt (q : ℝ)) * (a - b * Real.sqrt (q : ℝ)) =
                a ^ 2 - b ^ 2 * (q : ℝ) := by
              have hsq : Real.sqrt (q : ℝ) * Real.sqrt (q : ℝ) = (q : ℝ) :=
                Real.mul_self_sqrt (Nat.cast_nonneg q)
              linear_combination -(b ^ 2) * hsq
            rw [← hfac]
            exact mul_ne_zero hx hconj
          have hdenF : a ^ 2 - b ^ 2 * (q : ℝ) ∈ F :=
            F.sub_mem (F.pow_mem ha 2) (F.mul_mem (F.pow_mem hb 2) (F.natCast_mem q))
          refine ⟨a / (a ^ 2 - b ^ 2 * (q : ℝ)), F.div_mem ha hdenF,
                  -b / (a ^ 2 - b ^ 2 * (q : ℝ)), F.div_mem (F.neg_mem hb) hdenF, ?_⟩
          have hfac : (a + b * Real.sqrt (q : ℝ)) * (a - b * Real.sqrt (q : ℝ)) =
              a ^ 2 - b ^ 2 * (q : ℝ) := by
            have hsq : Real.sqrt (q : ℝ) * Real.sqrt (q : ℝ) = (q : ℝ) :=
              Real.mul_self_sqrt (Nat.cast_nonneg q)
            linear_combination -(b ^ 2) * hsq
          field_simp [hden, hx]
          linarith }
  let E : IntermediateField ℚ ℝ :=
    { S with
      algebraMap_mem' := fun r => ⟨(r : ℝ), F.algebraMap_mem r, 0, F.zero_mem, by simp⟩ }
  have hle : IntermediateField.adjoin ℚ ((F : Set ℝ) ∪ {Real.sqrt (q : ℝ)}) ≤ E := by
    rw [IntermediateField.adjoin_le_iff]
    rintro z (hz | rfl)
    · exact ⟨z, hz, 0, F.zero_mem, by ring⟩
    · exact ⟨0, F.zero_mem, 1, F.one_mem, by ring⟩
  exact hle hy

/-- Besicovitch induction: if `P` is a finite set of primes and `p ∉ P` is a prime dividing `d`
to an odd exponent, then `√d ∉ ℚ({√q | q ∈ P})`. -/
theorem sqrt_not_mem_primeSqrtField (P : Finset ℕ) (hP : ∀ q ∈ P, q.Prime) :
    ∀ {d p : ℕ}, p.Prime → p ∉ P → Odd (d.factorization p) →
      Real.sqrt (d : ℝ) ∉ primeSqrtField P := by
  classical
  induction P using Finset.induction_on with
  | empty =>
    intro d p hp _ hodd hmem
    have hbot : primeSqrtField ∅ = ⊥ := by
      simp [primeSqrtField]
    rw [hbot, IntermediateField.mem_bot] at hmem
    rcases hmem with ⟨r, hr⟩
    exact sqrt_not_rat_of_odd_factorization hp hodd ⟨r, hr⟩
  | @insert q P hqP ih =>
    intro d p hp hpIns hodd hmem
    have hqPrime : q.Prime := hP q (Finset.mem_insert_self q P)
    have hP' : ∀ r ∈ P, r.Prime := fun r hr => hP r (Finset.mem_insert_of_mem hr)
    have hpP : p ∉ P := fun h => hpIns (Finset.mem_insert_of_mem h)
    have hpq : p ≠ q := fun h => hpIns (h ▸ Finset.mem_insert_self q P)
    have hqNotMem : Real.sqrt (q : ℝ) ∉ primeSqrtField P := by
      apply ih hP' hqPrime hqP
      rw [Nat.Prime.factorization_self hqPrime]
      exact odd_one
    have hsub : primeSqrtField (insert q P) ≤
        IntermediateField.adjoin ℚ ((primeSqrtField P : Set ℝ) ∪ {Real.sqrt (q : ℝ)}) := by
      unfold primeSqrtField
      rw [IntermediateField.adjoin_le_iff]
      rintro _ ⟨r, hr, rfl⟩
      rw [Finset.mem_coe, Finset.mem_insert] at hr
      rcases hr with rfl | hrP
      · exact IntermediateField.subset_adjoin _ _ (Or.inr rfl)
      · exact IntermediateField.subset_adjoin _ _
          (Or.inl (IntermediateField.subset_adjoin _ _ ⟨r, hrP, rfl⟩))
    obtain ⟨a, ha, b, hb, hab⟩ := mem_adjoin_sqrt_quadratic hqNotMem (hsub hmem)
    have hsq : (d : ℝ) = (a ^ 2 + b ^ 2 * (q : ℝ)) + (2 * a * b) * Real.sqrt (q : ℝ) := by
      have h1 : Real.sqrt (d : ℝ) ^ 2 = (d : ℝ) := Real.sq_sqrt (Nat.cast_nonneg d)
      have h2 : Real.sqrt (q : ℝ) ^ 2 = (q : ℝ) := Real.sq_sqrt (Nat.cast_nonneg q)
      rw [← h1, hab]
      linear_combination (b ^ 2) * h2
    have h2ab : 2 * a * b = 0 := by
      by_contra hne
      have hsqrtq : Real.sqrt (q : ℝ) = ((d : ℝ) - (a ^ 2 + b ^ 2 * (q : ℝ))) / (2 * a * b) := by
        rw [eq_div_iff hne]
        linarith
      have hmemq : Real.sqrt (q : ℝ) ∈ primeSqrtField P := by
        rw [hsqrtq]
        exact (primeSqrtField P).div_mem
          ((primeSqrtField P).sub_mem ((primeSqrtField P).natCast_mem d)
            ((primeSqrtField P).add_mem ((primeSqrtField P).pow_mem ha 2)
              ((primeSqrtField P).mul_mem ((primeSqrtField P).pow_mem hb 2)
                ((primeSqrtField P).natCast_mem q))))
          ((primeSqrtField P).mul_mem
            ((primeSqrtField P).mul_mem ((primeSqrtField P).natCast_mem 2) ha) hb)
      exact hqNotMem hmemq
    have hab0 : a = 0 ∨ b = 0 := by
      rcases mul_eq_zero.mp h2ab with h2a | hb0
      · rcases mul_eq_zero.mp h2a with h2 | ha0
        · norm_num at h2
        · exact Or.inl ha0
      · exact Or.inr hb0
    rcases hab0 with rfl | rfl
    · -- Case a = 0: √d = b √q ⇒ √(d * q) = b * q ∈ primeSqrtField P
      have hdq_mem : Real.sqrt ((d * q : ℕ) : ℝ) ∈ primeSqrtField P := by
        have heq : Real.sqrt ((d * q : ℕ) : ℝ) = b * (q : ℝ) := by
          rw [Nat.cast_mul, Real.sqrt_mul (Nat.cast_nonneg d), hab, zero_add, mul_assoc,
              Real.mul_self_sqrt (Nat.cast_nonneg q)]
        rw [heq]
        exact (primeSqrtField P).mul_mem hb ((primeSqrtField P).natCast_mem q)
      have hd0 : d ≠ 0 := by
        intro h0
        subst h0
        simp at hodd
      have hodd_dq : Odd ((d * q).factorization p) := by
        rw [Nat.factorization_mul hd0 hqPrime.ne_zero]
        simp only [Finsupp.coe_add, Pi.add_apply]
        have hqp0 : q.factorization p = 0 :=
          Nat.factorization_eq_zero_of_not_dvd (fun h => hpq ((Nat.prime_dvd_prime_iff_eq hp hqPrime).mp h))
        rw [hqp0, add_zero]
        exact hodd
      exact ih hP' hp hpP hodd_dq hdq_mem
    · -- Case b = 0: √d = a ∈ primeSqrtField P
      rw [zero_mul, add_zero] at hab
      rw [← hab] at ha
      exact ih hP' hp hpP hodd ha

/-- If every prime factor of `n > 0` lies in `P`, then `√n ∈ ℚ({√q | q ∈ P})`. -/
theorem sqrt_mem_primeSqrtField_of_primeFactors_subset {P : Finset ℕ} :
    ∀ {n : ℕ}, n ≠ 0 → (∀ q, q.Prime → q ∣ n → q ∈ P) →
      Real.sqrt (n : ℝ) ∈ primeSqrtField P := by
  intro n
  induction n using Nat.strong_induction_on with
  | h n ih =>
    intro hn0 hfac
    by_cases hn1 : n = 1
    · subst hn1
      simp only [Nat.cast_one, Real.sqrt_one]
      exact (primeSqrtField P).one_mem
    · obtain ⟨q, hqPrime, hqdvd⟩ := Nat.exists_prime_and_dvd hn1
      obtain ⟨m, rfl⟩ := hqdvd
      have hm0 : m ≠ 0 := right_ne_zero_of_mul hn0
      have hmlt : m < q * m := by
        have hpos := Nat.pos_of_ne_zero hm0
        have hgt := hqPrime.one_lt
        nlinarith
      have hm_mem : Real.sqrt (m : ℝ) ∈ primeSqrtField P :=
        ih m hmlt hm0 (fun r hr hrdvd => hfac r hr (dvd_mul_of_dvd_right hrdvd q))
      have hq_mem : Real.sqrt (q : ℝ) ∈ primeSqrtField P :=
        IntermediateField.subset_adjoin _ _ ⟨q, hfac q hqPrime (dvd_mul_right q m), rfl⟩
      rw [Nat.cast_mul, Real.sqrt_mul (Nat.cast_nonneg q)]
      exact (primeSqrtField P).mul_mem hq_mem hm_mem

/-- For odd prime `p > 2`, `p` divides `p (p - 2)` to exact exponent `1` (hence odd). -/
theorem factorization_prime_mul_sub_two {p : ℕ} (hp : p.Prime) (hgt : 2 < p) :
    (p * (p - 2)).factorization p = 1 := by
  have hsub0 : p - 2 ≠ 0 := by omega
  rw [Nat.factorization_mul hp.ne_zero hsub0]
  simp only [Finsupp.coe_add, Pi.add_apply, Nat.Prime.factorization_self hp]
  have hndvd : ¬ p ∣ (p - 2) := Nat.not_dvd_of_pos_of_lt (by omega) (by omega)
  rw [Nat.factorization_eq_zero_of_not_dvd hndvd]

/-- R36 §3 Core Theorem: For any strictly increasing sequence of odd primes `p_0 < ... < p_{N-1}`,
the decay rates `λ_k = √(p_k (p_k - 2))` are linearly independent over `ℚ`. -/
theorem decayRate_linearIndependent :
    ∀ {N : ℕ} (p : Fin N → ℕ), StrictMono p → (∀ k, (p k).Prime ∧ 2 < p k) →
      LinearIndependent ℚ (fun k => decayRate (p k)) := by
  intro N
  induction N with
  | zero =>
    intro p _ _
    exact linearIndependent_empty_type
  | succ N ih =>
    intro p hmono hprime
    rw [Fintype.linearIndependent_iff]
    intro c hc
    have hlast_zero : c (Fin.last N) = 0 := by
      by_contra hne
      let pLast := p (Fin.last N)
      let P : Finset ℕ := (Finset.range pLast).filter Nat.Prime
      have hP : ∀ q ∈ P, q.Prime := fun q hq => (Finset.mem_filter.mp hq).2
      have hprev_mem : ∀ j : Fin N, decayRate (p j.castSucc) ∈ primeSqrtField P := by
        intro j
        have hlt : p j.castSucc < pLast := hmono (Fin.castSucc_lt_last j)
        have hjPrime := (hprime j.castSucc).1
        have hjGt := (hprime j.castSucc).2
        unfold decayRate
        apply sqrt_mem_primeSqrtField_of_primeFactors_subset (mul_ne_zero hjPrime.ne_zero (by omega))
        intro q hq hqdvd
        rw [Finset.mem_filter, Finset.mem_range]
        refine ⟨?_, hq⟩
        rcases hq.dvd_mul.mp hqdvd with h1 | h2
        · have hle : q ≤ p j.castSucc := Nat.le_of_dvd hjPrime.pos h1
          omega
        · have hle : q ≤ p j.castSucc - 2 := Nat.le_of_dvd (by omega) h2
          omega
      have hsum_mem : (∑ j : Fin N, (c j.castSucc : ℝ) * decayRate (p j.castSucc)) ∈ primeSqrtField P := by
        apply (primeSqrtField P).toSubring.sum_mem
        intro j _
        exact (primeSqrtField P).mul_mem ((primeSqrtField P).algebraMap_mem (c j.castSucc)) (hprev_mem j)
      rw [Fin.sum_univ_castSucc] at hc
      have hsmul : ∀ (q : ℚ) (x : ℝ), q • x = (q : ℝ) * x := fun q x => Rat.smul_def q x
      simp only [hsmul] at hc
      have hlast_eq : decayRate pLast =
          -(∑ j : Fin N, (c j.castSucc : ℝ) * decayRate (p j.castSucc)) / (c (Fin.last N) : ℝ) := by
        have hneR : (c (Fin.last N) : ℝ) ≠ 0 := Rat.cast_ne_zero.mpr hne
        field_simp [hneR]
        linarith
      have hlast_mem : decayRate pLast ∈ primeSqrtField P := by
        rw [hlast_eq]
        exact (primeSqrtField P).div_mem ((primeSqrtField P).neg_mem hsum_mem)
          ((primeSqrtField P).algebraMap_mem (c (Fin.last N)))
      have hpLast_not_mem : pLast ∉ P := by
        simp [P, Finset.mem_filter, Finset.mem_range]
      have hodd : Odd ((pLast * (pLast - 2)).factorization pLast) := by
        rw [factorization_prime_mul_sub_two (hprime (Fin.last N)).1 (hprime (Fin.last N)).2]
        exact odd_one
      exact sqrt_not_mem_primeSqrtField P hP (hprime (Fin.last N)).1 hpLast_not_mem hodd hlast_mem
    -- Now reduce to Fin N via IH
    rw [Fin.sum_univ_castSucc, hlast_zero, zero_smul, add_zero] at hc
    have hsub := ih (fun j : Fin N => p j.castSucc)
      (fun a b hab => hmono (Fin.castSucc_lt_castSucc_iff.mpr hab))
      (fun j => hprime j.castSucc)
    rw [Fintype.linearIndependent_iff] at hsub
    have hrest := hsub (fun j => c j.castSucc) hc
    intro i
    refine Fin.lastCases hlast_zero (fun j => hrest j) i

/-- R36 §4: The `N + 1` complex exponents `(iπ, -(π/2) λ_{p_0}, ..., -(π/2) λ_{p_{N-1}})`
are linearly independent over `ℚ`. -/
theorem exponents_linearIndependent {N : ℕ} (p : Fin N → ℕ)
    (hmono : StrictMono p) (hprime : ∀ k, (p k).Prime ∧ 2 < p k) :
    LinearIndependent ℚ (exponents p) := by
  rw [Fintype.linearIndependent_iff]
  intro c hc
  rw [Fin.sum_univ_succ] at hc
  have h1 : ∀ (q : ℚ) (w : ℂ), q • w = ((q : ℝ) : ℂ) * w := fun q w => by
    rw [Rat.smul_def]; push_cast; rfl
  simp only [h1, exponents, Fin.cons_zero, Fin.cons_succ] at hc
  have him := congrArg Complex.im hc
  have hre := congrArg Complex.re hc
  simp [Complex.im_sum, Complex.re_sum] at him hre
  have h0 : c 0 = 0 := him
  have hsum_zero : ∑ k : Fin N, (c k.succ) • decayRate (p k) = 0 := by
    have hfac : (Real.pi / 2) * ∑ k : Fin N, (c k.succ : ℝ) * decayRate (p k) = 0 := by
      rw [Finset.mul_sum, ← hre]
      exact Finset.sum_congr rfl (fun k _ => by ring)
    have hpi : Real.pi / 2 ≠ 0 := by
      have := Real.pi_pos
      linarith
    have hraw := (mul_eq_zero.mp hfac).resolve_left hpi
    simpa [Rat.smul_def] using hraw
  have hlin := decayRate_linearIndependent p hmono hprime
  rw [Fintype.linearIndependent_iff] at hlin
  have hrest := hlin (fun k => c k.succ) hsum_zero
  intro i
  exact Fin.cases h0 (fun k => hrest k) i

/-! ### Part 3: Conditional R36 §4 Schanuel Theorem -/

/-- Transcendence degree bridge: if `K ≤ ℚ(i, g_0, ..., g_{m-1}, α_0, ..., α_{r-1})`
where each `α_k` is algebraic over `ℚ` and `trdeg_ℚ K ≥ m`, then `g` is algebraically independent. -/
theorem algebraicIndependent_of_le_trdeg_alg {m r : ℕ} (g : Fin m → ℂ) (α : Fin r → ℂ)
    (hα : ∀ k, IsAlgebraic ℚ (α k)) (K : IntermediateField ℚ ℂ)
    (hK : K ≤ IntermediateField.adjoin ℚ (insert Complex.I (Set.range g ∪ Set.range α)))
    (h : (m : Cardinal) ≤ Algebra.trdeg ℚ K) : AlgebraicIndependent ℚ g := by
  let E : IntermediateField ℚ ℂ :=
    IntermediateField.adjoin ℚ (insert Complex.I (Set.range g ∪ Set.range α))
  let x : Fin m → E := fun i =>
    ⟨g i, IntermediateField.subset_adjoin _ _ (Set.mem_insert_of_mem _ (Or.inl ⟨i, rfl⟩))⟩
  have halg : Algebra.IsAlgebraic (Algebra.adjoin ℚ (Set.range x)) E := by
    refine ⟨fun y => ?_⟩
    obtain ⟨y, hy⟩ := y
    induction hy using IntermediateField.adjoin_induction with
    | mem c hc =>
      rcases hc with rfl | ⟨i, rfl⟩ | ⟨k, rfl⟩
      · have hI : IsAlgebraic ℚ (⟨Complex.I, IntermediateField.subset_adjoin _ _
            (Set.mem_insert _ _)⟩ : E) := by
          refine ⟨Polynomial.X ^ 2 + Polynomial.C 1,
            (Polynomial.monic_X_pow_add_C (1 : ℚ) (by norm_num)).ne_zero, ?_⟩
          apply Subtype.ext
          simp
        exact hI.extendScalars (algebraMap ℚ (Algebra.adjoin ℚ (Set.range x))).injective
      · exact isAlgebraic_algebraMap
          (⟨x i, Algebra.subset_adjoin ⟨i, rfl⟩⟩ : Algebra.adjoin ℚ (Set.range x))
      · obtain ⟨P, hP0, hPeval⟩ := hα k
        have hkE : IsAlgebraic ℚ (⟨α k, IntermediateField.subset_adjoin _ _
            (Set.mem_insert_of_mem _ (Or.inr ⟨k, rfl⟩))⟩ : E) := by
          refine ⟨P, hP0, ?_⟩
          apply Subtype.ext
          change E.val (Polynomial.aeval (⟨α k, _⟩ : E) P) = 0
          rw [← Polynomial.aeval_algHom_apply E.val]
          exact hPeval
        exact hkE.extendScalars (algebraMap ℚ (Algebra.adjoin ℚ (Set.range x))).injective
    | algebraMap q =>
      exact isAlgebraic_algebraMap (algebraMap ℚ (Algebra.adjoin ℚ (Set.range x)) q)
    | add a b _ _ iha ihb => exact iha.add ihb
    | inv a _ iha => exact iha.inv
    | mul a b _ _ iha ihb => exact iha.mul ihb
  have hle : Cardinal.mk (Fin m) ≤ Algebra.trdeg ℚ E := by
    rw [Cardinal.mk_fin]
    exact h.trans (trdeg_le_of_injective (IntermediateField.inclusion hK)
      (IntermediateField.inclusion_injective hK))
  have hb : IsTranscendenceBasis ℚ x :=
    Algebra.IsAlgebraic.isTranscendenceBasis_of_le_trdeg_of_finite ℚ x hle
  exact hb.1.map' (f := E.val) Subtype.val_injective

/-- Main R36 §4 Theorem (conditional on `Schanuel`):
At the physical plane `z = a` (`x = π / 2`), for any strictly increasing sequence of `N` odd primes
`p_0 < ... < p_{N-1}`, the `N + 1` real numbers `(π, A_{m_0}(π/2), ..., A_{m_{N-1}}(π/2))`
are jointly algebraically independent over `ℚ`. -/
theorem r36_schanuel_joint_algebraicIndependent (hS : Schanuel) {N : ℕ}
    (p : Fin N → ℕ) (hmono : StrictMono p) (hprime : ∀ k, (p k).Prime ∧ 2 < p k) :
    AlgebraicIndependent ℚ (generators p) := by
  have hlin := exponents_linearIndependent p hmono hprime
  have htrdeg := hS (N + 1) (exponents p) hlin
  let gC : Fin (N + 1) → ℂ := fun i => ((generators p i : ℝ) : ℂ)
  let α : Fin N → ℂ := fun k => ((decayRate (p k) : ℝ) : ℂ)
  have hα : ∀ k, IsAlgebraic ℚ (α k) := by
    intro k
    let d : ℕ := p k * (p k - 2)
    refine ⟨Polynomial.X ^ 2 - Polynomial.C (d : ℚ), ?_, ?_⟩
    · have hmon : (Polynomial.X ^ 2 - Polynomial.C (d : ℚ)).Monic := by
        simpa [sub_eq_add_neg] using
          Polynomial.monic_X_pow_add_C (-(d : ℚ)) (by norm_num : 2 ≠ 0)
      exact hmon.ne_zero
    · simp only [α, decayRate, d, map_sub, map_pow, Polynomial.aeval_X, map_natCast]
      have hsq : ((Real.sqrt (d : ℝ) : ℝ) : ℂ) ^ 2 = (d : ℂ) := by
        norm_cast
        exact Real.sq_sqrt (Nat.cast_nonneg d)
      rw [hsq, sub_self]
  have hle : IntermediateField.adjoin ℚ (Set.range (exponents p) ∪ Set.range (Complex.exp ∘ exponents p)) ≤
      IntermediateField.adjoin ℚ (insert Complex.I (Set.range gC ∪ Set.range α)) := by
    set E := IntermediateField.adjoin ℚ (insert Complex.I (Set.range gC ∪ Set.range α))
    rw [IntermediateField.adjoin_le_iff]
    have hI : Complex.I ∈ E := IntermediateField.subset_adjoin _ _ (Set.mem_insert _ _)
    have hpi : (Real.pi : ℂ) ∈ E := by
      have : gC 0 = (Real.pi : ℂ) := by simp [gC, generators]
      rw [← this]
      exact IntermediateField.subset_adjoin _ _ (Set.mem_insert_of_mem _ (Or.inl ⟨0, rfl⟩))
    rintro w (⟨i, rfl⟩ | ⟨i, rfl⟩)
    · refine Fin.cases ?_ (fun k => ?_) i
      · simp only [exponents, Fin.cons_zero]
        exact E.mul_mem hI hpi
      · simp only [exponents, Fin.cons_succ]
        have hlam : α k ∈ E :=
          IntermediateField.subset_adjoin _ _ (Set.mem_insert_of_mem _ (Or.inr ⟨k, rfl⟩))
        have hcast : ((-(Real.pi / 2) * decayRate (p k) : ℝ) : ℂ) =
            -((Real.pi : ℂ) / (2 : ℂ)) * α k := by
          simp [α]
        rw [hcast]
        exact E.mul_mem (E.neg_mem (E.div_mem hpi (E.natCast_mem 2))) hlam
    · simp only [Function.comp_apply]
      refine Fin.cases ?_ (fun k => ?_) i
      · simp only [exponents, Fin.cons_zero]
        rw [mul_comm, Complex.exp_pi_mul_I]
        exact E.neg_mem E.one_mem
      · simp only [exponents, Fin.cons_succ]
        have heq : Complex.exp ((-(Real.pi / 2) * decayRate (p k) : ℝ) : ℂ) = gC k.succ := by
          rw [← Complex.ofReal_exp]
          simp [gC, generators, amplitudeAtPiHalf, amplitude]
        rw [heq]
        exact IntermediateField.subset_adjoin _ _ (Set.mem_insert_of_mem _ (Or.inl ⟨k.succ, rfl⟩))
  have hindC : AlgebraicIndependent ℚ gC :=
    algebraicIndependent_of_le_trdeg_alg gC α hα _ hle htrdeg
  -- Descend algebraic independence from ℂ to ℝ along Complex.ofReal
  rw [algebraicIndependent_iff] at hindC ⊢
  intro f hf
  apply hindC f
  have hcomp : Complex.ofRealHom.comp (algebraMap ℚ ℝ) = algebraMap ℚ ℂ := by
    ext q
    simp
  have hmap : MvPolynomial.aeval gC f = Complex.ofReal (MvPolynomial.aeval (generators p) f) := by
    simp only [MvPolynomial.aeval_def, gC, ← hcomp]
    exact (MvPolynomial.hom_eval₂ f (algebraMap ℚ ℝ) Complex.ofRealHom (generators p)).symm
  rw [hmap, hf]
  exact Complex.ofReal_zero

/-- Concrete 3-mode corollary (`p = ![3, 5, 7]`): `(π, A_1(π/2), A_2(π/2), A_3(π/2))`
are jointly algebraically independent over `ℚ` under Schanuel's conjecture. -/
theorem r36_schanuel_first_three (hS : Schanuel) :
    AlgebraicIndependent ℚ (generators (![3, 5, 7] : Fin 3 → ℕ)) := by
  apply r36_schanuel_joint_algebraicIndependent hS ![3, 5, 7]
  · intro i j hij
    fin_cases i <;> fin_cases j <;> simp_all
  · intro k
    fin_cases k <;> decide

/-- R36 §§2–3 at any nonzero algebraic position `x : ℝ` (derived via `Schanuel`,
since Mathlib `d13f23b7` currently ships only `Lindemann/AnalyticalPart.lean` rather than
the full classical Lindemann–Weierstrass theorem):
`(A_{m_0}(x), ..., A_{m_{N-1}}(x))` are jointly algebraically independent over `ℚ`. -/
theorem r36_schanuel_algebraic_x (hS : Schanuel) {N : ℕ} {x : ℝ}
    (hx0 : x ≠ 0) (hxalg : IsAlgebraic ℚ (x : ℂ))
    (p : Fin N → ℕ) (hmono : StrictMono p) (hprime : ∀ k, (p k).Prime ∧ 2 < p k) :
    AlgebraicIndependent ℚ (fun k : Fin N => amplitude x (p k)) := by
  let z : Fin N → ℂ := fun k => ((-x * decayRate (p k) : ℝ) : ℂ)
  have hlin : LinearIndependent ℚ z := by
    rw [Fintype.linearIndependent_iff]
    intro c hc
    have h1 : ∀ (q : ℚ) (w : ℂ), q • w = ((q : ℝ) : ℂ) * w := fun q w => by
      rw [Rat.smul_def]; push_cast; rfl
    simp only [h1, z] at hc
    have hre := congrArg Complex.re hc
    simp [Complex.re_sum] at hre
    have hfac : x * ∑ k : Fin N, (c k : ℝ) * decayRate (p k) = 0 := by
      rw [Finset.mul_sum, ← hre]
      exact Finset.sum_congr rfl (fun k _ => by ring)
    have hraw := (mul_eq_zero.mp hfac).resolve_left hx0
    have hdec := decayRate_linearIndependent p hmono hprime
    rw [Fintype.linearIndependent_iff] at hdec
    exact hdec c (by simpa [Rat.smul_def] using hraw)
  have htrdeg := hS N z hlin
  let gC : Fin N → ℂ := fun k => ((amplitude x (p k) : ℝ) : ℂ)
  have hα : ∀ k : Fin N, IsAlgebraic ℚ (z k) := by
    intro k
    let d : ℕ := p k * (p k - 2)
    have hlam : IsAlgebraic ℚ ((decayRate (p k) : ℝ) : ℂ) := by
      refine ⟨Polynomial.X ^ 2 - Polynomial.C (d : ℚ), ?_, ?_⟩
      · have hmon : (Polynomial.X ^ 2 - Polynomial.C (d : ℚ)).Monic := by
          simpa [sub_eq_add_neg] using
            Polynomial.monic_X_pow_add_C (-(d : ℚ)) (by norm_num : 2 ≠ 0)
        exact hmon.ne_zero
      · simp only [decayRate, d, map_sub, map_pow, Polynomial.aeval_X, map_natCast]
        have hsq : ((Real.sqrt (d : ℝ) : ℝ) : ℂ) ^ 2 = (d : ℂ) := by
          norm_cast
          exact Real.sq_sqrt (Nat.cast_nonneg d)
        rw [hsq, sub_self]
    have hzeq : z k = -(x : ℂ) * ((decayRate (p k) : ℝ) : ℂ) := by
      simp [z]
    rw [hzeq]
    exact hxalg.neg.mul hlam
  have hle : IntermediateField.adjoin ℚ (Set.range z ∪ Set.range (Complex.exp ∘ z)) ≤
      IntermediateField.adjoin ℚ (insert Complex.I (Set.range gC ∪ Set.range z)) := by
    rw [IntermediateField.adjoin_le_iff]
    rintro w (⟨k, rfl⟩ | ⟨k, rfl⟩)
    · exact IntermediateField.subset_adjoin _ _ (Set.mem_insert_of_mem _ (Or.inr ⟨k, rfl⟩))
    · simp only [Function.comp_apply, z]
      rw [← Complex.ofReal_exp]
      exact IntermediateField.subset_adjoin _ _ (Set.mem_insert_of_mem _ (Or.inl ⟨k, rfl⟩))
  have hindC : AlgebraicIndependent ℚ gC :=
    algebraicIndependent_of_le_trdeg_alg gC z hα _ hle htrdeg
  rw [algebraicIndependent_iff] at hindC ⊢
  intro f hf
  apply hindC f
  have hcomp : Complex.ofRealHom.comp (algebraMap ℚ ℝ) = algebraMap ℚ ℂ := by
    ext q
    simp
  have hmap : MvPolynomial.aeval gC f = Complex.ofReal (MvPolynomial.aeval (fun k => amplitude x (p k)) f) := by
    simp only [MvPolynomial.aeval_def, gC, ← hcomp]
    exact (MvPolynomial.hom_eval₂ f (algebraMap ℚ ℝ) Complex.ofRealHom (fun k => amplitude x (p k))).symm
  rw [hmap, hf]
  exact Complex.ofReal_zero

end R36Waveguide
