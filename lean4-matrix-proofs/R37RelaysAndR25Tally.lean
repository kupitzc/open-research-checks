/-
R37 & R25 Formalization: Witness-Checked Semantic Relays and Version-Bound Approval Tallies
Companion Lean 4 formalization to Kupitz (2026), DOI: 10.5281/zenodo.25167962 (R37)
and DOI: 10.5281/zenodo.25168194 (R25).

What this file proves (with zero `sorry` and standard axioms only):
1. R37 Finite Hop-Composition Invariance (every intermediate hop `j`):
   - If every accepted hop in a chain preserves agreement with its predecessor on domain `D`,
     then EVERY hop `j < chain.length` (not just the last) agrees with the canonical source on `D`.
   - Soundness bridge: whenever `disagreements pred p = []` and `sourceVersion` matches,
     `evalPacket p` agrees pointwise with `pred` on all 10 tickets (`PreservesOn Set.univ`),
     and `guardedHop` always preserves `pred`.
2. R37 Exact 10-Ticket Replay Verification (same proposals and outcomes as `check_relay.py`; that
   script binds a SHA-256 of the source and checks witness length, while here the version is a fixed
   label and the witness type `Fin 10 → Bool` has ten entries by construction):
   - Includes `sourceVersion` binding, rejects mismatched versions, verifies all 6 handoff
     proposals sequentially on the actual chained `guardedHop` state, verifies exact `hops = 3`
     accepted transitions, and confirms the shifted `[1..8]` packet preserves total count (`8 = 8`)
     while triggering exact disagreements `[0, 4]`.
3. R25 Version-Bound Approval-Ledger Invariants (Rules R1–R4):
   - Uses an authoritative cell-level `contributors : List String` list (blocking any LLM that
     drafted OR revised the cell, matching R25 R4), proves:
     * R1 (two-sided separation): LLM votes never alter human tally AND human votes never alter LLM tally.
     * R2 (version binding & coordinate isolation): mismatched hash or mismatched coord never alters tally;
       fresh hash with zero matching votes has tally 0.
     * R3 (deduplication idempotence): a duplicate vote from the same reviewer never increases the tally.
     * R4 (no LLM self-approval): any LLM listed in `contributors` cannot increase either tally.
-/
import Mathlib.Data.Set.Basic
import Mathlib.Data.List.Dedup
import Mathlib.Tactic.Common

namespace R37RelaysAndR25Tally

/-! ### Part 1: R37 Finite Hop-Composition Invariance -/

/-- A relay representation `cand` preserves `canon` on declared domain `D`. -/
def PreservesOn {α β : Type*} (D : Set α) (canon : α → β) (cand : α → β) : Prop :=
  ∀ x ∈ D, cand x = canon x

/-- R37 Finite Composition Theorem (every hop `j`):
If every hop `i < chain.length` preserves agreement with its predecessor on `D`,
then every hop `j < chain.length` preserves agreement with the canonical source `src` on `D`. -/
theorem relay_chain_preserves_every_hop {α β : Type*} (D : Set α)
    (chain : List (α → β)) (src : α → β)
    (hstep : ∀ i (hi : i < chain.length),
      PreservesOn D (if _h0 : i = 0 then src else chain[i - 1]'(by omega)) (chain[i]'hi)) :
    ∀ j (hj : j < chain.length), PreservesOn D src (chain[j]'hj) := by
  intro j
  induction j with
  | zero =>
    intro hj x hx
    have h0 := hstep 0 hj x hx
    simpa using h0
  | succ k ih =>
    intro hkj x hx
    have hk : k < chain.length := by omega
    have hcur := hstep (k + 1) hkj x hx
    have hprev := ih hk x hx
    simp only [Nat.succ_ne_zero, ↓reduceDIte] at hcur
    exact hcur.trans hprev

/-! ### Part 2: Exact 10-Ticket Replay Verification (`check_relay.py`) -/

/-- Canonical source predicate on `Fin 10`: tickets `{0,1,2,3,5,6,7,8}` qualify (4 and 9 excluded). -/
def ticketSource (t : Fin 10) : Bool :=
  t.val ≤ 8 && t.val != 4

/-- Compressed interval-plus-exceptions relay packet with `sourceVersion` binding. -/
structure RelayPacket where
  sourceVersion : String
  intervals : List (ℕ × ℕ)
  exceptions : List ℕ
  witness : Fin 10 → Bool

def evalPacket (p : RelayPacket) (t : Fin 10) : Bool :=
  (p.intervals.any (fun iv => iv.1 ≤ t.val && t.val ≤ iv.2)) &&
  !(p.exceptions.contains t.val)

/-- Exact ticket indices where intended predecessor, stated witness, or computed packet disagree. -/
def disagreements (pred : Fin 10 → Bool) (p : RelayPacket) : List ℕ :=
  ((List.finRange 10).filter (fun t =>
    pred t != p.witness t || p.witness t != evalPacket p t)).map Fin.val

/-- Guarded hop transition: accepts only if `sourceVersion` matches AND zero disagreements occur. -/
def guardedHop (expectedVersion : String) (pred : Fin 10 → Bool) (p : RelayPacket) :
    (Fin 10 → Bool) × Bool :=
  if p.sourceVersion == expectedVersion && (disagreements pred p).isEmpty then
    (evalPacket p, true)
  else
    (pred, false)

/-- Soundness bridge from `disagreements = []` to `PreservesOn Set.univ`. -/
theorem disagreements_empty_implies_preserves (pred : Fin 10 → Bool) (p : RelayPacket)
    (hempty : (disagreements pred p).isEmpty = true) :
    PreservesOn Set.univ pred (evalPacket p) := by
  intro t _
  have hnil : disagreements pred p = [] := List.isEmpty_iff.mp hempty
  have hflt : (List.finRange 10).filter (fun u =>
      pred u != p.witness u || p.witness u != evalPacket p u) = [] := by
    unfold disagreements at hnil
    exact List.map_eq_nil_iff.mp hnil
  have hnotmem : t ∉ (List.finRange 10).filter (fun u =>
      pred u != p.witness u || p.witness u != evalPacket p u) := by
    rw [hflt]
    simp
  rw [List.mem_filter] at hnotmem
  have hcond : (pred t != p.witness t || p.witness t != evalPacket p t) = false := by
    by_contra h
    have ht : t ∈ List.finRange 10 := List.mem_finRange t
    have htrue : (pred t != p.witness t || p.witness t != evalPacket p t) = true := by
      cases hval : (pred t != p.witness t || p.witness t != evalPacket p t) <;> simp_all
    exact hnotmem ⟨ht, htrue⟩
  cases hp : pred t <;> cases hw : p.witness t <;> cases he : evalPacket p t <;> simp_all

/-- Every `guardedHop` step unconditionally preserves `pred` on all 10 tickets. -/
theorem guardedHop_preserves (ver : String) (pred : Fin 10 → Bool) (p : RelayPacket) :
    PreservesOn Set.univ pred (guardedHop ver pred p).1 := by
  unfold guardedHop
  split_ifs with h
  · have hemp : (disagreements pred p).isEmpty = true := (Bool.and_eq_true _ _).mp h |>.2
    exact disagreements_empty_implies_preserves pred p hemp
  · intro t _; rfl

def canonVer : String := "r37-ten-ticket-v1"
def prop1        : RelayPacket := ⟨canonVer, [(0, 8)], [4], ticketSource⟩
def prop2_drop4  : RelayPacket := ⟨canonVer, [(0, 8)], [], fun t => t.val ≤ 8⟩
def prop2_repair : RelayPacket := ⟨canonVer, [(0, 3), (5, 8)], [], ticketSource⟩
def prop3_shift  : RelayPacket := ⟨canonVer, [(1, 8)], [], fun t => 1 ≤ t.val && t.val ≤ 8⟩
def prop3_forged : RelayPacket := ⟨canonVer, [(1, 8)], [], ticketSource⟩
def prop3_repair : RelayPacket := ⟨canonVer, [(0, 9)], [4, 9], ticketSource⟩
def prop_badver  : RelayPacket := ⟨"wrong-version", [(0, 8)], [4], ticketSource⟩

/-- Sequential replay of all 6 `check_relay.py` proposals plus version-mismatch rejection,
tracking exact chained state, exact per-step disagreements, and exact count of accepted hops (`3`). -/
theorem ten_ticket_replay_verified :
    let (s1, ok1) := guardedHop canonVer ticketSource prop1
    let d1 := disagreements ticketSource prop1
    let (s2, ok2) := guardedHop canonVer s1 prop2_drop4
    let d2 := disagreements s1 prop2_drop4
    let (s3, ok3) := guardedHop canonVer s2 prop2_repair
    let d3 := disagreements s2 prop2_repair
    let (s4, ok4) := guardedHop canonVer s3 prop3_shift
    let d4 := disagreements s3 prop3_shift
    let (s5, ok5) := guardedHop canonVer s4 prop3_forged
    let d5 := disagreements s4 prop3_forged
    let (s6, ok6) := guardedHop canonVer s5 prop3_repair
    let d6 := disagreements s5 prop3_repair
    let (_, okBad) := guardedHop canonVer s6 prop_badver
    d1 = [] ∧ ok1 = true ∧
    d2 = [4] ∧ ok2 = false ∧
    d3 = [] ∧ ok3 = true ∧
    ((List.finRange 10).countP (evalPacket prop3_shift) =
     (List.finRange 10).countP ticketSource) ∧
    d4 = [0, 4] ∧ ok4 = false ∧
    d5 = [0, 4] ∧ ok5 = false ∧
    d6 = [] ∧ ok6 = true ∧
    okBad = false ∧
    ([ok1, ok2, ok3, ok4, ok5, ok6].countP id = 3) ∧
    (∀ t : Fin 10, s6 t = ticketSource t) := by
  decide

/-! ### Part 3: R25 Version-Bound Approval-Ledger Invariants (Rules R1–R4) -/

inductive ReviewerKind where
  | human
  | llm
  deriving DecidableEq, Repr

structure ApprovalVote where
  coord : String
  contentHash : String
  reviewerId : String
  kind : ReviewerKind
  deriving DecidableEq

/-- Validity predicate enforcing R25 R4 against an authoritative cell-level `contributors` list
(every LLM seat that drafted or revised the cell is excluded; humans may approve their own text
under R25 R5). -/
def validVote (contributors : List String) (v : ApprovalVote) : Bool :=
  match v.kind with
  | .human => true
  | .llm => !(contributors.contains v.reviewerId)

/-- Version-bound count for `(coord, contentHash, kind)` given authoritative cell `contributors`,
deduplicating reviewers (R25 R3). -/
def tallyFor (contributors : List String) (votes : List ApprovalVote)
    (coord hash : String) (k : ReviewerKind) : ℕ :=
  (((votes.filter (fun v =>
      validVote contributors v && v.coord == coord && v.contentHash == hash && v.kind == k)).map
      (fun v => v.reviewerId)).dedup).length

/-- R25 R4 (No LLM Self-Approval across all drafters/revisers):
Any LLM listed in `contributors` changes neither tally. -/
theorem no_llm_contributor_self_approval (contributors : List String) (votes : List ApprovalVote)
    (coord hash id : String) (k : ReviewerKind) (hmem : id ∈ contributors) :
    let selfVote : ApprovalVote := ⟨coord, hash, id, .llm⟩
    tallyFor contributors (selfVote :: votes) coord hash k =
      tallyFor contributors votes coord hash k := by
  simp [tallyFor, validVote, hmem]

/-- R25 R1a (Human/LLM Separation): adding an LLM vote never changes the human tally. -/
theorem llm_vote_preserves_human_tally (contributors : List String) (votes : List ApprovalVote)
    (v : ApprovalVote) (hllm : v.kind = .llm) (coord hash : String) :
    tallyFor contributors (v :: votes) coord hash .human =
      tallyFor contributors votes coord hash .human := by
  simp [tallyFor, hllm]

/-- R25 R1b (Symmetric Separation): adding a human vote never changes the LLM tally. -/
theorem human_vote_preserves_llm_tally (contributors : List String) (votes : List ApprovalVote)
    (v : ApprovalVote) (hhum : v.kind = .human) (coord hash : String) :
    tallyFor contributors (v :: votes) coord hash .llm =
      tallyFor contributors votes coord hash .llm := by
  simp [tallyFor, hhum]

/-- R25 R2a (Hash Non-Transferability): a vote on `h1` never changes the tally on `h2 != h1`. -/
theorem vote_not_transferable_across_hashes (contributors : List String) (votes : List ApprovalVote)
    (v : ApprovalVote) (coord h2 : String) (k : ReviewerKind) (hne : v.contentHash ≠ h2) :
    tallyFor contributors (v :: votes) coord h2 k =
      tallyFor contributors votes coord h2 k := by
  have hbeq : (v.contentHash == h2) = false := beq_false_of_ne hne
  simp [tallyFor, hbeq]

/-- R25 R2b (Coordinate Isolation): a vote on `c1` never changes the tally on `c2 != c1`. -/
theorem vote_not_transferable_across_coords (contributors : List String) (votes : List ApprovalVote)
    (v : ApprovalVote) (c2 hash : String) (k : ReviewerKind) (hne : v.coord ≠ c2) :
    tallyFor contributors (v :: votes) c2 hash k =
      tallyFor contributors votes c2 hash k := by
  have hbeq : (v.coord == c2) = false := beq_false_of_ne hne
  simp [tallyFor, hbeq]

/-- R25 R2c (Full Reset on Revision): if every existing vote targets hashes `!= hNew`,
the tally on `hNew` is identically `0`. -/
theorem tally_zero_on_fresh_hash (contributors : List String) (votes : List ApprovalVote)
    (coord hNew : String) (k : ReviewerKind)
    (hall : ∀ v ∈ votes, v.contentHash ≠ hNew) :
    tallyFor contributors votes coord hNew k = 0 := by
  unfold tallyFor
  have hflt : votes.filter (fun v =>
      validVote contributors v && v.coord == coord && v.contentHash == hNew && v.kind == k) = [] := by
    rw [List.filter_eq_nil_iff]
    intro v hv
    have hbeq : (v.contentHash == hNew) = false := beq_false_of_ne (hall v hv)
    simp [hbeq]
  simp [hflt]

/-- R25 R3 (One Vote Per Agent Per Cell — Deduplication Idempotence):
If `v` is already counted in `votes` (same reviewer, valid, matching coord/hash/kind),
appending a second vote by the same `v.reviewerId` does not increase `tallyFor`. -/
theorem duplicate_reviewer_vote_idempotent (contributors : List String) (votes : List ApprovalVote)
    (v : ApprovalVote) (coord hash : String) (k : ReviewerKind)
    (hprev : ∃ u ∈ votes, validVote contributors u = true ∧
      u.coord = coord ∧ u.contentHash = hash ∧ u.kind = k ∧ u.reviewerId = v.reviewerId) :
    tallyFor contributors (v :: votes) coord hash k =
      tallyFor contributors votes coord hash k := by
  unfold tallyFor
  by_cases hv : (validVote contributors v && v.coord == coord && v.contentHash == hash && v.kind == k) = true
  · simp only [List.filter_cons, hv, ↓reduceIte, List.map_cons]
    have hmem : v.reviewerId ∈
        (votes.filter (fun u =>
          validVote contributors u && u.coord == coord && u.contentHash == hash && u.kind == k)).map
          (fun u => u.reviewerId) := by
      obtain ⟨u, hu, hval, hc, hh, hk, hid⟩ := hprev
      rw [List.mem_map]
      refine ⟨u, ?_, hid⟩
      rw [List.mem_filter]
      exact ⟨hu, by simp [hval, hc, hh, hk]⟩
    rw [List.dedup_cons_of_mem hmem]
  · have hfalse : (validVote contributors v && v.coord == coord && v.contentHash == hash && v.kind == k) = false := by
      cases hval : (validVote contributors v && v.coord == coord && v.contentHash == hash && v.kind == k) <;> simp_all
    simp [hfalse]

end R37RelaysAndR25Tally
