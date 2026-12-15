/-!
# Ladder cover function: the 7k − 5 upper bound for every k ≥ 1

Companion to the protected-ladder results in `research-supplement/ladder-family`.
Core Lean 4 only (no Mathlib). Proves, for every k ≥ 1, that an explicit
AND/OR formula with exactly 7k − 5 binary gates computes the 2 × k ladder
cover function F_k on every input. Upper bound only: no lower bound is claimed here.
-/

namespace LadderUpper

/-- Inputs of the 2 × k ladder. Rows are `false`/`true`, columns are `0 … k-1`.
`x r c` is the private (exterior) bit of vertex (r, c); `rail r i` is the edge
(r, i)–(r, i+1); `rung c` is the edge (false, c)–(true, c). -/
inductive LVar where
  | x (r : Bool) (c : Nat)
  | rail (r : Bool) (i : Nat)
  | rung (c : Nat)
  deriving DecidableEq, Repr

/-- Formulas over fan-in-2 AND/OR (and NOT, which this construction never uses). -/
inductive Formula (α : Type) where
  | var (a : α)
  | not (f : Formula α)
  | and (f g : Formula α)
  | or (f g : Formula α)
  deriving Repr

namespace Formula
variable {α : Type}

def eval (ν : α → Bool) : Formula α → Bool
  | var a => ν a
  | not f => !(eval ν f)
  | and f g => eval ν f && eval ν g
  | or f g => eval ν f || eval ν g

/-- Number of binary AND/OR gates. -/
def size : Formula α → Nat
  | var _ => 0
  | not f => size f
  | and f g => size f + size g + 1
  | or f g => size f + size g + 1

/-- Number of NOT gates. -/
def nots : Formula α → Nat
  | var _ => 0
  | not f => nots f + 1
  | and f g => nots f + nots g
  | or f g => nots f + nots g

/-- OR-chain of a nonempty list of formulas (the empty list maps to the first argument). -/
def disj : Formula α → List (Formula α) → Formula α
  | f, [] => f
  | f, g :: gs => or f (disj g gs)

/-- AND-chain of a nonempty list of formulas. -/
def conj : Formula α → List (Formula α) → Formula α
  | f, [] => f
  | f, g :: gs => and f (conj g gs)

theorem eval_disj (ν : α → Bool) (f : Formula α) (gs : List (Formula α)) :
    eval ν (disj f gs) = (f :: gs).any (eval ν) := by
  induction gs generalizing f with
  | nil => simp [disj]
  | cons g gs ih => simp [disj, eval, ih]

theorem eval_conj (ν : α → Bool) (f : Formula α) (gs : List (Formula α)) :
    eval ν (conj f gs) = (f :: gs).all (eval ν) := by
  induction gs generalizing f with
  | nil => simp [conj]
  | cons g gs ih => simp [conj, eval, ih]

theorem size_disj (f : Formula α) (gs : List (Formula α)) :
    size (disj f gs) = ((f :: gs).map size).sum + gs.length := by
  induction gs generalizing f with
  | nil => simp [disj]
  | cons g gs ih => simp [disj, size, ih]; omega

theorem size_conj (f : Formula α) (gs : List (Formula α)) :
    size (conj f gs) = ((f :: gs).map size).sum + gs.length := by
  induction gs generalizing f with
  | nil => simp [conj]
  | cons g gs ih => simp [conj, size, ih]; omega

theorem nots_disj (f : Formula α) (gs : List (Formula α)) :
    nots (disj f gs) = ((f :: gs).map nots).sum := by
  induction gs generalizing f with
  | nil => simp [disj]
  | cons g gs ih => simp [disj, nots, ih]

theorem nots_conj (f : Formula α) (gs : List (Formula α)) :
    nots (conj f gs) = ((f :: gs).map nots).sum := by
  induction gs generalizing f with
  | nil => simp [conj]
  | cons g gs ih => simp [conj, nots, ih]

end Formula

open Formula

/-- The rail inputs touching vertex (r, c) in a ladder with k columns. -/
def rails (k : Nat) (r : Bool) (c : Nat) : List LVar :=
  (if 0 < c then [LVar.rail r (c - 1)] else []) ++
  (if c + 1 < k then [LVar.rail r c] else [])

/-- **The ladder cover function.** F_k(ν) = 1 iff every vertex (r, c), c < k,
has its private bit on or one of its incident edges (its rung or a rail) on. -/
def F (k : Nat) (ν : LVar → Bool) : Bool :=
  (List.range k).all fun c =>
    [false, true].all fun r =>
      ν (LVar.x r c) || ν (LVar.rung c) || (rails k r c).any ν

/-- OR-chain for vertex (r, c) without its rung: x r c ∨ (its rails). -/
def vtx (k : Nat) (r : Bool) (c : Nat) : Formula LVar :=
  disj (var (LVar.x r c)) ((rails k r c).map var)

/-- Rung term for column c: rung c ∨ (vtx top ∧ vtx bottom). -/
def term (k c : Nat) : Formula LVar :=
  or (var (LVar.rung c)) (and (vtx k false c) (vtx k true c))

/-- **The construction**: AND of the k rung terms. -/
def ladder (k : Nat) : Formula LVar :=
  conj (term k 0) ((List.range' 1 (k - 1)).map (term k))

/-! ### Correctness -/

theorem eval_vtx (k : Nat) (r : Bool) (c : Nat) (ν : LVar → Bool) :
    eval ν (vtx k r c) = (ν (LVar.x r c) || (rails k r c).any ν) := by
  simp [vtx, eval_disj, eval, List.any_map, Function.comp_def]

theorem eval_term (k c : Nat) (ν : LVar → Bool) :
    eval ν (term k c) =
      [false, true].all fun r => ν (LVar.x r c) || ν (LVar.rung c) || (rails k r c).any ν := by
  simp only [term, eval, eval_vtx, List.all_cons, List.all_nil, Bool.and_true]
  cases ν (LVar.rung c) <;> simp [Bool.or_false, Bool.false_or, Bool.or_true, Bool.true_or]

theorem range_eq (k : Nat) (hk : 1 ≤ k) : List.range k = 0 :: List.range' 1 (k - 1) := by
  rw [List.range_eq_range']
  obtain ⟨m, rfl⟩ : ∃ m, k = m + 1 := ⟨k - 1, by omega⟩
  simp [List.range'_succ]

theorem ladder_correct (k : Nat) (hk : 1 ≤ k) (ν : LVar → Bool) :
    eval ν (ladder k) = F k ν := by
  rw [ladder, eval_conj, F, range_eq k hk]
  simp only [List.all_cons, List.all_map, Function.comp_def, eval_term]

/-! ### Gate count -/

theorem size_vtx (k : Nat) (r : Bool) (c : Nat) :
    size (vtx k r c) = (if 0 < c then 1 else 0) + (if c + 1 < k then 1 else 0) := by
  simp only [vtx, size_disj, rails]
  split <;> split <;> simp [size]

theorem size_term (k c : Nat) :
    size (term k c) = 2 * ((if 0 < c then 1 else 0) + (if c + 1 < k then 1 else 0)) + 2 := by
  simp only [term, size, size_vtx]; omega

/-- Gate count of the columns 1 … k−1 (start `s ≥ 1`, length `n`, inside the ladder). -/
theorem size_terms (k : Nat) : ∀ (n s : Nat), 1 ≤ s → s + n ≤ k →
    (((List.range' s n).map (term k)).map size).sum + n
      = 7 * n - (if 0 < n ∧ s + n = k then 2 else 0) := by
  intro n
  induction n with
  | zero => intro s _ _; simp
  | succ n ih =>
    intro s hs hk
    rw [List.range'_succ, List.map_cons, List.map_cons, List.sum_cons, size_term]
    have h := ih (s + 1) (by omega) (by omega)
    generalize (List.map size (List.map (term k) (List.range' (s + 1) n))).sum = S at h ⊢
    repeat' split
    all_goals (repeat' split at h)
    all_goals omega

/-- **Gate count**: the construction uses exactly 7k − 5 binary gates, for every k ≥ 1. -/
theorem ladder_size (k : Nat) (hk : 1 ≤ k) : size (ladder k) = 7 * k - 5 := by
  rw [ladder, size_conj, List.map_cons, List.sum_cons, List.length_map, List.length_range',
    List.map_map]
  have h := size_terms k (k - 1) 1 (Nat.le_refl 1) (by omega)
  rw [List.map_map] at h
  rw [size_term]
  by_cases hk1 : k = 1
  · subst hk1; simp
  · generalize (List.map size (List.map (term k) (List.range' 1 (k - 1)))).sum = S at h ⊢
    repeat' split
    all_goals (repeat' split at h)
    all_goals omega

theorem sum_map_zero {β : Type} (l : List β) : (l.map fun _ => (0 : Nat)).sum = 0 := by
  induction l with
  | nil => rfl
  | cons _ _ ih => simp [ih]

/-- The construction uses no NOT gates: it is a monotone AND/OR formula. -/
theorem ladder_monotone (k : Nat) : nots (ladder k) = 0 := by
  have hv : ∀ r c, nots (vtx k r c) = 0 := by
    intro r c
    simp only [vtx, nots_disj, List.map_cons, List.map_map]
    simp [Function.comp_def, nots, sum_map_zero]
  have ht : ∀ c, nots (term k c) = 0 := by
    intro c; simp [term, nots, hv]
  simp only [ladder, nots_conj, List.map_cons, List.map_map, List.sum_cons, ht]
  simp [Function.comp_def, ht, sum_map_zero]

/-- **Main theorem.** For every k ≥ 1 there is a monotone AND/OR formula with exactly
7k − 5 binary gates that computes the 2 × k ladder cover function on every input. -/
theorem upper_bound_all_k (k : Nat) (hk : 1 ≤ k) :
    ∃ φ : Formula LVar, size φ = 7 * k - 5 ∧ nots φ = 0 ∧ ∀ ν, eval ν φ = F k ν :=
  ⟨ladder k, ladder_size k hk, ladder_monotone k, ladder_correct k hk⟩

-- Sanity checks against the certified small cases (2, 9, 16, 23, 30).
example : size (ladder 1) = 2 := by decide
example : size (ladder 2) = 9 := by decide
example : size (ladder 3) = 16 := by decide
example : size (ladder 5) = 30 := by decide

end LadderUpper

#print axioms LadderUpper.upper_bound_all_k
