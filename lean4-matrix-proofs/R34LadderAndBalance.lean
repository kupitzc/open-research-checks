/-
R34 Formalization: Exact 16-Gate Ladder AST Witness, 3-Bit Balance & NAE Gadget, and Tseitin Parity
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25167495 and 25167562.

What this file proves (with zero `sorry` and standard axioms only):
1. Explicit 16-gate DAG AST witness for the 13-input `ladder16` upper bound (R34 Preprint / §7):
   - Encodes the exact 16-gate netlist from `ladder16.json` as an inspectable `List Gate` AST.
   - Proves formally: `ladder16Gates.length = 16`, `11` OR gates + `5` AND gates, strict
     acyclic fan-in-2 well-formedness (`g_k` only reads wires `< 13 + k`), AND exact functional
     equivalence to `ladderSpec` on ALL `2^13 = 8,192` Boolean inputs (`∀ w : Fin 13 → Bool`).
2. R34 §3 Finite Lemmas (NAE gadget + exhaustive 3-bit truth-table balance classification):
   - Proposition 1 finite gadget check: on all 16 settings of `(a, b, c, z)`,
     `∃ z, NAE(a, b, z) ∧ NAE(!z, c, false) ↔ (a || b || c)`.
   - Exhaustive check of all 256 three-bit truth tables: exact counts `18` coordinate-balanced
     and `4` pair-flat (R34 §8).
   - Proposition 2 local classification lemma: a 3-bit truth table is pair-flat iff it is
     constant (`t = 0` or `t = 255`) or an affine XOR parity (`a ⊕ b ⊕ c` [`t = 150`] or
     `!(a ⊕ b ⊕ c)` [`t = 105`]).
3. Tseitin parity invariant (R34 §4):
   - For any incidence matrix `B` over `ZMod 2` with zero column sums (even edge weight,
     e.g. `2` in any graph), summing `B x + b` over all vertices equals `∑ v, b v`,
     completely independent of `x`.

Scope note: Formalizes the 16-gate upper-bound witness (NOT the 312-case `>= 16` lower bound),
the local NAE gadget & pair-flat classification lemmas (NOT complexity-class reductions), and
the Tseitin parity invariant.
-/
import Mathlib.Data.ZMod.Basic
import Mathlib.Tactic.FinCases
import Mathlib.Algebra.BigOperators.Ring.Finset

open BigOperators

namespace R34LadderAndBalance

/-! ### Part 1: Explicit 16-Gate DAG AST Witness for `ladder16` -/

inductive GateOp where
  | and
  | or
  deriving DecidableEq, Repr

structure Gate where
  op : GateOp
  lhs : ℕ
  rhs : ℕ
  deriving DecidableEq, Repr

/-- Exact 16-gate netlist transcribed verbatim from `ladder16.json` (wires 0..12 inputs, 13..28 gates). -/
def ladder16Gates : List Gate :=
  [ ⟨.or,  0,  7⟩,  -- g13
    ⟨.or, 13,  8⟩,  -- g14
    ⟨.or,  1,  9⟩,  -- g15
    ⟨.or, 15, 10⟩,  -- g16
    ⟨.and, 14, 16⟩, -- g17
    ⟨.or,  6, 17⟩,  -- g18
    ⟨.or,  2,  7⟩,  -- g19
    ⟨.or,  4,  9⟩,  -- g20
    ⟨.and, 19, 20⟩, -- g21
    ⟨.or, 11, 21⟩,  -- g22
    ⟨.or,  3,  8⟩,  -- g23
    ⟨.or,  5, 10⟩,  -- g24
    ⟨.and, 23, 24⟩, -- g25
    ⟨.or, 12, 25⟩,  -- g26
    ⟨.and, 18, 22⟩, -- g27
    ⟨.and, 27, 26⟩  -- g28 (output)
  ]

/-- Strict topological acyclic well-formedness: gate at index `k` (wire `nIn + k`) reads only `< nIn + k`. -/
def isWellFormedDAG (nIn : ℕ) (gates : List Gate) : Bool :=
  (gates.zipIdx).all (fun (g, k) => g.lhs < nIn + k && g.rhs < nIn + k)

/-- Formal AST verification: exactly 16 gates (11 ORs + 5 ANDs) forming a valid fan-in-2 DAG on 13 inputs. -/
theorem ladder16_ast_valid :
    ladder16Gates.length = 16 ∧
    (ladder16Gates.countP (fun g => g.op == .or)) = 11 ∧
    (ladder16Gates.countP (fun g => g.op == .and)) = 5 ∧
    isWellFormedDAG 13 ladder16Gates = true := by
  decide

/-- Evaluate a gate-list DAG on input vector `w : Fin 13 → Bool`, returning wire index 28. -/
def evalWires (w : Fin 13 → Bool) (gates : List Gate) : List Bool :=
  let init : List Bool :=
    [w 0, w 1, w 2, w 3, w 4, w 5, w 6, w 7, w 8, w 9, w 10, w 11, w 12]
  gates.foldl (fun arr g =>
    let a := arr.getD g.lhs false
    let b := arr.getD g.rhs false
    let out := match g.op with | .and => a && b | .or => a || b
    arr ++ [out]) init

def evalLadder16 (w : Fin 13 → Bool) : Bool :=
  (evalWires w ladder16Gates).getD 28 false

/-- Exact 6-vertex ladder cover predicate on 13 Boolean inputs matching `ladder16.json`. -/
def ladderSpec (w : Fin 13 → Bool) : Bool :=
  let v0 := w 0; let v1 := w 1; let v2 := w 2
  let v3 := w 3; let v4 := w 4; let v5 := w 5
  let e01 := w 6; let e02 := w 7; let e03 := w 8
  let e14 := w 9; let e15 := w 10; let e24 := w 11; let e35 := w 12
  (v0 || e01 || e02 || e03) &&
  (v1 || e01 || e14 || e15) &&
  (v2 || e02 || e24) &&
  (v3 || e03 || e35) &&
  (v4 || e14 || e24) &&
  (v5 || e15 || e35)

/-- Direct unrolled form of `evalLadder16 w` (proved equal to `evalLadder16 w` for every `w`). -/
def ladderCircuit16 (w : Fin 13 → Bool) : Bool :=
  let g13 := w 0  || w 7
  let g14 := g13  || w 8
  let g15 := w 1  || w 9
  let g16 := g15  || w 10
  let g17 := g14  && g16
  let g18 := w 6  || g17
  let g19 := w 2  || w 7
  let g20 := w 4  || w 9
  let g21 := g19  && g20
  let g22 := w 11 || g21
  let g23 := w 3  || w 8
  let g24 := w 5  || w 10
  let g25 := g23  && g24
  let g26 := w 12 || g25
  let g27 := g18  && g22
  let g28 := g27  && g26
  g28

theorem evalLadder16_eq_unrolled (w : Fin 13 → Bool) :
    evalLadder16 w = ladderCircuit16 w := by
  simp [evalLadder16, evalWires, ladder16Gates, ladderCircuit16, List.getD]

/-- Fast algebraic/distributive proof on all 13 Boolean inputs (splits on the 3 rung edges only,
avoiding 8,192-term matrix expansion while proving `∀ w : Fin 13 → Bool` identically). -/
theorem evalLadder16_eq_spec (w : Fin 13 → Bool) :
    evalLadder16 w = ladderSpec w := by
  rw [evalLadder16_eq_unrolled]
  unfold ladderCircuit16 ladderSpec
  have h1 : (w 6 || ((w 0 || w 7 || w 8) && (w 1 || w 9 || w 10))) =
      ((w 0 || w 6 || w 7 || w 8) && (w 1 || w 6 || w 9 || w 10)) := by
    cases w 6 <;> cases w 0 <;> cases w 7 <;> cases w 8 <;> cases w 1 <;> cases w 9 <;> cases w 10 <;> rfl
  have h2 : (w 11 || ((w 2 || w 7) && (w 4 || w 9))) =
      ((w 2 || w 7 || w 11) && (w 4 || w 9 || w 11)) := by
    cases w 11 <;> cases w 2 <;> cases w 7 <;> cases w 4 <;> cases w 9 <;> rfl
  have h3 : (w 12 || ((w 3 || w 8) && (w 5 || w 10))) =
      ((w 3 || w 8 || w 12) && (w 5 || w 10 || w 12)) := by
    cases w 12 <;> cases w 3 <;> cases w 8 <;> cases w 5 <;> cases w 10 <;> rfl
  simp only [h1, h2, h3, Bool.and_assoc, Bool.and_left_comm, Bool.and_comm]

/-! ### Part 2: R34 §3 NAE Gadget & Exhaustive 3-Bit Truth-Table Balance Classification -/

/-- Not-All-Equal predicate on 3 Booleans. -/
def nae3 (a b c : Bool) : Bool :=
  !((a == b) && (b == c))

/-- R34 §3 Proposition 1 finite gadget verification:
For every `(a, b, c)`, `(a || b || c)` holds iff there exists `z` satisfying
`NAE(a, b, z) ∧ NAE(!z, c, false)`. -/
theorem nae_gadget_equiv :
    ∀ a b c : Bool,
      ((∃ z : Bool, nae3 a b z = true ∧ nae3 (!z) c false = true) ↔ (a || b || c) = true) := by
  decide

/-- Evaluate a 3-bit truth table encoded as an 8-bit integer `t : Fin 256` on `(a, b, c)`. -/
def evalTable3 (t : Fin 256) (a b c : Bool) : Bool :=
  let idx := (if a then 4 else 0) + (if b then 2 else 0) + (if c then 1 else 0)
  (t.val >>> idx) &&& 1 == 1

/-- Count how many rows of `t` satisfy a predicate `P`. -/
def countRows (t : Fin 256) (P : Bool → Bool → Bool → Bool) : ℕ :=
  (List.finRange 8).countP (fun k =>
    let a := (k.val >>> 2) &&& 1 == 1
    let b := (k.val >>> 1) &&& 1 == 1
    let c := k.val &&& 1 == 1
    evalTable3 t a b c && P a b c)

/-- R34 §3: Coordinate-balanced on all 3 individual coordinates. -/
def isCoordBalanced (t : Fin 256) : Bool :=
  (countRows t (fun a _ _ => a) == countRows t (fun a _ _ => !a)) &&
  (countRows t (fun _ b _ => b) == countRows t (fun _ b _ => !b)) &&
  (countRows t (fun _ _ c => c) == countRows t (fun _ _ c => !c))

/-- R34 §3: Pair-flat (all four pair settings occur equally often on every pair of coordinates). -/
def isPairFlat (t : Fin 256) : Bool :=
  let c00 := countRows t (fun a b _ => !a && !b)
  let c01 := countRows t (fun a b _ => !a && b)
  let c10 := countRows t (fun a b _ => a && !b)
  let c11 := countRows t (fun a b _ => a && b)
  let d00 := countRows t (fun a _ c => !a && !c)
  let d01 := countRows t (fun a _ c => !a && c)
  let d10 := countRows t (fun a _ c => a && !c)
  let d11 := countRows t (fun a _ c => a && c)
  let e00 := countRows t (fun _ b c => !b && !c)
  let e01 := countRows t (fun _ b c => !b && c)
  let e10 := countRows t (fun _ b c => b && !c)
  let e11 := countRows t (fun _ b c => b && c)
  (c00 == c01 && c01 == c10 && c10 == c11) &&
  (d00 == d01 && d01 == d10 && d10 == d11) &&
  (e00 == e01 && e01 == e10 && e10 == e11)

/-- Exact count of coordinate-balanced (18) and pair-flat (4) 3-bit truth tables (R34 §8). -/
def countBoolNat : ℕ → (ℕ → Bool) → ℕ
  | 0, _ => 0
  | n + 1, f => (if f n then 1 else 0) + countBoolNat n f

def isCoordBalancedNat (t : ℕ) : Bool :=
  if h : t < 256 then isCoordBalanced ⟨t, h⟩ else false

def isPairFlatNat (t : ℕ) : Bool :=
  if h : t < 256 then isPairFlat ⟨t, h⟩ else false

set_option maxRecDepth 2000 in
theorem balance_table_counts :
    countBoolNat 256 isCoordBalancedNat = 18 ∧
    countBoolNat 256 isPairFlatNat = 4 := by
  decide

set_option maxRecDepth 2000 in
/-- R34 §3 Proposition 2 local classification lemma:
A 3-bit truth table is pair-flat iff it is constant (`t = 0` or `t = 255`) or an affine XOR parity
function (`a ⊕ b ⊕ c` [`t = 150`] or `!(a ⊕ b ⊕ c)` [`t = 105`]). -/
theorem pairFlat_iff_const_or_xor :
    ∀ t : Fin 256, isPairFlat t = true ↔
      (t.val = 0 ∨ t.val = 255 ∨
       (∀ a b c : Bool, evalTable3 t a b c = xor (xor a b) c) ∨
       (∀ a b c : Bool, evalTable3 t a b c = !(xor (xor a b) c))) := by
  decide

/-! ### Part 3: Tseitin Parity Invariant (R34 §4) -/

/-- R34 §4: For any incidence matrix `B` over `ZMod 2` where every edge `e` has even column weight
(`∑ v, B v e = 0`, in particular `2` for every graph edge), the total parity of the violation
vector `B x + b` equals `∑ v, b v`, completely independent of the edge assignment `x`. -/
theorem tseitin_total_parity {V E : Type*} [Fintype V] [Fintype E]
    (B : V → E → ZMod 2) (hcol : ∀ e : E, ∑ v : V, B v e = 0)
    (x : E → ZMod 2) (b : V → ZMod 2) :
    ∑ v : V, ((∑ e : E, B v e * x e) + b v) = ∑ v : V, b v := by
  rw [Finset.sum_add_distrib, Finset.sum_comm]
  have hzero : ∑ e : E, ∑ v : V, B v e * x e = 0 := by
    apply Finset.sum_eq_zero
    intro e _
    rw [← Finset.sum_mul, hcol e, zero_mul]
  rw [hzero, zero_add]

end R34LadderAndBalance
