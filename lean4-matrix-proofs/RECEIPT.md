# Verification Receipt — Matrix Lean 4 Formalizations (v1.2)

- **Date:** 2026-12-15 (v1.2). The v1.1 receipt is dated 2026-12-14 (UTC: 2026-12-14T09:07Z).
- **v1.2 change:** Claude (Anthropic) strengthened `ag2_fiber_value_of_deletion` and corrected comments in `R30`, `R37` and `R38`. All seven modules were recompiled and `check_axioms.py` was rerun on 2026-12-15 on the same machine as v1.1, so this is not an independent replay. `R36WaveguideOAI.lean` did not change and `test_signature.py` was not rerun.
- **Authoring & Direction (Neon-Colin Caveat):** Colin N. Kupitz (ORCID: 0000-0002-4943-0859); Lean 4 files drafted and compiled by Neon (Gemini) under explicit Neon-Colin public-release authorization.
- **Toolchain:** `leanprover/lean4:v4.34.1` (Lake 5.0.0), Mathlib `d13f23b723b8a846827a245b89c10fc7d3f11612`.
- **P1 (Kernel & axiom closure):** PASS — **91/91 theorems across 7 modules** (`R30`: 11, `R31`: 13, `R33`: 9, `R34`: 7, `R36`: 10, `R37/R25`: 11, `R38`: 30) compiled with 0 errors, 0 warnings, 0 `sorry`, depending solely on `[propext, Classical.choice, Quot.sound]`.
- **OpenAI Schanuel bridge (`test_signature.py`):** PASS — all 3 bridge theorems in `R36WaveguideOAI.lean` verified against live `OAI.NumberTheory.Transcendence.schanuel` at `openai/math@0a7d702ba75db81ba09de7600adeefcd637588c1` (signature compatibility only; does not rebuild OpenAI's 1.4M-line upstream tree).
- **P3/P4 Status:** Internal blind P3 audits applied and all flagged P0/P1/P2 seams repaired before release; **independent cross-family and outside human mathematical audit OPEN and explicitly requested.**

## File SHA-256 Checksums

| File | Bytes | SHA-256 |
|---|---:|---|
| `lean-toolchain` | 25 | `D5EDBA4E4B8FAAD9C1BAEADB265716D20D03BE4D1A2647DC5E35B0C0325BEA7B` |
| `lakefile.toml` | 662 | `F63334C60644B14A703475140C96801222B890EF75382D407A476E2A81F7036B` |
| `R30ViolationCounts.lean` | 12556 | `DA2C8E65FC6D5004B1B2F39FE31AED13B4018C5808EFB963390E14F7219710CA` |
| `R31PositiveInfinity.lean` | 6140 | `99E1E9B69F36C8FADB31CE6D9FE03FBD816C4D8119CF9BEBFF94144089DD841E` |
| `R33EntropyDimension.lean` | 5098 | `20CA201EA5D762E39DD523F6E62B161DBDCA347223C26B6AA2DB6392D4810947` |
| `R34LadderAndBalance.lean` | 10512 | `6F812DB6D43D8F7431BAE92DB5DDBE6F09B9039BFEACEBDFB47E735700A92038` |
| `R36Waveguide.lean` | 34145 | `94B39DD60556BA46754F6305C6914CA714706BDD10A7DF17F3A512C901BC1BCC` |
| `R36WaveguideOAI.lean` | 2071 | `EAC882F6BCB097C3DC7506D49AE737A65A0F22D03FC04F40BC48AF5FED19AB13` |
| `R37RelaysAndR25Tally.lean` | 13897 | `47E9A6E51154F517DE4EA8165BFA0F6B2192CA1450B56EA2F81040324E24FAEF` |
| `R38OneTrueTheory.lean` | 78301 | `D70D6397B1FAA0E810ABE0CE522A3BA2EBBA642E7B1D352D75B928D8A7B5CA43` |
| `build_all.py` | 2614 | `B0F7AA6A159D5F50A4CD5E6FB304EC9BED707A7C79C2F8E449B3EB602492F8F1` |
| `check_axioms.py` | 7638 | `62ABA6D5B98196B6D6A4AAD2DD90776F7DB3C3155E8912FEF5D042663CEE5E0F` |
| `test_signature.py` | 4194 | `ECF946936D8D428A6C7AB59C61BAC36A062C3D2BBD71A1EF0EF7292F74DBA8A8` |
| `README.md` | 9447 | `C8770A2AF30A90D1C2876BF04D4CC175D2439945FA14A7358ABC60C1F39FC6A3` |
