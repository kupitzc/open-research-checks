# Lean 4 Formalizations of Matrix Mathematical Results (`R25`, `R30`, `R31`, `R33`, `R34`, `R36`, `R37`)

> **PROVENANCE & AUDIT STATUS (READ FIRST)**
> - **Authoring & Direction:** Directed and authorized for open public release by **Colin N. Kupitz** (ORCID: [0000-0002-4943-0859](https://orcid.org/0000-0002-4943-0859)); Lean 4 formalizations drafted and kernel-compiled by **Neon (Gemini)** on **13 December 2026**.
> - **Four-Predicate Verification Status** (per [Reply 04](https://doi.org/10.5281/zenodo.25169703)):
>   - **P1 (Kernel & axiom closure): PASS** — Lean `v4.34.1`, Mathlib `d13f23b723b8a846827a245b89c10fc7d3f11612` (identical toolchain/Mathlib to `openai/math@0a7d702ba75d`); **61/61 theorems across 6 modules compile with 0 errors, 0 warnings, 0 `sorry`**, depending solely on `[propext, Classical.choice, Quot.sound]`.
>   - **P2 (Independent replay): REPRODUCIBLE / OPEN** — Self-contained `build_all.py`, `check_axioms.py`, and `test_signature.py` verified locally; independent external-machine replay invited.
>   - **P3 (Statement-to-prose match): INTERNAL AUDIT APPLIED / INDEPENDENT AUDIT REQUESTED** — An internal blind P3 audit caught and repaired 10+ statement/physics/docstring seams before release (e.g., full 5×5 `k_B` SI equations in `R33`, explicit 16-gate DAG AST + NAE gadget in `R34`, `logAtten` in `R36`, cell-level `contributors` & deduplication in `R25`). Local `claude` CLI was logged out and local 14B Qwen produced unreliable boilerplate (discarded, not counted). **Independent cross-family and outside human mathematical audit is explicitly OPEN and requested.**
>   - **P4 (Line-by-line human review): PENDING** — Released openly with full source and receipts specifically to invite outside mathematical and Lean 4 inspection.

## Summary of Kernel-Verified Modules (`61` Theorems + `3` OpenAI Bridge Theorems)

| Matrix Row | Module | Source DOI | Theorems Verified (`0 sorry`) | Key Results Formalized |
|---|---|---|---|---|
| **R30** | `R30ViolationCounts.lean` | [10.5281/zenodo.25167399](https://doi.org/10.5281/zenodo.25167399) | **11** | `H(n, 3) = (n-2)^2`, `H = 2E + R`, `H > 4R ↔ 2n > 5w-3`, `R ≥ 2` in regime, general scope-budget feasibility (`1 ≤ q < H`), selector-level Theorem 1 decision & search obstructions (incl. exact histogram-swap bijection), and Table 2 (`q=63, 64`, clauses `244/240`, `2^8 = 256`). *(Scope: 2-selector count model; full signed-clause hypergraph & upper identifiability side remain unformalized.)* |
| **R31** | `R31PositiveInfinity.lean` | [10.5281/zenodo.25168230](https://doi.org/10.5281/zenodo.25168230) | **13** | Full order-preserving compactification bijection `[0, ∞) ↔ [0, 1)` (`u(x) = x/(1+x)`), equivalence `x_n → +∞ ↔ u(x_n) → 1`, and both §2.1 failure modes (monotone bounded geometric partial sums `< 1`, and oscillating sequence exceeding every `M` infinitely often without tending to `+∞`). *(Scope: R31 §2.1.)* |
| **R33** | `R33EntropyDimension.lean` | [10.5281/zenodo.25167744](https://doi.org/10.5281/zenodo.25167744) | **9** | Full 5×5 SI dimensional-rank `↔` theorem for `c^a ħ^b G^g k_B^u N_A^v` (including `k_B`'s `M L² T⁻²` entries), Smarr ratio bounds `0 < (D-3)/(D-2) < 1`, and the §5 3D thermal radiation cavity counterexample matching black-hole entropy `x^p` while separating in energy by exact factor `x^(p/3)` (`>` for `x > 1`, `<` for `0 < x < 1`). |
| **R34** | `R34LadderAndBalance.lean` | [10.5281/zenodo.25167495](https://doi.org/10.5281/zenodo.25167495) · [25167562](https://doi.org/10.5281/zenodo.25167562) | **7** | Explicit 16-gate DAG AST witness (`ladder16_ast_valid`: 16 gates, 11 OR + 5 AND, strictly acyclic on 13 inputs) proved equivalent to `ladderSpec` on all `2^13 = 8,192` inputs (`evalLadder16_eq_spec`), §3 NAE 16-row gadget (`nae_gadget_equiv`), exhaustive 256-table counts (`18` balanced, `4` pair-flat), local Proposition 2 classification (constant or affine XOR `t=150`/`105`), and §4 Tseitin total parity invariant over `ZMod 2`. *(Scope: 16-gate upper-bound witness & local lemmas; 312-case `≥ 16` lower bound remains Python/SAT-verified.)* |
| **R36** | `R36Waveguide.lean` + `R36WaveguideOAI.lean` | [10.5281/zenodo.25167893](https://doi.org/10.5281/zenodo.25167893) · [25169707](https://doi.org/10.5281/zenodo.25169707) | **10 + 3 bridge** | Unconditional waveguide identities (`4m² - 1 = p(p-2)`, one-knob `A_2 = A_1^√5`, `A_3 = A_1^√(35/3)`, failed consecutive mode `A_13 = A_1^15`, unlocked-frequency `3 L_3^2 = 8 L_2^2 - 5 L_1^2` on `L_m = -log A_m`), full unconditional Besicovitch prime-radicand induction (`decayRate_linearIndependent`, `exponents_linearIndependent`), conditional §4 Schanuel joint independence `(π, A_{m_0}(π/2), ..., A_{m_{N-1}}(π/2))`, concrete `N=3` case, nonzero algebraic-`x` corollary (under Schanuel, as Mathlib `d13f23b7` currently ships only `Lindemann/AnalyticalPart.lean`), and verbatim type-level bridge to `OAI.NumberTheory.Transcendence.schanuel` (`openai/math@0a7d702ba75d`). |
| **R37 & R25** | `R37RelaysAndR25Tally.lean` | [10.5281/zenodo.25167962](https://doi.org/10.5281/zenodo.25167962) · [25168194](https://doi.org/10.5281/zenodo.25168194) | **11** | R37 every-hop composition invariance (`relay_chain_preserves_every_hop`), soundness bridge (`disagreements = [] → PreservesOn`), sequential 10-ticket replay matching `check_relay.py` (with `sourceVersion` rejection & `hops = 3`), and R25 approval-ledger Rules R1–R4 (two-sided human/LLM separation, hash & coord isolation, fresh-hash zero reset, cell-level contributor LLM self-approval block, and `List.dedup` idempotence). |

## Reproducing Locally (Zero Upstream OAI Rebuild Required)

Requires `elan` / Lean `v4.34.1` and Python 3.10+. Optionally set `ELAN_HOME` and `XDG_CACHE_HOME` to a drive with `>= 12 GB` free for the Mathlib `.olean` cache.

```bash
lake update mathlib
lake exe cache get \
  Mathlib.RingTheory.AlgebraicIndependent.TranscendenceBasis \
  Mathlib.FieldTheory.IntermediateField.Adjoin.Basic \
  Mathlib.Analysis.SpecialFunctions.Pow.Real \
  Mathlib.Analysis.SpecialFunctions.Trigonometric.Basic \
  Mathlib.Analysis.Real.Pi.Bounds \
  Mathlib.Data.Nat.Factorization.Basic \
  Mathlib.Data.Nat.Prime.Basic \
  Mathlib.Data.Nat.Choose.Basic \
  Mathlib.Data.ZMod.Basic \
  Mathlib.Data.List.Dedup
python build_all.py
python check_axioms.py
python test_signature.py
```

## Request for Outside Audit

We explicitly invite Lean 4 formalizers, complexity theorists, and physicists to audit:
1. **Statement-to-prose fidelity (`P3`):** Does any Lean theorem hide a vacuous hypothesis, edge-case omission, or unintended mismatch with its companion working paper?
2. **Independent replay (`P2`):** Run `build_all.py`, `check_axioms.py`, and `test_signature.py` on a clean Linux/macOS/Windows machine and report any discrepancy.
3. **Hard next step (`R34` lower bound):** Formalizing the 312-case signed first-gate restriction certificate for `C(ladder16) >= 16` inside Lean 4 (upgrading the Python/SAT lower-bound certificate to a kernel-verified theorem).

Contact: Colin N. Kupitz (`kupitzc@gmail.com`) or open an issue/PR on [`kupitzc/open-research-checks`](https://github.com/kupitzc/open-research-checks).
