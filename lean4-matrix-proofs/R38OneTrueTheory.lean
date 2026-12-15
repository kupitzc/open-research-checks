/-
R38 Formalization: The One True Theory — What a Distinction Must Survive
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25174966 (v1.1),
plus an all-orders generalization of §2 from AG(2, 5) to every finite affine plane AG(2, F).

Provenance: Drafted and compiled by Neon (Gemini) under Colin N. Kupitz's direction and
explicit Neon-Colin public-release authorization (14 December 2026). On 15 December 2026 Claude
(Anthropic) strengthened `ag2_fiber_value_of_deletion` at Colin's direction, adding attainment and
the no-deletion baseline to the earlier upper bound. Internal blind P3
audit repairs applied; independent cross-family P3 and human line-by-line audit explicitly
open and requested.

What this file proves (with zero `sorry` and standard axioms only):
1. §1 & §4 Operational Quotient, Compression, Refinement, Blind-Label Collapse & Updates (Props. 1–2):
   - `exact_compression_iff` (§1 Prop. 1A, for `[Nonempty H]`): a deterministic summary `s : H → S`
     recovers every transcript law `K_p` iff the canonical quotient `stateQuot K` factors through `s`.
   - `menu_refinement_surjection` (§1 Prop. 1B): for `P₁ ⊆ P₂`, forgetting extra protocols gives
     a commuting surjection from `P₂`-classes onto `P₁`-classes.
   - `coarsest_exact_unique_equiv` (§1 Prop. 1C): any two coarsest exact summaries are in bijection
     commuting with the summary maps.
   - `inaccessible_label_quotient_equiv` (§4 "Two axes of description"): appending an observation-blind
     label `L` (`[Nonempty L]`) leaves the operational quotient equivalent to `H/≡`.
   - `sequential_update_preserves_equiv` (§1 Prop. 2, single-branch step): menu-equivalent histories (`stateQuot K h₁ =
     stateQuot K h₂`) with positive one-step probability `K oneStep h₁ y₀ > 0` yield continuation-
     equivalent extended histories (`stateQuot Kcont (extend h₁) = stateQuot Kcont (extend h₂)`).
2. §2 All-Orders Finite Affine Plane Theorems AG(2, F) (Upgrading AG(2, 5) to Every Finite Field F):
   - `ag2_total_lines_card`, `ag2_linesThrough_card`: exact `q(q+1)` lines, degree `q+1` per point.
   - `ag2_two_points_unique_line`: any two distinct points determine a unique line.
   - `ag2_outsider_has_free_line` & `ag2_le_q_unique_recovery`: every subset `S₁` of size `≤ q`
     is uniquely recovered from its line mask among ALL subsets `S₂ ⊆ AG(2, F)` (no size cap on `S₂`).
   - `ag2_deletion_changes_mask_iff`: for any `(q+1)`-subset `S`, `lineMask (S.erase p) = lineMask S ↔ p ∉ S`.
   - `ag2_deletion_outcome_count`: for any ambiguity fiber `G` of `(q+1)`-subsets sharing mask `R`
     and any deletion point `p` in `d` members, proves injectivity on `hitG`, `R ∉ hitG.image f`,
     and exact post-deletion outcome count `d + 1_{d < |G|}`.
   - `ag2_ambiguous_pair_at_q_plus_one`: sharp threshold at size `q+1` over EVERY finite field `F` —
     explicit distinct `(q+1)`-subsets with identical line masks of exact cardinality `q² + 2`,
     immune to ALL passive additions, yet separated by deleting `(0, 0)` on horizontal line `y = 0`.
   - `ag2_fiber_value_of_deletion`: on any `k`-member ambiguity fiber with the deletion point in
     `d < k` members, the best deterministic decoder names `1` member before the deletion and `d + 1`
     after it (upper bound and attainment both proved), so one deletion is worth exactly `d / k`.
   - `ag25_special_case`: instantiates `F = ZMod 5` (30 lines, degree 6, and the explicit 27-line
     hand-checkable pair `S₀, S₁` separated by deleting `(0, 0)`).
3. §3 & §3–4 Physics Capacity Floor, Apparent Last Tick, Relativity, Planck Floor,
   Einstein's Grain-for-Time & Contradoxy:
   - `capacity_bound_floor` (§3 abstract trace reduction) & `classical_capacity_bound_floor`
     (§3 finite `d`-symbol channel + randomized decoder proof from first principles):
     `M (1 - ε) ≤ d` and `M ≤ ⌊d / (1 - ε)⌋`.
   - `apparent_last_tick_subluminal` (§3): defines `p(t) = T(1 - e^{-t/T})`, `s(t) = (t + p(t))/2`,
     `X(t) = c(t - p(t))/2`, proves genuine `HasDerivAt` for `p`, `s`, `X`, derives
     `deriv X t / deriv s t = c(1 - p'(t))/(1 + p'(t))`, proves `0 ≤ p(t) < T`, `p(t) → T`, and
     strictly subluminal mirror speed `0 ≤ v(t) < c` for every finite `t ≥ 0`.
   - `lorentz_interval_invariant` & `twin_clocks_exact` (§3): spacetime interval invariance
     `c² Δt'² - Δx'² = c² Δt² - Δx²` for `|v| < c`, and exact proper time `10 √(1 - 0.6²) = 8`.
   - `planck_floor_optimal` (§3, dropping O(1) factors): `√(ℏG/c⁵) ≤ max(ℏ/E, GE/c⁵)` for all `E > 0`,
     with exact equality attained at `E = √(ℏc⁵/G)`.
   - `grain_vs_phase_bin_double_mass` (§3): identical phase staircase at mass ratio `r = 1`, strict
     phase separation at `r = 2, x = 3/4`, and strict spin-up probability separation
     `(1 + sin φ_proper)/2 < (1 + sin φ_bin)/2` whenever `0 < b < π`.
   - `contradoxy_photon_identities` (§3–4): valid distribution `P(±1|φ) = (1 ± cos φ)/2`,
     expectation `cos φ`, plus formalization extensions: variance `sin² φ`, genuine `HasDerivAt`
     for `pPlus`/`pMinus`, and exact Fisher information `(deriv pPlus φ)²/pPlus φ + (deriv pMinus φ)²/pMinus φ = 1`.
4. §5–§7 Error Budget for "Mostly", Blackwell Monotonicity, Multi-Hop Drift & Compression Limit:
   - `tvDist_eq_max_event` (§5): proves `(1/2) ∑ |P - Q|` equals the variational event maximum
     `max_A |∑_{ω∈A} P ω - ∑_{ω∈A} Q ω|`, attained at `{ω | Q ω ≤ P ω}`.
   - `tv_bounded_expectation_diff` (§5): `|E_P[f] - E_Q[f]| ≤ TV(P, Q)` for `f : Ω → [0, 1]`.
   - `tv_decision_guarantee_and_excess_risk` (§5): for any randomized (hence also deterministic)
     decision rule on `[0, 1]` loss under uniform TV `≤ η`, expected-loss error is `≤ η` and
     excess true risk of any approximate-optimal rule is `≤ 2η`.
   - `tv_threshold_not_transitive` (§5): Bernoulli `(0, ε, 2ε)` (`0 < ε < 1/2`) are valid
     distributions breaking positive-tolerance transitivity (`TV(0, ε) = TV(ε, 2ε) = ε < 2ε = TV(0, 2ε)`).
   - `blackwell_postprocessing_monotone` (§5): Markov post-processing `M` preserves `IsProb`,
     exactly simulates every rule `σ'` on `W'` via `σ(w, a) = ∑ M(w, w') σ'(w', a)` with identical
     Bayes risk, and cannot lower any lower bound on optimal Bayes risk.
   - `anchored_menu_multihop_drift` (§6): along any `k`-hop relay chain on a fixed anchored menu
     `Menu`, end-to-end TV distance satisfies `∀ p : Menu, TV(P p 0, P p k) ≤ min(1, ∑ η_j)`.
   - `unlimited_compression_counterexample` (§7): reading any coordinate of `Fin n → Bool` makes
     `stateQuot K` injective, so no summary into `< 2^n` symbols can be exact.

Scope note: Formalizes R38 v1.1's mathematical theorems and proves an all-orders AG(2, F) upgrade;
does not replay the 177,100-subset exhaustive AG(2, 5) frequency table inside Lean's kernel
(that finite enumeration remains verified by `living-point-check.py`), and does not assert
empirical or metaphysical theses (physical floor, ontological completeness, cross-domain breadth).
-/
import Mathlib.Analysis.SpecialFunctions.Trigonometric.Basic
import Mathlib.Analysis.SpecialFunctions.Trigonometric.Deriv
import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Algebra.Field.ZMod
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.NormNum

open BigOperators

namespace R38OneTrueTheory

/-! ## Part I: §1 & §4 Operational Quotient, Compression, Refinement & Updates (Props. 1–2) -/

section OperationalQuotient

variable {H P Law : Type*}

/-- Menu-indexed operational equivalence: two histories agree iff they induce the same
transcript law for every protocol `p` in the declared menu `P`. -/
def equivMenu (K : P → H → Law) : Setoid H where
  r h₁ h₂ := ∀ p : P, K p h₁ = K p h₂
  iseqv :=
    { refl := fun _ _ => rfl
      symm := fun h p => (h p).symm
      trans := fun h₁ h₂ p => (h₁ p).trans (h₂ p) }

/-- Canonical operational state ("living point") `q(h) = [h]_P`. -/
def stateQuot (K : P → H → Law) (h : H) : Quotient (equivMenu K) :=
  Quotient.mk (equivMenu K) h

/-- A deterministic summary `s : H → S` is exact for menu `P` when every transcript law `K_p`
can be recovered as a function of `s(h)`. -/
def IsExactSummary (K : P → H → Law) {S : Type*} (s : H → S) : Prop :=
  ∀ p : P, ∃ f : S → Law, ∀ h : H, K p h = f (s h)

/-- **R38 §1 Proposition 1 (Part A: Exact compression).** For a nonempty history space `H`,
a deterministic summary `s : H → S` recovers every transcript law iff the canonical quotient
`stateQuot K` factors through `s`. -/
theorem exact_compression_iff [Nonempty H] (K : P → H → Law) {S : Type*} (s : H → S) :
    IsExactSummary K s ↔ ∃ g : S → Quotient (equivMenu K), ∀ h : H, stateQuot K h = g (s h) := by
  classical
  constructor
  · intro hexact
    let h₀ : H := Classical.arbitrary H
    let g : S → Quotient (equivMenu K) := fun x =>
      if hx : ∃ h : H, s h = x then stateQuot K hx.choose else stateQuot K h₀
    refine ⟨g, fun h => ?_⟩
    have hx : ∃ h' : H, s h' = s h := ⟨h, rfl⟩
    simp only [g, hx, ↓reduceDIte]
    apply Quotient.sound
    intro p
    rcases hexact p with ⟨f, hf⟩
    rw [hf h, hf hx.choose, hx.choose_spec]
  · rintro ⟨g, hg⟩ p
    let KpLift : Quotient (equivMenu K) → Law :=
      Quotient.lift (K p) (fun _ _ hEq => hEq p)
    refine ⟨fun x => KpLift (g x), fun h => ?_⟩
    dsimp only
    rw [← hg h]
    rfl

/-- **R38 §1 Proposition 1 (Part B: Menu refinement).** Enlarging the protocol menu `P₁ ⊆ P₂`
yields a commuting surjection from `P₂`-classes onto `P₁`-classes. -/
theorem menu_refinement_surjection (K : P → H → Law) (P₁ P₂ : Set P) (hsub : P₁ ⊆ P₂) :
    ∃ forget : Quotient (equivMenu (fun p : P₂ => K p.1)) →
               Quotient (equivMenu (fun p : P₁ => K p.1)),
      (∀ h : H, forget (stateQuot (fun p : P₂ => K p.1) h) =
                stateQuot (fun p : P₁ => K p.1) h) ∧
      Function.Surjective forget := by
  let K₁ : P₁ → H → Law := fun p => K p.1
  let K₂ : P₂ → H → Law := fun p => K p.1
  let forget : Quotient (equivMenu K₂) → Quotient (equivMenu K₁) :=
    Quotient.lift (stateQuot K₁) (fun h₁ h₂ hEq => by
      apply Quotient.sound
      intro p
      exact hEq ⟨p.1, hsub p.2⟩)
  refine ⟨forget, fun _ => rfl, ?_⟩
  intro q
  rcases Quotient.exists_rep q with ⟨h, rfl⟩
  exact ⟨stateQuot K₂ h, rfl⟩

/-- A coarsest exact summary: exact, surjective onto `S`, and identifying all menu-equivalent
histories. -/
def IsCoarsestExact (K : P → H → Law) {S : Type*} (s : H → S) : Prop :=
  IsExactSummary K s ∧ Function.Surjective s ∧
  ∀ h₁ h₂ : H, (∀ p : P, K p h₁ = K p h₂) → s h₁ = s h₂

/-- **R38 §1 Proposition 1 (Part C: Uniqueness up to relabeling).** Any two coarsest exact
summaries are in bijection commuting with the summary maps. -/
theorem coarsest_exact_unique_equiv (K : P → H → Law) {S₁ S₂ : Type*}
    (s₁ : H → S₁) (s₂ : H → S₂)
    (h₁ : IsCoarsestExact K s₁) (h₂ : IsCoarsestExact K s₂) :
    ∃ e : S₁ ≃ S₂, ∀ h : H, e (s₁ h) = s₂ h := by
  classical
  have hcompat₁₂ : ∀ a b : H, s₁ a = s₁ b → s₂ a = s₂ b := by
    intro a b hab
    apply h₂.2.2
    intro p
    rcases h₁.1 p with ⟨f, hf⟩
    rw [hf a, hf b, hab]
  have hcompat₂₁ : ∀ a b : H, s₂ a = s₂ b → s₁ a = s₁ b := by
    intro a b hab
    apply h₁.2.2
    intro p
    rcases h₂.1 p with ⟨f, hf⟩
    rw [hf a, hf b, hab]
  let toFun : S₁ → S₂ := fun x => s₂ (h₁.2.1 x).choose
  let invFun : S₂ → S₁ := fun y => s₁ (h₂.2.1 y).choose
  have hto : ∀ h : H, toFun (s₁ h) = s₂ h := fun h =>
    hcompat₁₂ _ h (h₁.2.1 (s₁ h)).choose_spec
  have hinv : ∀ h : H, invFun (s₂ h) = s₁ h := fun h =>
    hcompat₂₁ _ h (h₂.2.1 (s₂ h)).choose_spec
  refine ⟨⟨toFun, invFun, ?_, ?_⟩, hto⟩
  · intro x
    rcases h₁.2.1 x with ⟨h, rfl⟩
    rw [hto h, hinv h]
  · intro y
    rcases h₂.2.1 y with ⟨h, rfl⟩
    rw [hinv h, hto h]

/-- **R38 §4 Inaccessible-label collapse ("Two axes of description").** Appending an arbitrary
observation-blind label `L` (`H × L`, e.g., an inaccessible binary bit doubling the written state
space) produces an operational quotient canonically equivalent to `H/≡`. -/
noncomputable def inaccessible_label_quotient_equiv (K : P → H → Law) (L : Type*) [Nonempty L] :
    Quotient (equivMenu (fun (p : P) (hl : H × L) => K p hl.1)) ≃
    Quotient (equivMenu K) where
  toFun := Quotient.lift (fun hl => stateQuot K hl.1) (fun _ _ hEq => Quotient.sound hEq)
  invFun := Quotient.lift (fun h => stateQuot (fun p hl => K p hl.1) (h, Classical.arbitrary L))
    (fun _ _ hEq => @Quotient.sound (H × L) (equivMenu (fun p hl => K p hl.1)) _ _ hEq)
  left_inv q := by
    rcases Quotient.exists_rep q with ⟨⟨h, l⟩, rfl⟩
    exact Quotient.sound (fun _ => rfl)
  right_inv q := by
    rcases Quotient.exists_rep q with ⟨h, rfl⟩
    rfl

/-- **R38 §1 Proposition 2 (Sequential / Bayesian update preservation), single-branch step.**
This is the cancellation step for one fixed extension map `extend` and one observed outcome `y₀`.
It does not quantify over actions or outcomes, and no finite-horizon induction is formalized.
Given a protocol menu `P` containing the one-step experiment `oneStep : P` and composite
continuations `compose : P' → P` whose joint laws factor consistently with conditioning
`K (compose p') h e = K oneStep h y₀ * Kcont p' (extend h) e`, any two menu-equivalent histories
(`stateQuot K h₁ = stateQuot K h₂`) with strictly positive probability `K oneStep h₁ y₀ > 0`
lead to continuation-equivalent extended histories (`stateQuot Kcont (extend h₁) =
stateQuot Kcont (extend h₂)`). -/
theorem sequential_update_preserves_equiv {P' E : Type*}
    (K : P → H → E → ℝ)
    (oneStep : P) (compose : P' → P) (y₀ : E)
    (extend : H → H)
    (Kcont : P' → H → E → ℝ)
    (hcons : ∀ (h : H) (p' : P') (e : E),
      K (compose p') h e = K oneStep h y₀ * Kcont p' (extend h) e)
    (h₁ h₂ : H)
    (heq : stateQuot K h₁ = stateQuot K h₂)
    (hpos : 0 < K oneStep h₁ y₀) :
    stateQuot Kcont (extend h₁) = stateQuot Kcont (extend h₂) := by
  have hall : ∀ p : P, K p h₁ = K p h₂ := Quotient.exact heq
  have hstep : K oneStep h₁ y₀ = K oneStep h₂ y₀ := congrFun (hall oneStep) y₀
  apply Quotient.sound
  intro p'
  funext e
  have hcomp : K (compose p') h₁ e = K (compose p') h₂ e := congrFun (hall (compose p')) e
  have hmul : K oneStep h₁ y₀ * Kcont p' (extend h₁) e =
              K oneStep h₁ y₀ * Kcont p' (extend h₂) e := by
    calc K oneStep h₁ y₀ * Kcont p' (extend h₁) e
        = K (compose p') h₁ e := (hcons h₁ p' e).symm
      _ = K (compose p') h₂ e := hcomp
      _ = K oneStep h₂ y₀ * Kcont p' (extend h₂) e := hcons h₂ p' e
      _ = K oneStep h₁ y₀ * Kcont p' (extend h₂) e := by rw [hstep]
  exact mul_left_cancel₀ (ne_of_gt hpos) hmul

end OperationalQuotient

/-! ## Part II: §2 All-Orders Finite Affine Plane Theorems AG(2, F)

R38 §2 studies six-point subsets of `AG(2, 5)` and explicitly notes that its Python check
verifies the `q = 5` instance without establishing an all-orders theorem. Below we prove
the sharp passive/active recovery theorems universally over EVERY finite field `F` of order `q`:
- Every point lies on `q + 1` of the `q(q + 1)` lines, and distinct points share a unique line.
- Every subset `S₁` of size `≤ q` is uniquely recovered from its line mask among ALL subsets
  `S₂ ⊆ AG(2, F)` (`ag2_le_q_unique_recovery`).
- For every `(q + 1)`-subset `S`, deleting `p` changes the mask iff `p ∈ S`
  (`ag2_deletion_changes_mask_iff`).
- For every ambiguity fiber `G` of `(q + 1)`-subsets sharing mask `R`, deleting `p` gives
  injectivity on `hitG`, `R ∉ hitG.image f`, and exact outcome count `d + 1_{d < |G|}`
  (`ag2_deletion_outcome_count`).
- At size `q + 1`, distinct sources with identical line masks of exact cardinality `q² + 2`
  (immune to ALL passive additions, yet separated by one deletion) ALWAYS exist over every
  finite field `F` (`ag2_ambiguous_pair_at_q_plus_one`).
- Exact uniform-prior value of deletion on any `k`-member ambiguity fiber hitting `d < k`
  members is `d / k`, with attainment proved before and after the deletion
  (`ag2_fiber_value_of_deletion`).
-/

section AffinePlaneAllOrders

/-- Explicit lines of the affine plane `AG(2, F)`: vertical `x = c` and nonvertical `y = m x + b`. -/
inductive AffineLine (F : Type*)
  | vertical (c : F)
  | nonvertical (m b : F)
  deriving DecidableEq

/-- Canonical equivalence `AffineLine F ≃ F ⊕ (F × F)` giving `Fintype (AffineLine F)`. -/
def affineLineEquiv (F : Type*) : AffineLine F ≃ F ⊕ (F × F) where
  toFun
    | .vertical c => Sum.inl c
    | .nonvertical m b => Sum.inr (m, b)
  invFun
    | Sum.inl c => .vertical c
    | Sum.inr (m, b) => .nonvertical m b
  left_inv
    | .vertical _ => rfl
    | .nonvertical _ _ => rfl
  right_inv
    | Sum.inl _ => rfl
    | Sum.inr (_, _) => rfl

instance instFintypeAffineLine (F : Type*) [Fintype F] : Fintype (AffineLine F) :=
  Fintype.ofEquiv (F ⊕ (F × F)) (affineLineEquiv F).symm

/-- Incidence relation between a point `(x, y) : F × F` and a line of `AG(2, F)`. -/
def incident {F : Type*} [Ring F] (p : F × F) : AffineLine F → Prop
  | .vertical c => p.1 = c
  | .nonvertical m b => p.2 = m * p.1 + b

instance instDecidableIncident {F : Type*} [Ring F] [DecidableEq F]
    (p : F × F) (ℓ : AffineLine F) : Decidable (incident p ℓ) := by
  cases ℓ with
  | vertical c => exact inferInstanceAs (Decidable (p.1 = c))
  | nonvertical m b => exact inferInstanceAs (Decidable (p.2 = m * p.1 + b))

/-- Total number of lines in `AG(2, F)` is `q(q + 1)` where `q = |F|`. -/
theorem ag2_total_lines_card (F : Type*) [Fintype F] :
    Fintype.card (AffineLine F) = Fintype.card F * (Fintype.card F + 1) := by
  rw [Fintype.card_congr (affineLineEquiv F), Fintype.card_sum, Fintype.card_prod]
  ring

/-- The set of all lines in `AG(2, F)` incident to a point `p`. -/
def linesThrough {F : Type*} [Ring F] [Fintype F] [DecidableEq F]
    (p : F × F) : Finset (AffineLine F) :=
  Finset.univ.filter (fun ℓ => incident p ℓ)

/-- The occupied-line record (mask) of a finite point source `S ⊆ AG(2, F)`. -/
def lineMask {F : Type*} [Ring F] [Fintype F] [DecidableEq F]
    (S : Finset (F × F)) : Finset (AffineLine F) :=
  S.biUnion linesThrough

lemma mem_linesThrough {F : Type*} [Ring F] [Fintype F] [DecidableEq F]
    {p : F × F} {ℓ : AffineLine F} :
    ℓ ∈ linesThrough p ↔ incident p ℓ := by
  simp [linesThrough]

lemma mem_lineMask {F : Type*} [Ring F] [Fintype F] [DecidableEq F]
    {S : Finset (F × F)} {ℓ : AffineLine F} :
    ℓ ∈ lineMask S ↔ ∃ p ∈ S, incident p ℓ := by
  simp [lineMask, mem_linesThrough]

lemma lineMask_union {F : Type*} [Ring F] [Fintype F] [DecidableEq F]
    (S T : Finset (F × F)) :
    lineMask (S ∪ T) = lineMask S ∪ lineMask T := by
  simp only [lineMask, Finset.union_biUnion]

/-- Every point of `AG(2, F)` lies on exactly `|F| + 1` lines. -/
theorem ag2_linesThrough_card {F : Type*} [Ring F] [Fintype F] [DecidableEq F]
    (p : F × F) :
    (linesThrough p).card = Fintype.card F + 1 := by
  let nonvert : Finset (AffineLine F) :=
    Finset.univ.image (fun m : F => AffineLine.nonvertical m (p.2 - m * p.1))
  have hEq : linesThrough p = insert (AffineLine.vertical p.1) nonvert := by
    ext ℓ
    simp only [mem_linesThrough, Finset.mem_insert, nonvert, Finset.mem_image, Finset.mem_univ,
      true_and]
    cases ℓ with
    | vertical c =>
      simp [incident, eq_comm]
    | nonvertical m b =>
      simp only [incident, reduceCtorEq, false_or, AffineLine.nonvertical.injEq]
      constructor
      · intro h
        exact ⟨m, rfl, (eq_sub_iff_add_eq'.mpr h.symm).symm⟩
      · rintro ⟨m', rfl, hb⟩
        rw [← hb, add_sub_cancel]
  have hnotmem : AffineLine.vertical p.1 ∉ nonvert := by
    simp [nonvert]
  have hinj : Function.Injective (fun m : F => AffineLine.nonvertical m (p.2 - m * p.1)) := by
    intro m₁ m₂ h
    injection h
  rw [hEq, Finset.card_insert_of_notMem hnotmem, Finset.card_image_of_injective _ hinj,
    Finset.card_univ]

/-- Over any field `F`, any two distinct points of `AG(2, F)` determine a unique line. -/
theorem ag2_two_points_unique_line {F : Type*} [Field F]
    (p₁ p₂ : F × F) (hne : p₁ ≠ p₂) :
    ∃! ℓ : AffineLine F, incident p₁ ℓ ∧ incident p₂ ℓ := by
  by_cases hx : p₁.1 = p₂.1
  · have hy : p₁.2 ≠ p₂.2 := fun h => hne (Prod.ext hx h)
    refine ⟨AffineLine.vertical p₁.1, ⟨rfl, hx.symm⟩, ?_⟩
    intro ℓ ⟨h₁, h₂⟩
    cases ℓ with
    | vertical c =>
      exact congrArg AffineLine.vertical h₁.symm
    | nonvertical m b =>
      exfalso
      apply hy
      simp only [incident] at h₁ h₂
      rw [h₁, h₂, hx]
  · have hdx : p₂.1 - p₁.1 ≠ 0 := sub_ne_zero.mpr (Ne.symm hx)
    let m : F := (p₂.2 - p₁.2) / (p₂.1 - p₁.1)
    let b : F := p₁.2 - m * p₁.1
    refine ⟨AffineLine.nonvertical m b, ⟨?_, ?_⟩, ?_⟩
    · simp only [incident, b]; ring
    · simp only [incident, b, m]
      field_simp [hdx]
      ring
    · intro ℓ ⟨h₁, h₂⟩
      cases ℓ with
      | vertical c =>
        simp only [incident] at h₁ h₂
        exact False.elim (hx (h₁.trans h₂.symm))
      | nonvertical m' b' =>
        simp only [incident] at h₁ h₂
        have hm' : m' = m := by
          have hsub : p₂.2 - p₁.2 = m' * (p₂.1 - p₁.1) := by
            rw [h₁, h₂]; ring
          dsimp only [m]
          rw [hsub, mul_div_cancel_right₀ _ hdx]
        have hb' : b' = b := by
          dsimp only [b]
          rw [← hm', h₁]; ring
        rw [hm', hb']

/-- **All-Orders Pigeonhole Lemma:** Over every finite field `F`, for any point set `S` with
`|S| ≤ |F|` and any outsider `x ∉ S`, there is a line through `x` disjoint from `S`. -/
theorem ag2_outsider_has_free_line {F : Type*} [Field F] [Fintype F] [DecidableEq F]
    (S : Finset (F × F)) (hcard : S.card ≤ Fintype.card F) (x : F × F) (hx : x ∉ S) :
    ∃ ℓ : AffineLine F, incident x ℓ ∧ ℓ ∉ lineMask S := by
  classical
  let hit : Finset (AffineLine F) := (linesThrough x).filter (fun ℓ => ℓ ∈ lineMask S)
  let lineTo : F × F → AffineLine F := fun s =>
    if hs : s = x then AffineLine.vertical x.1
    else (ag2_two_points_unique_line x s (Ne.symm hs)).choose
  have hsub : hit ⊆ S.image lineTo := by
    intro ℓ hℓ
    simp only [hit, Finset.mem_filter, mem_linesThrough, mem_lineMask] at hℓ
    rcases hℓ with ⟨hincx, ⟨s, hsS, hincs⟩⟩
    have hsne : s ≠ x := fun h => hx (h ▸ hsS)
    refine Finset.mem_image.mpr ⟨s, hsS, ?_⟩
    have huniq := (ag2_two_points_unique_line x s (Ne.symm hsne)).choose_spec
    simp only [lineTo, hsne, ↓reduceDIte]
    exact (huniq.2 ℓ ⟨hincx, hincs⟩).symm
  have hlt : hit.card < (linesThrough x).card := by
    calc hit.card ≤ (S.image lineTo).card := Finset.card_le_card hsub
      _ ≤ S.card := Finset.card_image_le
      _ ≤ Fintype.card F := hcard
      _ < Fintype.card F + 1 := Nat.lt_succ_self _
      _ = (linesThrough x).card := (ag2_linesThrough_card x).symm
  have hne : hit ≠ linesThrough x := fun h => ne_of_lt hlt (congrArg Finset.card h)
  have hssub : hit ⊂ linesThrough x :=
    Finset.ssubset_iff_subset_ne.mpr ⟨Finset.filter_subset _ _, hne⟩
  rcases Finset.exists_of_ssubset hssub with ⟨ℓ, hℓmem, hℓnot⟩
  refine ⟨ℓ, (mem_linesThrough.mp hℓmem), ?_⟩
  intro hmask
  exact hℓnot (Finset.mem_filter.mpr ⟨hℓmem, hmask⟩)

/-- **All-Orders Exact Passive Recovery Theorem:** Over every finite field `F` of order `q`,
any subset `S₁` of `AG(2, F)` with `|S₁| ≤ q` is uniquely recovered from its line mask among
**all** subsets `S₂ ⊆ AG(2, F)` (with no cardinality assumption on `S₂`). -/
theorem ag2_le_q_unique_recovery {F : Type*} [Field F] [Fintype F] [DecidableEq F]
    (S₁ S₂ : Finset (F × F))
    (h₁ : S₁.card ≤ Fintype.card F)
    (hmask : lineMask S₁ = lineMask S₂) :
    S₁ = S₂ := by
  have hsub21 : S₂ ⊆ S₁ := by
    intro x hx₂
    by_contra hx₁
    rcases ag2_outsider_has_free_line S₁ h₁ x hx₁ with ⟨ℓ, hinc, hnot⟩
    apply hnot
    rw [hmask]
    exact mem_lineMask.mpr ⟨x, hx₂, hinc⟩
  have h₂ : S₂.card ≤ Fintype.card F := le_trans (Finset.card_le_card hsub21) h₁
  have hsub12 : S₁ ⊆ S₂ := by
    intro x hx₁
    by_contra hx₂
    rcases ag2_outsider_has_free_line S₂ h₂ x hx₂ with ⟨ℓ, hinc, hnot⟩
    apply hnot
    rw [← hmask]
    exact mem_lineMask.mpr ⟨x, hx₁, hinc⟩
  exact Finset.Subset.antisymm hsub12 hsub21

/-- **All-Orders Deletion-Change Criterion:** For any `(q + 1)`-subset `S` of `AG(2, F)`,
deleting a point `p` leaves the line mask unchanged if and only if `p ∉ S`. -/
theorem ag2_deletion_changes_mask_iff {F : Type*} [Field F] [Fintype F] [DecidableEq F]
    (S : Finset (F × F)) (hcard : S.card = Fintype.card F + 1) (p : F × F) :
    lineMask (S.erase p) = lineMask S ↔ p ∉ S := by
  constructor
  · intro heq hp
    have hcard' : (S.erase p).card ≤ Fintype.card F := by
      rw [Finset.card_erase_of_mem hp, hcard]
      exact Nat.le_refl _
    rcases ag2_outsider_has_free_line (S.erase p) hcard' p (Finset.notMem_erase p S) with
      ⟨ℓ, hinc, hnot⟩
    apply hnot
    rw [heq]
    exact mem_lineMask.mpr ⟨p, hp, hinc⟩
  · intro hnot
    rw [Finset.erase_eq_of_notMem hnot]

/-- **All-Orders Universal Deletion Outcome Theorem (R38 §2 Upgrade):**
Over EVERY finite field `F`, within any ambiguity fiber `G` of `(q + 1)`-subsets sharing
line mask `R`, deleting any point `p` contained in `d` members of `G`:
1. is injective on `hitG` (every present-point branch uniquely identifies its source),
2. changes the mask on every present-point branch (`R ∉ hitG.image f`), and
3. yields exact post-deletion outcome count `d + 1_{d < |G|}`. -/
theorem ag2_deletion_outcome_count {F : Type*} [Field F] [Fintype F] [DecidableEq F]
    (G : Finset (Finset (F × F))) (R : Finset (AffineLine F))
    (hsize : ∀ S ∈ G, S.card = Fintype.card F + 1)
    (hrec : ∀ S ∈ G, lineMask S = R)
    (p : F × F) :
    let hitG := G.filter (fun S => p ∈ S)
    let f : Finset (F × F) → Finset (AffineLine F) := fun S => lineMask (S.erase p)
    Set.InjOn f hitG ∧
    R ∉ hitG.image f ∧
    (G.image f).card = hitG.card + if hitG.card < G.card then 1 else 0 := by
  intro hitG f
  let missG := G.filter (fun S => p ∉ S)
  have hGunion : G = hitG ∪ missG := by
    ext S
    simp only [hitG, missG, Finset.mem_union, Finset.mem_filter]
    tauto
  have hGdisj : Disjoint hitG missG := by
    rw [Finset.disjoint_left]
    intro S h1 h2
    exact (Finset.mem_filter.mp h2).2 (Finset.mem_filter.mp h1).2
  have hGcard : hitG.card + missG.card = G.card := by
    rw [← Finset.card_union_of_disjoint hGdisj, ← hGunion]
  have hinj : Set.InjOn f hitG := by
    intro S₁ h₁ S₂ h₂ hfeq
    rcases Finset.mem_filter.mp h₁ with ⟨h₁G, hp₁⟩
    rcases Finset.mem_filter.mp h₂ with ⟨h₂G, hp₂⟩
    have hc₁ : (S₁.erase p).card ≤ Fintype.card F := by
      rw [Finset.card_erase_of_mem hp₁, hsize S₁ h₁G]; exact Nat.le_refl _
    have herase : S₁.erase p = S₂.erase p := ag2_le_q_unique_recovery _ _ hc₁ hfeq
    rw [← Finset.insert_erase hp₁, ← Finset.insert_erase hp₂, herase]
  have hRnot : R ∉ hitG.image f := by
    intro hmem
    rcases Finset.mem_image.mp hmem with ⟨S, hS, hfeq⟩
    rcases Finset.mem_filter.mp hS with ⟨hSG, hpS⟩
    have heq : lineMask (S.erase p) = lineMask S := hfeq.trans (hrec S hSG).symm
    exact (ag2_deletion_changes_mask_iff S (hsize S hSG) p).mp heq hpS
  refine ⟨hinj, hRnot, ?_⟩
  by_cases hlt : hitG.card < G.card
  · have hmissPos : 0 < missG.card := by omega
    rcases Finset.card_pos.mp hmissPos with ⟨S₀, hS₀⟩
    have himg : G.image f = insert R (hitG.image f) := by
      ext M
      constructor
      · intro hM
        rcases Finset.mem_image.mp hM with ⟨S, hSG, rfl⟩
        by_cases hp : p ∈ S
        · exact Finset.mem_insert_of_mem (Finset.mem_image.mpr ⟨S, Finset.mem_filter.mpr ⟨hSG, hp⟩, rfl⟩)
        · have hfeq : f S = R := by
            simp only [f, Finset.erase_eq_of_notMem hp, hrec S hSG]
          rw [hfeq]
          exact Finset.mem_insert_self R _
      · intro hM
        rcases Finset.mem_insert.mp hM with rfl | hM'
        · rcases Finset.mem_filter.mp hS₀ with ⟨hS₀G, hp₀⟩
          refine Finset.mem_image.mpr ⟨S₀, hS₀G, ?_⟩
          simp only [f, Finset.erase_eq_of_notMem hp₀, hrec S₀ hS₀G]
        · rcases Finset.mem_image.mp hM' with ⟨S, hS, rfl⟩
          exact Finset.mem_image.mpr ⟨S, (Finset.mem_filter.mp hS).1, rfl⟩
    simp only [hlt, ↓reduceIte]
    rw [himg, Finset.card_insert_of_notMem hRnot, Finset.card_image_of_injOn hinj]
  · have hmissZero : missG.card = 0 := by omega
    have hmissEmpty : missG = ∅ := Finset.card_eq_zero.mp hmissZero
    have hEqG : G = hitG := by rw [hGunion, hmissEmpty, Finset.union_empty]
    simp only [hlt, ↓reduceIte, Nat.add_zero]
    rw [hEqG, Finset.card_image_of_injOn hinj]

/-- **All-Orders Sharp Ambiguity Witness at Size `q + 1`:**
Over EVERY finite field `F` of order `q`, taking the vertical line `x = 0` plus `(1, 0)` vs `(1, 1)`
yields two distinct `(q + 1)`-point sources `S₀, S₁` with:
1. exact mask cardinality `q² + 2` (all `q²` nonvertical lines plus `x = 0` and `x = 1`),
2. identical initial line masks (`lineMask S₀ = lineMask S₁`),
3. immunity to ALL passive additions (`∀ T, lineMask (S₀ ∪ T) = lineMask (S₁ ∪ T)`),
4. exact separation by deleting `(0, 0)` (horizontal line `y = 0` stays lit on `S₀` and goes dark on `S₁`). -/
theorem ag2_ambiguous_pair_at_q_plus_one (F : Type*) [Field F] [Fintype F] [DecidableEq F] :
    let vert0 : Finset (F × F) := Finset.univ.image (fun y : F => ((0 : F), y))
    let S₀ : Finset (F × F) := insert ((1 : F), (0 : F)) vert0
    let S₁ : Finset (F × F) := insert ((1 : F), (1 : F)) vert0
    S₀.card = Fintype.card F + 1 ∧
    S₁.card = Fintype.card F + 1 ∧
    S₀ ≠ S₁ ∧
    (lineMask S₀).card = Fintype.card F ^ 2 + 2 ∧
    lineMask S₀ = lineMask S₁ ∧
    (∀ T : Finset (F × F), lineMask (S₀ ∪ T) = lineMask (S₁ ∪ T)) ∧
    AffineLine.nonvertical (0 : F) (0 : F) ∈ lineMask (S₀.erase ((0 : F), (0 : F))) ∧
    AffineLine.nonvertical (0 : F) (0 : F) ∉ lineMask (S₁.erase ((0 : F), (0 : F))) ∧
    lineMask (S₀.erase ((0 : F), (0 : F))) ≠ lineMask (S₁.erase ((0 : F), (0 : F))) := by
  intro vert0 S₀ S₁
  have h10 : (1 : F) ≠ 0 := one_ne_zero
  have hcard_v : vert0.card = Fintype.card F := by
    have hinj : Function.Injective (fun y : F => ((0 : F), y)) := fun _ _ h => (Prod.mk.inj h).2
    rw [Finset.card_image_of_injective _ hinj, Finset.card_univ]
  have hnot0 : ((1 : F), (0 : F)) ∉ vert0 := by
    simp only [vert0, Finset.mem_image, Finset.mem_univ, true_and, Prod.mk.injEq, not_exists]
    intro y hy
    exact h10 hy.1.symm
  have hnot1 : ((1 : F), (1 : F)) ∉ vert0 := by
    simp only [vert0, Finset.mem_image, Finset.mem_univ, true_and, Prod.mk.injEq, not_exists]
    intro y hy
    exact h10 hy.1.symm
  have hc0 : S₀.card = Fintype.card F + 1 := by
    rw [Finset.card_insert_of_notMem hnot0, hcard_v]
  have hc1 : S₁.card = Fintype.card F + 1 := by
    rw [Finset.card_insert_of_notMem hnot1, hcard_v]
  have hne : S₀ ≠ S₁ := by
    intro h
    have hmem : ((1 : F), (0 : F)) ∈ S₁ := h ▸ Finset.mem_insert_self _ _
    rcases Finset.mem_insert.mp hmem with hEq | hv
    · exact h10 ((Prod.mk.inj hEq).2.symm)
    · exact hnot0 hv
  have hmaskCard : (lineMask S₀).card = Fintype.card F ^ 2 + 2 := by
    let nonverts : Finset (AffineLine F) :=
      Finset.univ.image (fun mb : F × F => AffineLine.nonvertical mb.1 mb.2)
    have hEq : lineMask S₀ = insert (AffineLine.vertical (0 : F))
        (insert (AffineLine.vertical (1 : F)) nonverts) := by
      ext ℓ
      simp only [mem_lineMask, S₀, vert0, nonverts, Finset.mem_insert, Finset.mem_image,
        Finset.mem_univ, true_and]
      cases ℓ with
      | vertical c =>
        simp only [incident, AffineLine.vertical.injEq, reduceCtorEq, exists_false, or_false]
        constructor
        · rintro ⟨p, rfl | ⟨y, rfl⟩, hc⟩
          · exact Or.inr hc.symm
          · exact Or.inl hc.symm
        · rintro (rfl | rfl)
          · exact ⟨(0, 0), Or.inr ⟨0, rfl⟩, rfl⟩
          · exact ⟨(1, 0), Or.inl rfl, rfl⟩
      | nonvertical m b =>
        simp only [incident, reduceCtorEq, false_or, AffineLine.nonvertical.injEq]
        constructor
        · intro _
          exact ⟨(m, b), rfl, rfl⟩
        · intro _
          exact ⟨(0, b), Or.inr ⟨b, rfl⟩, by simp⟩
    have hn1 : AffineLine.vertical (1 : F) ∉ nonverts := by simp [nonverts]
    have hn0 : AffineLine.vertical (0 : F) ∉ insert (AffineLine.vertical (1 : F)) nonverts := by
      simp only [Finset.mem_insert, AffineLine.vertical.injEq, nonverts, Finset.mem_image,
        Finset.mem_univ, true_and, reduceCtorEq, exists_false, or_false]
      exact Ne.symm h10
    have hinj : Function.Injective (fun mb : F × F => AffineLine.nonvertical mb.1 mb.2) := by
      intro ⟨m₁, b₁⟩ ⟨m₂, b₂⟩ h
      injection h with hm hb
      exact Prod.ext hm hb
    rw [hEq, Finset.card_insert_of_notMem hn0, Finset.card_insert_of_notMem hn1,
      Finset.card_image_of_injective _ hinj, Finset.card_univ, Fintype.card_prod]
    ring
  have hmask : lineMask S₀ = lineMask S₁ := by
    ext ℓ
    simp only [mem_lineMask, S₀, S₁, vert0, Finset.mem_insert, Finset.mem_image, Finset.mem_univ,
      true_and]
    cases ℓ with
    | vertical c =>
      constructor
      · rintro ⟨p, rfl | ⟨y, rfl⟩, hinc⟩
        · exact ⟨(1, 1), Or.inl rfl, hinc⟩
        · exact ⟨(0, y), Or.inr ⟨y, rfl⟩, hinc⟩
      · rintro ⟨p, rfl | ⟨y, rfl⟩, hinc⟩
        · exact ⟨(1, 0), Or.inl rfl, hinc⟩
        · exact ⟨(0, y), Or.inr ⟨y, rfl⟩, hinc⟩
    | nonvertical m b =>
      constructor
      · intro _
        refine ⟨(0, b), Or.inr ⟨b, rfl⟩, ?_⟩
        simp [incident]
      · intro _
        refine ⟨(0, b), Or.inr ⟨b, rfl⟩, ?_⟩
        simp [incident]
  have hadd : ∀ T : Finset (F × F), lineMask (S₀ ∪ T) = lineMask (S₁ ∪ T) := fun T => by
    rw [lineMask_union, lineMask_union, hmask]
  have hlit0 : AffineLine.nonvertical (0 : F) (0 : F) ∈ lineMask (S₀.erase ((0 : F), (0 : F))) := by
    rw [mem_lineMask]
    refine ⟨(1, 0), Finset.mem_erase.mpr ⟨?_, Finset.mem_insert_self _ _⟩, ?_⟩
    · intro hEq; exact h10 (Prod.mk.inj hEq).1
    · simp [incident]
  have hdark1 : AffineLine.nonvertical (0 : F) (0 : F) ∉ lineMask (S₁.erase ((0 : F), (0 : F))) := by
    rw [mem_lineMask]
    rintro ⟨p, hp, hinc⟩
    rcases Finset.mem_erase.mp hp with ⟨hpne, hpS₁⟩
    simp only [incident, zero_mul, add_zero] at hinc
    rcases Finset.mem_insert.mp hpS₁ with rfl | hv
    · exact h10 hinc
    · rcases Finset.mem_image.mp hv with ⟨y, _, rfl⟩
      exact hpne (Prod.ext rfl hinc)
  have hsep : lineMask (S₀.erase ((0 : F), (0 : F))) ≠ lineMask (S₁.erase ((0 : F), (0 : F))) :=
    fun h => hdark1 (h ▸ hlit0)
  exact ⟨hc0, hc1, hne, hmaskCard, hmask, hadd, hlit0, hdark1, hsep⟩

/-- A decoder that sees only `f S` is right on at most one member of `G` per value of `f`. -/
private lemma decoder_card_le {α β : Type*} [DecidableEq α] [DecidableEq β]
    (G : Finset α) (f : α → β) (dec : β → α) :
    (G.filter (fun S => dec (f S) = S)).card ≤ (G.image f).card := by
  have hinj : Set.InjOn f (G.filter (fun S => dec (f S) = S)) := fun S₁ h₁ S₂ h₂ hfeq => by
    have e₁ := (Finset.mem_filter.mp h₁).2
    have e₂ := (Finset.mem_filter.mp h₂).2
    rw [← e₁, ← e₂, hfeq]
  rw [← Finset.card_image_of_injOn hinj]
  exact Finset.card_le_card (Finset.image_subset_image (Finset.filter_subset _ _))

/-- Some decoder attains that bound: it answers each value of `f` with one member producing it. -/
private lemma exists_decoder_card_eq {α β : Type*} [DecidableEq α] [DecidableEq β] [Nonempty α]
    (G : Finset α) (f : α → β) :
    ∃ dec : β → α, (G.filter (fun S => dec (f S) = S)).card = (G.image f).card := by
  classical
  let dec : β → α := fun m =>
    if h : ∃ S ∈ G, f S = m then h.choose else Classical.arbitrary α
  refine ⟨dec, le_antisymm (decoder_card_le G f dec) ?_⟩
  have hsub : G.image f ⊆ (G.filter (fun S => dec (f S) = S)).image f := by
    intro m hm
    obtain ⟨S, hS, hSm⟩ := Finset.mem_image.mp hm
    have h : ∃ S ∈ G, f S = m := ⟨S, hS, hSm⟩
    have hdec : dec m = h.choose := dite_eq_left h
    obtain ⟨hmem, hval⟩ := h.choose_spec
    refine Finset.mem_image.mpr ⟨h.choose, Finset.mem_filter.mpr ⟨hmem, ?_⟩, hval⟩
    rw [hval, hdec]
  exact (Finset.card_le_card hsub).trans Finset.card_image_le

/-- **R38 §5 Uniform-Prior Value of Deletion on an Ambiguity Fiber:**
Let `G` be a `k`-member ambiguity fiber of `(q + 1)`-subsets sharing mask `R`, and let the deletion
point `p` lie in `d < k` members. Count the members a deterministic decoder names correctly:
1. from the original mask alone, every decoder names at most `1`, and some decoder names `1`;
2. from the mask after deleting `p`, every decoder names at most `d + 1`, and some decoder names `d + 1`.
Dividing by `k` (the uniform prior) gives optimal accuracies `1 / k` and `(d + 1) / k`, so under unit
loss the deletion is worth exactly `d / k`.

Scope: decoders are deterministic. The paper's `4/5 - 1/5 = 3/5` is the case `k = 5, d = 3`; that such
a fiber exists in `AG(2, 5)` comes from the paper's exhaustive table, not from this theorem. -/
theorem ag2_fiber_value_of_deletion {F : Type*} [Field F] [Fintype F] [DecidableEq F]
    (G : Finset (Finset (F × F))) (R : Finset (AffineLine F))
    (hsize : ∀ S ∈ G, S.card = Fintype.card F + 1)
    (hrec : ∀ S ∈ G, lineMask S = R)
    (p : F × F)
    (hlt : (G.filter (fun S => p ∈ S)).card < G.card) :
    let d := (G.filter (fun S => p ∈ S)).card
    (∀ dec : Finset (AffineLine F) → Finset (F × F),
      (G.filter (fun S => dec (lineMask S) = S)).card ≤ 1) ∧
    (∃ dec : Finset (AffineLine F) → Finset (F × F),
      (G.filter (fun S => dec (lineMask S) = S)).card = 1) ∧
    (∀ dec : Finset (AffineLine F) → Finset (F × F),
      (G.filter (fun S => dec (lineMask (S.erase p)) = S)).card ≤ d + 1) ∧
    (∃ dec : Finset (AffineLine F) → Finset (F × F),
      (G.filter (fun S => dec (lineMask (S.erase p)) = S)).card = d + 1) ∧
    ((d : ℚ) + 1) / (G.card : ℚ) - (1 : ℚ) / (G.card : ℚ) = (d : ℚ) / (G.card : ℚ) := by
  intro d
  have hpos : 0 < G.card := Nat.lt_of_le_of_lt (Nat.zero_le _) hlt
  have hbase : (G.image (fun S => lineMask S)).card = 1 := by
    refine Finset.card_eq_one.mpr ⟨R, ?_⟩
    ext m
    simp only [Finset.mem_image, Finset.mem_singleton]
    constructor
    · rintro ⟨S, hS, rfl⟩
      exact hrec S hS
    · rintro rfl
      obtain ⟨S, hS⟩ := Finset.card_pos.mp hpos
      exact ⟨S, hS, hrec S hS⟩
  have hout : (G.image (fun S => lineMask (S.erase p))).card = d + 1 := by
    have hcnt := (ag2_deletion_outcome_count G R hsize hrec p).2.2
    simp only [hcnt, hlt, ↓reduceIte, d]
  refine ⟨fun dec => ?_, ?_, fun dec => ?_, ?_, ?_⟩
  · exact hbase ▸ decoder_card_le G (fun S => lineMask S) dec
  · exact hbase ▸ exists_decoder_card_eq G (fun S => lineMask S)
  · exact hout ▸ decoder_card_le G (fun S => lineMask (S.erase p)) dec
  · exact hout ▸ exists_decoder_card_eq G (fun S => lineMask (S.erase p))
  · have hGne : (G.card : ℚ) ≠ 0 := Nat.cast_ne_zero.mpr hpos.ne'
    field_simp [hGne]
    ring

/-- **R38 §2 Concrete `AG(2, 5)` Instantiation:**
Specializes the all-orders theorems to `F = ZMod 5`: 30 total lines, degree 6 per point,
and the explicit 6-point hand-checkable pair `S₀, S₁` sharing an identical 27-line mask,
immune to all passive additions, yet separated by deleting `(0, 0)`. -/
theorem ag25_special_case :
    let vert0 : Finset (ZMod 5 × ZMod 5) := Finset.univ.image (fun y : ZMod 5 => (0, y))
    let S₀ : Finset (ZMod 5 × ZMod 5) := insert (1, 0) vert0
    let S₁ : Finset (ZMod 5 × ZMod 5) := insert (1, 1) vert0
    Fintype.card (AffineLine (ZMod 5)) = 30 ∧
    (∀ p : ZMod 5 × ZMod 5, (linesThrough p).card = 6) ∧
    S₀.card = 6 ∧ S₁.card = 6 ∧ S₀ ≠ S₁ ∧
    (lineMask S₀).card = 27 ∧
    lineMask S₀ = lineMask S₁ ∧
    (∀ T : Finset (ZMod 5 × ZMod 5), lineMask (S₀ ∪ T) = lineMask (S₁ ∪ T)) ∧
    lineMask (S₀.erase (0, 0)) ≠ lineMask (S₁.erase (0, 0)) := by
  intro vert0 S₀ S₁
  have : Fact (Nat.Prime 5) := ⟨by decide⟩
  rcases ag2_ambiguous_pair_at_q_plus_one (ZMod 5) with
    ⟨hc0, hc1, hne, hcard27, hmask, hadd, _, _, hsep⟩
  have hcard5 : Fintype.card (ZMod 5) = 5 := ZMod.card 5
  rw [hcard5] at hc0 hc1 hcard27
  refine ⟨?_, ?_, hc0, hc1, hne, hcard27, hmask, hadd, hsep⟩
  · rw [ag2_total_lines_card (ZMod 5), hcard5]
  · intro p
    rw [ag2_linesThrough_card p, hcard5]

end AffinePlaneAllOrders

/-! ## Part III: §3 & §3–4 Physics Capacity Floor, Apparent Last Tick, Relativity, Planck Floor,
    Einstein's Grain-for-Time & Contradoxy -/

section PhysicsAndContradoxy

/-- Finite probability distribution predicate on a finite outcome space `Ω`. -/
def IsProb {Ω : Type*} [Fintype Ω] (P : Ω → ℝ) : Prop :=
  (∀ ω, 0 ≤ P ω) ∧ ∑ ω : Ω, P ω = 1

/-- **R38 §3 Abstract Scalar-Trace Capacity Reduction:**
Given `M` messages with success probabilities `w_i ≥ 1 - ε` (`ε < 1`) dominated by effect
traces `w_i ≤ t_i` summing to finite accessible dimension `∑ t_i = d`, proves
`M (1 - ε) ≤ d` and `M ≤ ⌊d / (1 - ε)⌋`. (Takes the operator trace inequality
`tr(E_i ρ_i) ≤ tr(E_i)` and `∑ tr(E_i) = d` as inputs; see `classical_capacity_bound_floor`
for the first-principles classical `d`-symbol channel derivation.) -/
theorem capacity_bound_floor {M d : ℕ} {ε : ℝ} (hε : ε < 1)
    (w t : Fin M → ℝ)
    (hsucc : ∀ i, 1 - ε ≤ w i)
    (hle : ∀ i, w i ≤ t i)
    (htrace : ∑ i : Fin M, t i = (d : ℝ)) :
    (M : ℝ) * (1 - ε) ≤ (d : ℝ) ∧ M ≤ Nat.floor ((d : ℝ) / (1 - ε)) := by
  have hpos : 0 < 1 - ε := sub_pos.mpr hε
  have hmul : (M : ℝ) * (1 - ε) ≤ (d : ℝ) := by
    calc (M : ℝ) * (1 - ε) = ∑ _i : Fin M, (1 - ε) := by
          rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]
      _ ≤ ∑ i : Fin M, w i := Finset.sum_le_sum (fun i _ => hsucc i)
      _ ≤ ∑ i : Fin M, t i := Finset.sum_le_sum (fun i _ => hle i)
      _ = (d : ℝ) := htrace
  have hdiv : (M : ℝ) ≤ (d : ℝ) / (1 - ε) := (le_div_iff₀ hpos).mpr hmul
  exact ⟨hmul, Nat.le_floor hdiv⟩

/-- **R38 §3 Classical `d`-Symbol Capacity Bound (First-Principles Derivation):**
For any channel `P : Fin M → Fin d → ℝ` (`∀ i, IsProb (P i)`) into a `d`-symbol detector
and any randomized decoder `D : Fin d → Fin M → ℝ` (`∀ y, IsProb (D y)`) achieving
worst-case error at most `ε < 1` (`∀ i, 1 - ε ≤ ∑ y, P i y * D y i`), proves
`M (1 - ε) ≤ d` and `M ≤ ⌊d / (1 - ε)⌋` without taking trace inequalities as hypotheses. -/
theorem classical_capacity_bound_floor {M d : ℕ} {ε : ℝ} (hε : ε < 1)
    (P : Fin M → Fin d → ℝ) (D : Fin d → Fin M → ℝ)
    (hP : ∀ i, IsProb (P i)) (hD : ∀ y, IsProb (D y))
    (hsucc : ∀ i, 1 - ε ≤ ∑ y : Fin d, P i y * D y i) :
    (M : ℝ) * (1 - ε) ≤ (d : ℝ) ∧ M ≤ Nat.floor ((d : ℝ) / (1 - ε)) := by
  have hPle1 : ∀ (i : Fin M) (y : Fin d), P i y ≤ 1 := fun i y => by
    calc P i y ≤ ∑ y' : Fin d, P i y' :=
          Finset.single_le_sum (fun y' _ => (hP i).1 y') (Finset.mem_univ y)
      _ = 1 := (hP i).2
  have hle : ∀ i : Fin M, ∑ y : Fin d, P i y * D y i ≤ ∑ y : Fin d, D y i := fun i =>
    Finset.sum_le_sum fun y _ => by
      have := mul_le_mul_of_nonneg_right (hPle1 i y) ((hD y).1 i)
      simpa using this
  have htrace : ∑ i : Fin M, ∑ y : Fin d, D y i = (d : ℝ) := by
    rw [Finset.sum_comm]
    calc ∑ y : Fin d, ∑ i : Fin M, D y i
        = ∑ _y : Fin d, (1 : ℝ) := Finset.sum_congr rfl fun y _ => (hD y).2
      _ = (d : ℝ) := by rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul, mul_one]
  exact capacity_bound_floor hε (fun i => ∑ y, P i y * D y i) (fun i => ∑ y, D y i)
    hsucc hle htrace

/-- **R38 §3 Continuous-Time Apparent Last Tick (Full Calculus Derivation):**
With reception-to-emission map `p(t) = T (1 - e^{-t/T})`, prompt-mirror reflection time
`s(t) = (t + p(t)) / 2`, and mirror distance `X(t) = c (t - p(t)) / 2` (`T > 0`, `c > 0`):
1. `p`, `s`, and `X` have exact derivatives `p'(t) = e^{-t/T}`, `(1 + p'(t)) / 2`, and
   `c (1 - p'(t)) / 2` everywhere;
2. the mirror velocity `deriv X t / deriv s t` equals `v(t) = c (1 - p'(t)) / (1 + p'(t))`;
3. `0 ≤ p(t) < T` for all `t ≥ 0` and `p(t)` approaches `T` arbitrarily closely;
4. the mirror stays strictly subluminal (`0 ≤ v(t) < c`) at every finite `t ≥ 0`. -/
theorem apparent_last_tick_subluminal {T c : ℝ} (hT : 0 < T) (hc : 0 < c) :
    let p : ℝ → ℝ := fun t => T * (1 - Real.exp (-t / T))
    let p' : ℝ → ℝ := fun t => Real.exp (-t / T)
    let s : ℝ → ℝ := fun t => (t + p t) / 2
    let X : ℝ → ℝ := fun t => c * (t - p t) / 2
    let v : ℝ → ℝ := fun t => c * (1 - p' t) / (1 + p' t)
    (∀ t : ℝ, HasDerivAt p (p' t) t) ∧
    (∀ t : ℝ, HasDerivAt s ((1 + p' t) / 2) t) ∧
    (∀ t : ℝ, HasDerivAt X (c * (1 - p' t) / 2) t) ∧
    (∀ t : ℝ, deriv X t / deriv s t = v t) ∧
    (∀ t : ℝ, 0 ≤ t → 0 ≤ p t ∧ p t < T) ∧
    (∀ t : ℝ, 0 ≤ t → 0 ≤ v t ∧ v t < c) ∧
    (∀ δ : ℝ, 0 < δ → ∃ t₀ : ℝ, 0 ≤ t₀ ∧ ∀ t : ℝ, t₀ ≤ t → T - δ < p t) := by
  intro p p' s X v
  have hTne : T ≠ 0 := ne_of_gt hT
  have hdp : ∀ t : ℝ, HasDerivAt p (p' t) t := by
    intro t
    have hlin : HasDerivAt (fun u : ℝ => -u / T) (-1 / T) t :=
      (hasDerivAt_id t).neg.div_const T
    have hexp : HasDerivAt (fun u : ℝ => Real.exp (-u / T)) (Real.exp (-t / T) * (-1 / T)) t :=
      hlin.exp
    have hsub : HasDerivAt (fun u : ℝ => 1 - Real.exp (-u / T))
        (-(Real.exp (-t / T) * (-1 / T))) t :=
      hexp.const_sub 1
    have hmul : HasDerivAt p (T * -(Real.exp (-t / T) * (-1 / T))) t :=
      hsub.const_mul T
    have hsimp : T * -(Real.exp (-t / T) * (-1 / T)) = p' t := by
      dsimp only [p']
      field_simp [hTne]
    rwa [hsimp] at hmul
  have hds : ∀ t : ℝ, HasDerivAt s ((1 + p' t) / 2) t := fun t =>
    ((hasDerivAt_id t).add (hdp t)).div_const 2
  have hdX : ∀ t : ℝ, HasDerivAt X (c * (1 - p' t) / 2) t := fun t =>
    (((hasDerivAt_id t).sub (hdp t)).const_mul c).div_const 2
  have hvel : ∀ t : ℝ, deriv X t / deriv s t = v t := fun t => by
    rw [(hdX t).deriv, (hds t).deriv]
    have hden : 1 + p' t ≠ 0 := ne_of_gt (by have := Real.exp_pos (-t / T); dsimp [p']; linarith)
    dsimp only [v]
    field_simp [hden]
  refine ⟨hdp, hds, hdX, hvel, ?_, ?_, ?_⟩
  · intro t ht
    have hexp_pos : 0 < Real.exp (-t / T) := Real.exp_pos _
    have hneg : -t / T ≤ 0 := div_nonpos_of_nonpos_of_nonneg (neg_nonpos.mpr ht) (le_of_lt hT)
    have hexp_le : Real.exp (-t / T) ≤ 1 := Real.exp_le_one_iff.mpr hneg
    dsimp only [p]
    exact ⟨mul_nonneg (le_of_lt hT) (sub_nonneg.mpr hexp_le), by nlinarith⟩
  · intro t ht
    have hexp_pos : 0 < p' t := Real.exp_pos _
    have hneg : -t / T ≤ 0 := div_nonpos_of_nonpos_of_nonneg (neg_nonpos.mpr ht) (le_of_lt hT)
    have hexp_le : p' t ≤ 1 := Real.exp_le_one_iff.mpr hneg
    have hden : 0 < 1 + p' t := by linarith
    constructor
    · dsimp only [v]
      exact div_nonneg (mul_nonneg (le_of_lt hc) (sub_nonneg.mpr hexp_le)) (le_of_lt hden)
    · dsimp only [v]
      rw [div_lt_iff₀ hden]
      nlinarith
  · intro δ hδ
    let t₀ : ℝ := max 0 (T * Real.log (T / δ) + T)
    refine ⟨t₀, le_max_left _ _, fun t ht => ?_⟩
    have ht_ge : T * Real.log (T / δ) + T ≤ t := le_trans (le_max_right _ _) ht
    have hlog_lt : Real.log (T / δ) < t / T := by
      rw [lt_div_iff₀ hT]
      linarith
    have hneg_lt : -t / T < -Real.log (T / δ) := by
      have : -t / T = -(t / T) := by ring
      rw [this]
      linarith
    have hexp_lt : Real.exp (-t / T) < δ / T := by
      calc Real.exp (-t / T) < Real.exp (-Real.log (T / δ)) := Real.exp_lt_exp.mpr hneg_lt
        _ = (Real.exp (Real.log (T / δ)))⁻¹ := Real.exp_neg _
        _ = (T / δ)⁻¹ := by rw [Real.exp_log (div_pos hT hδ)]
        _ = δ / T := inv_div T δ
    dsimp only [p]
    have hmul : T * Real.exp (-t / T) < δ := by
      have := mul_lt_mul_of_pos_left hexp_lt hT
      rwa [mul_div_cancel₀ _ hTne] at this
    linarith

/-- **R38 §3 Special Relativity — Spacetime Interval Invariance:**
For any inertial speed `|v| < c` (`c > 0`), Lorentz boosts preserve `c² Δt² - Δx²` identically. -/
theorem lorentz_interval_invariant {c v dt dx : ℝ} (hc : 0 < c) (hv : |v| < c) :
    let β2 : ℝ := v ^ 2 / c ^ 2
    let γ : ℝ := 1 / Real.sqrt (1 - β2)
    let dt' : ℝ := γ * (dt - v * dx / c ^ 2)
    let dx' : ℝ := γ * (dx - v * dt)
    c ^ 2 * dt' ^ 2 - dx' ^ 2 = c ^ 2 * dt ^ 2 - dx ^ 2 := by
  intro β2 γ dt' dx'
  have hc0 : c ≠ 0 := ne_of_gt hc
  have hv2 : v ^ 2 < c ^ 2 := by
    have h1 : |v| ^ 2 < c ^ 2 := sq_lt_sq.mpr (by rw [abs_of_pos hc, abs_abs]; exact hv)
    rwa [sq_abs] at h1
  have h1m : 0 < 1 - β2 := by
    dsimp only [β2]
    rw [sub_pos, div_lt_one (sq_pos_of_pos hc)]
    exact hv2
  have hsq : (Real.sqrt (1 - β2)) ^ 2 = 1 - β2 := Real.sq_sqrt (le_of_lt h1m)
  have hγ2 : γ ^ 2 = 1 / (1 - β2) := by
    dsimp only [γ]
    rw [div_pow, one_pow, hsq]
  have hne : 1 - β2 ≠ 0 := ne_of_gt h1m
  calc c ^ 2 * dt' ^ 2 - dx' ^ 2
      = γ ^ 2 * (c ^ 2 * (dt - v * dx / c ^ 2) ^ 2 - (dx - v * dt) ^ 2) := by
        dsimp only [dt', dx']; ring
    _ = (1 / (1 - β2)) * ((1 - β2) * (c ^ 2 * dt ^ 2 - dx ^ 2)) := by
        rw [hγ2]
        congr 1
        dsimp only [β2]
        field_simp [hc0]
        ring
    _ = c ^ 2 * dt ^ 2 - dx ^ 2 := by field_simp [hne]

/-- **R38 §3 Twin Clocks Proper-Time Computation:**
Two 5-year legs at `v = 0.6 c` accumulate `5 √(1 - 0.6²) + 5 √(1 - 0.6²) = 8` years of proper time. -/
theorem twin_clocks_exact :
    (5 : ℝ) * Real.sqrt (1 - (3 / 5 : ℝ) ^ 2) + (5 : ℝ) * Real.sqrt (1 - (3 / 5 : ℝ) ^ 2) = 8 := by
  have h1 : (1 - (3 / 5 : ℝ) ^ 2) = (4 / 5 : ℝ) ^ 2 := by norm_num
  rw [h1, Real.sqrt_sq (by norm_num : (0 : ℝ) ≤ 4 / 5)]
  norm_num

/-- **R38 §3 The Planck Floor (Min–Max Optimality, Dropping O(1) Factors):**
Dropping order-one constants (`π/2` in Margolus–Levitin and `2` in Schwarzschild), balancing
`ℏ / E` against `G E / c⁵` yields exact lower bound `t_P = √(ℏ G / c⁵)` for every `E > 0`,
attained at `E = √(ℏ c⁵ / G)`. -/
theorem planck_floor_optimal {ℏ G c : ℝ} (hℏ : 0 < ℏ) (hG : 0 < G) (hc : 0 < c) :
    let E_P : ℝ := Real.sqrt (ℏ * c ^ 5 / G)
    (∀ E : ℝ, 0 < E → Real.sqrt (ℏ * G / c ^ 5) ≤ max (ℏ / E) (G * E / c ^ 5)) ∧
    0 < E_P ∧ max (ℏ / E_P) (G * E_P / c ^ 5) = Real.sqrt (ℏ * G / c ^ 5) := by
  intro E_P
  have hc5 : 0 < c ^ 5 := pow_pos hc 5
  constructor
  · intro E hE
    have hprod : (ℏ / E) * (G * E / c ^ 5) = ℏ * G / c ^ 5 := by
      field_simp [ne_of_gt hE, ne_of_gt hc5]
    have hm_nonneg : 0 ≤ max (ℏ / E) (G * E / c ^ 5) :=
      le_trans (le_of_lt (div_pos hℏ hE)) (le_max_left _ _)
    have hsq : ℏ * G / c ^ 5 ≤ (max (ℏ / E) (G * E / c ^ 5)) ^ 2 := by
      rw [← hprod, sq]
      exact mul_le_mul (le_max_left _ _) (le_max_right _ _)
        (le_of_lt (div_pos (mul_pos hG hE) hc5)) hm_nonneg
    calc Real.sqrt (ℏ * G / c ^ 5)
        ≤ Real.sqrt ((max (ℏ / E) (G * E / c ^ 5)) ^ 2) := Real.sqrt_le_sqrt hsq
      _ = max (ℏ / E) (G * E / c ^ 5) := Real.sqrt_sq hm_nonneg
  · have hEP_pos : 0 < E_P := Real.sqrt_pos.mpr (div_pos (mul_pos hℏ hc5) hG)
    have hEP_sq : E_P ^ 2 = ℏ * c ^ 5 / G := Real.sq_sqrt (le_of_lt (div_pos (mul_pos hℏ hc5) hG))
    have h1 : ℏ / E_P = Real.sqrt (ℏ * G / c ^ 5) := by
      have hsq : (ℏ / E_P) ^ 2 = ℏ * G / c ^ 5 := by
        rw [div_pow, hEP_sq]
        field_simp [ne_of_gt hℏ, ne_of_gt hG, ne_of_gt hc5]
      rw [← hsq, Real.sqrt_sq (le_of_lt (div_pos hℏ hEP_pos))]
    have h2 : G * E_P / c ^ 5 = Real.sqrt (ℏ * G / c ^ 5) := by
      have hsq : (G * E_P / c ^ 5) ^ 2 = ℏ * G / c ^ 5 := by
        rw [div_pow, mul_pow, hEP_sq]
        field_simp [ne_of_gt hℏ, ne_of_gt hG, ne_of_gt hc5]
      rw [← hsq, Real.sqrt_sq (le_of_lt (div_pos (mul_pos hG hEP_pos) hc5))]
    exact ⟨hEP_pos, by rw [h1, h2, max_self]⟩

/-- **R38 §3 Einstein's Grain for Time vs. Fixed Phase Bins (Phase & Spin-Up Probability Separation):**
At reference mass ratio `r = 1`, fixed phase bins reproduce proper-time quantization identically
for all delays `x`. Doubling the test mass (`r = 2`) breaks the imitation at `x = 3/4`: proper-time
steps give phase `0` while fixed phase bins give phase `b > 0`, and for `0 < b < π` the measured
spin-up probability `(1 + sin φ)/2` strictly separates (`1/2 < (1 + sin b)/2`). -/
theorem grain_vs_phase_bin_double_mass (b : ℝ) (hb : 0 < b) :
    let properPhase : ℕ → ℝ → ℝ := fun r x => (r : ℝ) * (Int.floor x : ℝ) * b
    let binPhase : ℕ → ℝ → ℝ := fun r x => (Int.floor ((r : ℝ) * x) : ℝ) * b
    let pUp : ℝ → ℝ := fun φ => (1 + Real.sin φ) / 2
    (∀ x : ℝ, properPhase 1 x = binPhase 1 x) ∧
    properPhase 2 (3 / 4 : ℝ) = 0 ∧
    binPhase 2 (3 / 4 : ℝ) = b ∧
    properPhase 2 (3 / 4 : ℝ) ≠ binPhase 2 (3 / 4 : ℝ) ∧
    (b < Real.pi → pUp (properPhase 2 (3 / 4 : ℝ)) < pUp (binPhase 2 (3 / 4 : ℝ))) := by
  intro properPhase binPhase pUp
  have hf34 : Int.floor (3 / 4 : ℝ) = 0 := by
    rw [Int.floor_eq_iff]; norm_num
  have hf32 : Int.floor (((2 : ℕ) : ℝ) * (3 / 4 : ℝ)) = 1 := by
    rw [Int.floor_eq_iff]; norm_num
  have hprop0 : properPhase 2 (3 / 4 : ℝ) = 0 := by
    dsimp only [properPhase]; rw [hf34]; norm_num
  have hbinb : binPhase 2 (3 / 4 : ℝ) = b := by
    dsimp only [binPhase]; rw [hf32]; norm_num
  refine ⟨?_, hprop0, hbinb, ?_, ?_⟩
  · intro x
    dsimp only [properPhase, binPhase]
    simp
  · rw [hprop0, hbinb]
    exact ne_of_lt hb
  · intro hblt
    rw [hprop0, hbinb]
    dsimp only [pUp]
    rw [Real.sin_zero]
    have hsin : 0 < Real.sin b := Real.sin_pos_of_pos_of_lt_pi hb hblt
    linarith

/-- **R38 §3–4 Contradoxy Single-Photon Interferometer Identities (with Calculus Fisher Extension):**
For `pPlus(φ) = (1 + cos φ) / 2` and `pMinus(φ) = (1 - cos φ) / 2`:
1. (R38 §3–4) valid probabilities (`≥ 0`, sum `= 1`) and signed-click expectation `E[s|φ] = cos φ`;
2. (Formalization extensions beyond R38 prose) variance `Var(s|φ) = sin² φ`, genuine calculus
   derivatives `HasDerivAt pPlus (-sin φ / 2) φ` & `HasDerivAt pMinus (sin φ / 2) φ`, and exact
   Fisher information `(deriv pPlus φ)² / pPlus φ + (deriv pMinus φ)² / pMinus φ = 1` whenever
   `sin φ ≠ 0`. -/
theorem contradoxy_photon_identities (φ : ℝ) :
    let pPlus : ℝ → ℝ := fun θ => (1 + Real.cos θ) / 2
    let pMinus : ℝ → ℝ := fun θ => (1 - Real.cos θ) / 2
    0 ≤ pPlus φ ∧ 0 ≤ pMinus φ ∧ pPlus φ + pMinus φ = 1 ∧
    (1 : ℝ) * pPlus φ + (-1 : ℝ) * pMinus φ = Real.cos φ ∧
    (1 - Real.cos φ) ^ 2 * pPlus φ + (-1 - Real.cos φ) ^ 2 * pMinus φ = (Real.sin φ) ^ 2 ∧
    HasDerivAt pPlus (-Real.sin φ / 2) φ ∧
    HasDerivAt pMinus (Real.sin φ / 2) φ ∧
    (Real.sin φ ≠ 0 →
      (deriv pPlus φ) ^ 2 / pPlus φ + (deriv pMinus φ) ^ 2 / pMinus φ = 1) := by
  intro pPlus pMinus
  have hcos_le : Real.cos φ ≤ 1 := Real.cos_le_one φ
  have hcos_ge : -1 ≤ Real.cos φ := Real.neg_one_le_cos φ
  have hpyth : (Real.sin φ) ^ 2 + (Real.cos φ) ^ 2 = 1 := Real.sin_sq_add_cos_sq φ
  have hdpPlus : HasDerivAt pPlus (-Real.sin φ / 2) φ :=
    ((Real.hasDerivAt_cos φ).const_add 1).div_const 2
  have hdpMinus : HasDerivAt pMinus (Real.sin φ / 2) φ := by
    have h1 := ((Real.hasDerivAt_cos φ).const_sub 1).div_const 2
    rwa [neg_neg] at h1
  refine ⟨by dsimp only [pPlus]; linarith, by dsimp only [pMinus]; linarith,
    by dsimp only [pPlus, pMinus]; ring, by dsimp only [pPlus, pMinus]; ring,
    ?_, hdpPlus, hdpMinus, ?_⟩
  · calc (1 - Real.cos φ) ^ 2 * pPlus φ + (-1 - Real.cos φ) ^ 2 * pMinus φ
        = 1 - (Real.cos φ) ^ 2 := by dsimp only [pPlus, pMinus]; ring
      _ = (Real.sin φ) ^ 2 := by linarith [hpyth]
  · intro hsin
    rw [hdpPlus.deriv, hdpMinus.deriv]
    have hsin2 : 0 < (Real.sin φ) ^ 2 := sq_pos_of_ne_zero hsin
    have hprod : pPlus φ * pMinus φ = (Real.sin φ) ^ 2 / 4 := by
      calc pPlus φ * pMinus φ = (1 - (Real.cos φ) ^ 2) / 4 := by dsimp only [pPlus, pMinus]; ring
        _ = (Real.sin φ) ^ 2 / 4 := by linarith [hpyth]
    have hpP : pPlus φ ≠ 0 := by
      intro h; rw [h, zero_mul] at hprod; linarith
    have hpM : pMinus φ ≠ 0 := by
      intro h; rw [h, mul_zero] at hprod; linarith
    have hsum : pPlus φ + pMinus φ = 1 := by dsimp only [pPlus, pMinus]; ring
    field_simp [hpP, hpM]
    rw [add_comm (pMinus φ) (pPlus φ), hsum, mul_one]
    linarith [hprod]

end PhysicsAndContradoxy

/-! ## Part IV: §5–§7 Error Budget for "Mostly", Blackwell Monotonicity,
    Multi-Hop Anchored-Menu Drift & Unlimited-Compression Counterexample -/

section ErrorBudgetAndBlackwell

/-- Total variation distance `TV(P, Q) = (1/2) ∑_ω |P(ω) - Q(ω)|` on finite `Ω`. -/
noncomputable def tvDist {Ω : Type*} [Fintype Ω] (P Q : Ω → ℝ) : ℝ :=
  (1 / 2 : ℝ) * ∑ ω : Ω, |P ω - Q ω|

lemma tvDist_nonneg {Ω : Type*} [Fintype Ω] (P Q : Ω → ℝ) : 0 ≤ tvDist P Q := by
  dsimp only [tvDist]
  exact mul_nonneg (by norm_num) (Finset.sum_nonneg fun _ _ => abs_nonneg _)

lemma tvDist_self {Ω : Type*} [Fintype Ω] (P : Ω → ℝ) : tvDist P P = 0 := by
  simp [tvDist]

lemma tvDist_le_one {Ω : Type*} [Fintype Ω] {P Q : Ω → ℝ}
    (hP : IsProb P) (hQ : IsProb Q) : tvDist P Q ≤ 1 := by
  have hsum : ∑ ω : Ω, |P ω - Q ω| ≤ 2 := by
    calc ∑ ω : Ω, |P ω - Q ω|
        ≤ ∑ ω : Ω, (P ω + Q ω) := Finset.sum_le_sum fun ω _ => by
          have h1 := hP.1 ω; have h2 := hQ.1 ω
          rw [abs_le]; constructor <;> linarith
      _ = (∑ ω : Ω, P ω) + (∑ ω : Ω, Q ω) := Finset.sum_add_distrib
      _ = 2 := by rw [hP.2, hQ.2]; norm_num
  dsimp only [tvDist]
  linarith

lemma tvDist_triangle {Ω : Type*} [Fintype Ω] (P Q R : Ω → ℝ) :
    tvDist P R ≤ tvDist P Q + tvDist Q R := by
  dsimp only [tvDist]
  rw [← mul_add, ← Finset.sum_add_distrib]
  refine mul_le_mul_of_nonneg_left ?_ (by norm_num)
  refine Finset.sum_le_sum fun ω _ => ?_
  have := abs_add_le (P ω - Q ω) (Q ω - R ω)
  simpa [sub_add_sub_cancel] using this

/-- **R38 §5 Variational TV Bound:** For any distributions `P, Q` and bounded payoff
`f : Ω → [0, 1]`, `|E_P[f] - E_Q[f]| ≤ TV(P, Q)`. -/
theorem tv_bounded_expectation_diff {Ω : Type*} [Fintype Ω] {P Q : Ω → ℝ}
    (hP : IsProb P) (hQ : IsProb Q) (f : Ω → ℝ) (hf : ∀ ω, 0 ≤ f ω ∧ f ω ≤ 1) :
    |∑ ω : Ω, P ω * f ω - ∑ ω : Ω, Q ω * f ω| ≤ tvDist P Q := by
  have hshift : ∑ ω : Ω, P ω * f ω - ∑ ω : Ω, Q ω * f ω =
      ∑ ω : Ω, (P ω - Q ω) * (f ω - (1 / 2 : ℝ)) := by
    have h0 : ∑ ω : Ω, (P ω - Q ω) * (1 / 2 : ℝ) = 0 := by
      rw [← Finset.sum_mul, Finset.sum_sub_distrib, hP.2, hQ.2]; ring
    calc ∑ ω : Ω, P ω * f ω - ∑ ω : Ω, Q ω * f ω
        = ∑ ω : Ω, (P ω - Q ω) * f ω := by
          rw [← Finset.sum_sub_distrib]
          refine Finset.sum_congr rfl fun ω _ => by ring
      _ = (∑ ω : Ω, (P ω - Q ω) * f ω) - ∑ ω : Ω, (P ω - Q ω) * (1 / 2 : ℝ) := by rw [h0, sub_zero]
      _ = ∑ ω : Ω, (P ω - Q ω) * (f ω - (1 / 2 : ℝ)) := by
          rw [← Finset.sum_sub_distrib]
          refine Finset.sum_congr rfl fun ω _ => by ring
  rw [hshift]
  calc |∑ ω : Ω, (P ω - Q ω) * (f ω - (1 / 2 : ℝ))|
      ≤ ∑ ω : Ω, |(P ω - Q ω) * (f ω - (1 / 2 : ℝ))| := Finset.abs_sum_le_sum_abs _ _
    _ = ∑ ω : Ω, |P ω - Q ω| * |f ω - (1 / 2 : ℝ)| := by
        refine Finset.sum_congr rfl fun ω _ => abs_mul _ _
    _ ≤ ∑ ω : Ω, |P ω - Q ω| * (1 / 2 : ℝ) := by
        refine Finset.sum_le_sum fun ω _ => mul_le_mul_of_nonneg_left ?_ (abs_nonneg _)
        rw [abs_le]
        have ⟨h0, h1⟩ := hf ω
        constructor <;> linarith
    _ = tvDist P Q := by
        dsimp only [tvDist]
        rw [← Finset.sum_mul, mul_comm]

/-- **R38 §5 Equivalence with Event-Maximum Definition of Total Variation:**
`tvDist P Q = (1/2) ∑ |P - Q|` equals the largest absolute difference `|P(A) - Q(A)|`
assigned to any event `A : Finset Ω`, attained at `A★ = {ω | Q ω ≤ P ω}`. -/
theorem tvDist_eq_max_event {Ω : Type*} [Fintype Ω] [DecidableEq Ω] {P Q : Ω → ℝ}
    (hP : IsProb P) (hQ : IsProb Q) :
    (∀ A : Finset Ω, |∑ ω ∈ A, P ω - ∑ ω ∈ A, Q ω| ≤ tvDist P Q) ∧
    ∃ Astar : Finset Ω, |∑ ω ∈ Astar, P ω - ∑ ω ∈ Astar, Q ω| = tvDist P Q := by
  classical
  constructor
  · intro A
    let f : Ω → ℝ := fun ω => if ω ∈ A then 1 else 0
    have hf : ∀ ω, 0 ≤ f ω ∧ f ω ≤ 1 := fun ω => by
      dsimp only [f]; split_ifs <;> norm_num
    have hPsum : ∑ ω : Ω, P ω * f ω = ∑ ω ∈ A, P ω := by
      simp [f]
    have hQsum : ∑ ω : Ω, Q ω * f ω = ∑ ω ∈ A, Q ω := by
      simp [f]
    simpa [hPsum, hQsum] using tv_bounded_expectation_diff hP hQ f hf
  · let Astar : Finset Ω := Finset.univ.filter (fun ω => Q ω ≤ P ω)
    let Bstar : Finset Ω := Finset.univ.filter (fun ω => ¬ (Q ω ≤ P ω))
    have htot : (∑ ω ∈ Astar, (P ω - Q ω)) + (∑ ω ∈ Bstar, (P ω - Q ω)) = 0 := by
      rw [Finset.sum_filter_add_sum_filter_not, Finset.sum_sub_distrib, hP.2, hQ.2, sub_self]
    have habsA : ∑ ω ∈ Astar, |P ω - Q ω| = ∑ ω ∈ Astar, (P ω - Q ω) := by
      refine Finset.sum_congr rfl fun ω hω => ?_
      have hle := (Finset.mem_filter.mp hω).2
      exact abs_of_nonneg (sub_nonneg.mpr hle)
    have habsB : ∑ ω ∈ Bstar, |P ω - Q ω| = -(∑ ω ∈ Bstar, (P ω - Q ω)) := by
      rw [← Finset.sum_neg_distrib]
      refine Finset.sum_congr rfl fun ω hω => ?_
      have hlt : P ω < Q ω := lt_of_not_ge (Finset.mem_filter.mp hω).2
      rw [abs_of_neg (sub_neg.mpr hlt)]
    have hsumAbs : ∑ ω : Ω, |P ω - Q ω| = 2 * ∑ ω ∈ Astar, (P ω - Q ω) := by
      rw [← Finset.sum_filter_add_sum_filter_not Finset.univ (fun ω => Q ω ≤ P ω)]
      change (∑ ω ∈ Astar, |P ω - Q ω|) + (∑ ω ∈ Bstar, |P ω - Q ω|) = _
      rw [habsA, habsB]
      linarith
    have hnonneg : 0 ≤ ∑ ω ∈ Astar, (P ω - Q ω) :=
      Finset.sum_nonneg fun ω hω => sub_nonneg.mpr (Finset.mem_filter.mp hω).2
    refine ⟨Astar, ?_⟩
    rw [← Finset.sum_sub_distrib, abs_of_nonneg hnonneg]
    dsimp only [tvDist]
    linarith

/-- Randomized decision rule `σ : W → A → ℝ` (valid Markov kernel from records to actions). -/
def IsRandRule {W A : Type*} [Fintype A] (σ : W → A → ℝ) : Prop :=
  ∀ w : W, IsProb (σ w)

/-- Expected Bayes risk of a randomized rule `σ` under prior `π`, observation law `P`, and loss `L`. -/
def randBayesRisk {H W A : Type*} [Fintype H] [Fintype W] [Fintype A]
    (π : H → ℝ) (P : H → W → ℝ) (L : H → A → ℝ) (σ : W → A → ℝ) : ℝ :=
  ∑ h : H, π h * ∑ w : W, P h w * ∑ a : A, σ w a * L h a

/-- Expected Bayes risk of a deterministic rule `δ : Ω → A` under prior `π`, channel `P`, and loss `L`. -/
def detBayesRisk {H Ω A : Type*} [Fintype H] [Fintype Ω]
    (π : H → ℝ) (P : H → Ω → ℝ) (L : H → A → ℝ) (δ : Ω → A) : ℝ :=
  ∑ h : H, π h * ∑ ω : Ω, P h ω * L h (δ ω)

/-- **R38 §5 Decision Guarantee (Error ≤ η and Excess Risk ≤ 2η, Randomized & Deterministic):**
If a model `Q` approximates every per-history transcript law `P_h` to total variation `≤ η`
and loss lies in `[0, 1]`, then:
1. every fixed randomized rule `σ` (and every deterministic rule `δ`) has expected-loss error `≤ η`;
2. any rule minimizing `Q`-risk has excess true `P`-risk at most `2η` over any reference rule. -/
theorem tv_decision_guarantee_and_excess_risk {H Ω A : Type*} [Fintype H] [Fintype Ω] [Fintype A]
    {π : H → ℝ} {P Q : H → Ω → ℝ} {L : H → A → ℝ} {η : ℝ}
    (hπ : IsProb π)
    (hP : ∀ h, IsProb (P h)) (hQ : ∀ h, IsProb (Q h))
    (hL : ∀ h a, 0 ≤ L h a ∧ L h a ≤ 1)
    (hTV : ∀ h, tvDist (P h) (Q h) ≤ η) :
    (∀ σ : Ω → A → ℝ, IsRandRule σ → |randBayesRisk π P L σ - randBayesRisk π Q L σ| ≤ η) ∧
    (∀ σ_hat σ_star : Ω → A → ℝ, IsRandRule σ_hat → IsRandRule σ_star →
      randBayesRisk π Q L σ_hat ≤ randBayesRisk π Q L σ_star →
      randBayesRisk π P L σ_hat ≤ randBayesRisk π P L σ_star + 2 * η) ∧
    (∀ δ : Ω → A, |detBayesRisk π P L δ - detBayesRisk π Q L δ| ≤ η) ∧
    (∀ δ_hat δ_star : Ω → A,
      detBayesRisk π Q L δ_hat ≤ detBayesRisk π Q L δ_star →
      detBayesRisk π P L δ_hat ≤ detBayesRisk π P L δ_star + 2 * η) := by
  have hrand : ∀ σ : Ω → A → ℝ, IsRandRule σ →
      |randBayesRisk π P L σ - randBayesRisk π Q L σ| ≤ η := by
    intro σ hσ
    have hf_bnd : ∀ (h : H) (ω : Ω),
        0 ≤ (∑ a : A, σ ω a * L h a) ∧ (∑ a : A, σ ω a * L h a) ≤ 1 := by
      intro h ω
      constructor
      · exact Finset.sum_nonneg fun a _ => mul_nonneg ((hσ ω).1 a) (hL h a).1
      · calc ∑ a : A, σ ω a * L h a
            ≤ ∑ a : A, σ ω a * 1 := Finset.sum_le_sum fun a _ =>
              mul_le_mul_of_nonneg_left (hL h a).2 ((hσ ω).1 a)
          _ = 1 := by simp [(hσ ω).2]
    have hdiff : randBayesRisk π P L σ - randBayesRisk π Q L σ =
        ∑ h : H, π h * (∑ ω : Ω, P h ω * (∑ a : A, σ ω a * L h a) -
                        ∑ ω : Ω, Q h ω * (∑ a : A, σ ω a * L h a)) := by
      dsimp only [randBayesRisk]
      rw [← Finset.sum_sub_distrib]
      refine Finset.sum_congr rfl fun h _ => by ring
    rw [hdiff]
    calc |∑ h : H, π h * (∑ ω : Ω, P h ω * (∑ a : A, σ ω a * L h a) -
                          ∑ ω : Ω, Q h ω * (∑ a : A, σ ω a * L h a))|
        ≤ ∑ h : H, |π h * (∑ ω : Ω, P h ω * (∑ a : A, σ ω a * L h a) -
                           ∑ ω : Ω, Q h ω * (∑ a : A, σ ω a * L h a))| :=
          Finset.abs_sum_le_sum_abs _ _
      _ = ∑ h : H, π h * |∑ ω : Ω, P h ω * (∑ a : A, σ ω a * L h a) -
                          ∑ ω : Ω, Q h ω * (∑ a : A, σ ω a * L h a)| := by
          refine Finset.sum_congr rfl fun h _ => by rw [abs_mul, abs_of_nonneg (hπ.1 h)]
      _ ≤ ∑ h : H, π h * η := by
          refine Finset.sum_le_sum fun h _ => mul_le_mul_of_nonneg_left ?_ (hπ.1 h)
          exact le_trans (tv_bounded_expectation_diff (hP h) (hQ h)
            (fun ω => ∑ a : A, σ ω a * L h a) (hf_bnd h)) (hTV h)
      _ = η := by rw [← Finset.sum_mul, hπ.2, one_mul]
  have hdet : ∀ δ : Ω → A, |detBayesRisk π P L δ - detBayesRisk π Q L δ| ≤ η := by
    intro δ
    classical
    let σ : Ω → A → ℝ := fun ω a => if a = δ ω then 1 else 0
    have hσ : IsRandRule σ := fun ω =>
      ⟨fun a => by dsimp only [σ]; split_ifs <;> norm_num,
       by dsimp only [σ]; simp⟩
    have hEqP : detBayesRisk π P L δ = randBayesRisk π P L σ := by
      dsimp only [detBayesRisk, randBayesRisk, σ]; simp
    have hEqQ : detBayesRisk π Q L δ = randBayesRisk π Q L σ := by
      dsimp only [detBayesRisk, randBayesRisk, σ]; simp
    rw [hEqP, hEqQ]
    exact hrand σ hσ
  refine ⟨hrand, fun σ_hat σ_star h1 h2 hopt => ?_, hdet, fun δ_hat δ_star hopt => ?_⟩
  · have e1 := (abs_le.mp (hrand σ_hat h1)).2
    have e2 := (abs_le.mp (hrand σ_star h2)).1
    linarith
  · have e1 := (abs_le.mp (hdet δ_hat)).2
    have e2 := (abs_le.mp (hdet δ_star)).1
    linarith

/-- **R38 §5 Non-Transitivity of Positive-Tolerance TV Thresholding:**
Bernoulli laws with parameters `0`, `ε`, and `2ε` (`0 < ε < 1/2`) are valid distributions
satisfying `TV(0, ε) = ε` and `TV(ε, 2ε) = ε`, yet `TV(0, 2ε) = 2ε > ε`. -/
theorem tv_threshold_not_transitive {ε : ℝ} (hε0 : 0 < ε) (hε1 : ε < 1 / 2) :
    let bern : ℝ → Bool → ℝ := fun p b => if b then p else 1 - p
    IsProb (bern 0) ∧ IsProb (bern ε) ∧ IsProb (bern (2 * ε)) ∧
    tvDist (bern 0) (bern ε) = ε ∧
    tvDist (bern ε) (bern (2 * ε)) = ε ∧
    tvDist (bern 0) (bern (2 * ε)) = 2 * ε ∧
    ε < tvDist (bern 0) (bern (2 * ε)) := by
  intro bern
  have hprob : ∀ p : ℝ, 0 ≤ p → p ≤ 1 → IsProb (bern p) := by
    intro p hp0 hp1
    refine ⟨fun b => ?_, ?_⟩
    · cases b <;> dsimp only [bern] <;> simp <;> linarith
    · dsimp only [bern]; rw [Fintype.sum_bool]; simp
  have htv : ∀ a b : ℝ, a ≤ b → tvDist (bern a) (bern b) = b - a := by
    intro a b hab
    dsimp only [tvDist, bern]
    rw [Fintype.sum_bool]
    simp only [↓reduceIte, Bool.false_eq_true]
    rw [abs_of_nonpos (by linarith : a - b ≤ 0), abs_of_nonneg (by linarith : 0 ≤ (1 - a) - (1 - b))]
    ring
  have h1 : tvDist (bern 0) (bern ε) = ε := by rw [htv 0 ε (le_of_lt hε0)]; ring
  have h2 : tvDist (bern ε) (bern (2 * ε)) = ε := by rw [htv ε (2 * ε) (by linarith)]; ring
  have h3 : tvDist (bern 0) (bern (2 * ε)) = 2 * ε := by rw [htv 0 (2 * ε) (by linarith)]; ring
  exact ⟨hprob 0 (le_refl 0) (by norm_num), hprob ε (le_of_lt hε0) (by linarith),
    hprob (2 * ε) (by linarith) (by linarith), h1, h2, h3, by linarith⟩

/-- **R38 §5 Blackwell Post-Processing Monotonicity:**
If `W'` is generated from `W` by a stochastic channel `M(w, w')` (`IsRandRule M`), then:
1. the post-processed kernel `P' h w' = ∑_w P h w * M w w'` preserves `IsProb`;
2. every valid randomized rule `σ'` on `W'` is simulated by `σ(w, a) = ∑_{w'} M(w, w') σ'(w', a)`
   with identical Bayes risk;
3. any lower bound `r` on the Bayes risk achievable from `W` also bounds every valid rule on `W'`
   (so optimal Bayes risk can only stay the same or increase after post-processing). -/
theorem blackwell_postprocessing_monotone {H W W' A : Type*}
    [Fintype H] [Fintype W] [Fintype W'] [Fintype A]
    (π : H → ℝ) (P : H → W → ℝ) (M : W → W' → ℝ) (L : H → A → ℝ)
    (hM : IsRandRule M) :
    let P' : H → W' → ℝ := fun h w' => ∑ w : W, P h w * M w w'
    (∀ h, IsProb (P h) → IsProb (P' h)) ∧
    (∀ σ' : W' → A → ℝ, IsRandRule σ' →
      let σ : W → A → ℝ := fun w a => ∑ w' : W', M w w' * σ' w' a
      IsRandRule σ ∧ randBayesRisk π P L σ = randBayesRisk π P' L σ') ∧
    (∀ r : ℝ, (∀ σ : W → A → ℝ, IsRandRule σ → r ≤ randBayesRisk π P L σ) →
      ∀ σ' : W' → A → ℝ, IsRandRule σ' → r ≤ randBayesRisk π P' L σ') := by
  intro P'
  have hP'prob : ∀ h, IsProb (P h) → IsProb (P' h) := by
    intro h hPh
    constructor
    · intro w'
      exact Finset.sum_nonneg fun w _ => mul_nonneg (hPh.1 w) ((hM w).1 w')
    · calc ∑ w' : W', ∑ w : W, P h w * M w w'
          = ∑ w : W, ∑ w' : W', P h w * M w w' := Finset.sum_comm
        _ = ∑ w : W, P h w * ∑ w' : W', M w w' := by
            refine Finset.sum_congr rfl fun w _ => (Finset.mul_sum _ _ _).symm
        _ = ∑ w : W, P h w := by
            refine Finset.sum_congr rfl fun w _ => by rw [(hM w).2, mul_one]
        _ = 1 := hPh.2
  have hsim : ∀ σ' : W' → A → ℝ, IsRandRule σ' →
      let σ : W → A → ℝ := fun w a => ∑ w' : W', M w w' * σ' w' a
      IsRandRule σ ∧ randBayesRisk π P L σ = randBayesRisk π P' L σ' := by
    intro σ' hσ' σ
    constructor
    · intro w
      constructor
      · intro a
        exact Finset.sum_nonneg fun w' _ => mul_nonneg ((hM w).1 w') ((hσ' w').1 a)
      · calc ∑ a : A, ∑ w' : W', M w w' * σ' w' a
            = ∑ w' : W', ∑ a : A, M w w' * σ' w' a := Finset.sum_comm
          _ = ∑ w' : W', M w w' * ∑ a : A, σ' w' a := by
              refine Finset.sum_congr rfl fun w' _ => (Finset.mul_sum _ _ _).symm
          _ = ∑ w' : W', M w w' := by
              refine Finset.sum_congr rfl fun w' _ => by rw [(hσ' w').2, mul_one]
          _ = 1 := (hM w).2
    · dsimp only [randBayesRisk, P', σ]
      refine Finset.sum_congr rfl fun h _ => ?_
      congr 1
      calc ∑ w : W, P h w * ∑ a : A, (∑ w' : W', M w w' * σ' w' a) * L h a
          = ∑ w : W, ∑ a : A, ∑ w' : W', P h w * M w w' * σ' w' a * L h a := by
            refine Finset.sum_congr rfl fun w _ => ?_
            rw [Finset.mul_sum]
            refine Finset.sum_congr rfl fun a _ => ?_
            rw [Finset.sum_mul, Finset.mul_sum]
            refine Finset.sum_congr rfl fun w' _ => by ring
        _ = ∑ w : W, ∑ w' : W', ∑ a : A, P h w * M w w' * σ' w' a * L h a := by
            refine Finset.sum_congr rfl fun w _ => Finset.sum_comm
        _ = ∑ w' : W', ∑ w : W, ∑ a : A, P h w * M w w' * σ' w' a * L h a := Finset.sum_comm
        _ = ∑ w' : W', (∑ w : W, P h w * M w w') * ∑ a : A, σ' w' a * L h a := by
            refine Finset.sum_congr rfl fun w' _ => ?_
            rw [Finset.sum_mul]
            refine Finset.sum_congr rfl fun w _ => ?_
            rw [Finset.mul_sum]
            refine Finset.sum_congr rfl fun a _ => by ring
  refine ⟨hP'prob, hsim, fun r hr σ' hσ' => ?_⟩
  rcases hsim σ' hσ' with ⟨hσ, heq⟩
  rw [← heq]
  exact hr _ hσ

/-- **R38 §6 Multi-Hop Anchored-Menu TV Drift Bound:**
Along any `k`-hop relay chain `P : Menu → Fin (k + 1) → Ω → ℝ` evaluated on a **fixed**
anchored experiment menu `Menu` with per-hop TV bounds `TV(P p j, P p (j+1)) ≤ η_j`,
end-to-end TV discrepancy satisfies `TV(P p 0, P p k) ≤ min(1, ∑ η_j)` for every `p : Menu`. -/
theorem anchored_menu_multihop_drift {Menu Ω : Type*} [Fintype Ω] :
    ∀ (k : ℕ) (P : Menu → Fin (k + 1) → Ω → ℝ) (η : Fin k → ℝ),
      (∀ p i, IsProb (P p i)) →
      (∀ p (j : Fin k), tvDist (P p j.castSucc) (P p j.succ) ≤ η j) →
      ∀ p : Menu, tvDist (P p 0) (P p (Fin.last k)) ≤ min 1 (∑ j : Fin k, η j)
  | 0, P, η, _, _, p => by
      simp [tvDist_self]
  | k + 1, P, η, hProb, hstep, p => by
      have h1 : tvDist (P p 0) (P p (Fin.last (k + 1))) ≤ 1 :=
        tvDist_le_one (hProb p 0) (hProb p (Fin.last (k + 1)))
      have ih := anchored_menu_multihop_drift k
        (fun q i => P q i.castSucc) (fun j => η j.castSucc)
        (fun q i => hProb q i.castSucc) (fun q j => hstep q j.castSucc) p
      have hih_sum : tvDist (P p 0) (P p (Fin.last k).castSucc) ≤ ∑ j : Fin k, η j.castSucc :=
        le_trans ih (min_le_right _ _)
      have hlast : tvDist (P p (Fin.last k).castSucc) (P p (Fin.last (k + 1))) ≤ η (Fin.last k) := by
        simpa [Fin.succ_last] using hstep p (Fin.last k)
      have hsum : tvDist (P p 0) (P p (Fin.last (k + 1))) ≤ ∑ j : Fin (k + 1), η j := by
        calc tvDist (P p 0) (P p (Fin.last (k + 1)))
            ≤ tvDist (P p 0) (P p (Fin.last k).castSucc) +
              tvDist (P p (Fin.last k).castSucc) (P p (Fin.last (k + 1))) := tvDist_triangle _ _ _
          _ ≤ (∑ j : Fin k, η j.castSucc) + η (Fin.last k) := add_le_add hih_sum hlast
          _ = ∑ j : Fin (k + 1), η j := (Fin.sum_univ_castSucc η).symm
      exact le_min h1 hsum

/-- **R38 §7 Counterexample to Unlimited Compression:**
When admissible questions include reading any coordinate of an `n`-bit string `Fin n → Bool`,
all `2^n` strings occupy distinct operational states; no summary into a finite type `S` with
`|S| < 2^n` can be exact. -/
theorem unlimited_compression_counterexample (n : ℕ) {S : Type*} [Fintype S]
    (hsmall : Fintype.card S < 2 ^ n) :
    let K : Fin n → (Fin n → Bool) → Bool := fun i f => f i
    Function.Injective (stateQuot K) ∧
    ∀ s : (Fin n → Bool) → S, ¬ IsExactSummary K s := by
  intro K
  have hinj : Function.Injective (stateQuot K) := by
    intro f₁ f₂ hq
    have hEq : ∀ i : Fin n, K i f₁ = K i f₂ := Quotient.exact hq
    funext i
    exact hEq i
  refine ⟨hinj, fun s hs => ?_⟩
  have hsinj : Function.Injective s := by
    intro f₁ f₂ hEq
    funext i
    rcases hs i with ⟨g, hg⟩
    change K i f₁ = K i f₂
    rw [hg f₁, hg f₂, hEq]
  have hle : Fintype.card (Fin n → Bool) ≤ Fintype.card S := Fintype.card_le_of_injective s hsinj
  simp only [Fintype.card_fun, Fintype.card_bool, Fintype.card_fin] at hle
  omega

end ErrorBudgetAndBlackwell

end R38OneTrueTheory
