# Verification Receipt — Matrix Lean 4 Formalizations (v1.0)

- **Date:** 2026-12-13 (UTC: 2026-12-14T04:14Z)
- **Authoring & Direction:** Colin N. Kupitz (ORCID: 0000-0002-4943-0859); Lean 4 files drafted and compiled by Neon (Gemini) under explicit public-release authorization.
- **Toolchain:** leanprover/lean4:v4.34.1 (Lake 5.0.0), Mathlib d13f23b723b8a846827a245b89c10fc7d3f11612.
- **P1 (Kernel & axiom closure):** PASS — 61/61 theorems across 6 modules compiled with 0 errors, 0 warnings, 0 sorry, depending solely on [propext, Classical.choice, Quot.sound].
- **OpenAI Schanuel bridge (`test_signature.py`):** PASS — all 3 bridge theorems in `R36WaveguideOAI.lean` verified against live `OAI.NumberTheory.Transcendence.schanuel` at `openai/math@0a7d702ba75db81ba09de7600adeefcd637588c1` (signature compatibility only; does not rebuild OpenAI's 1.4M-line upstream tree).
- **P3/P4 Status:** Internal blind P3 audit repairs applied; **independent cross-family and outside human mathematical audit OPEN and explicitly requested.**

## File SHA-256 Checksums

| File | Bytes | SHA-256 |
|---|---:|---|
| lean-toolchain | 25 | D5EDBA4E4B8FAAD9C1BAEADB265716D20D03BE4D1A2647DC5E35B0C0325BEA7B |
| lakefile.toml | 600 | 6B0EEF54A4E7FB053077547407F7A59356CAFCA04686443E7F6E6024B18B598D |
| R30ViolationCounts.lean | 12550 | A60A6A09754B893512569C3CCEAC2ECB5A0320DA810582494A262C0622D50E92 |
| R31PositiveInfinity.lean | 6140 | 99E1E9B69F36C8FADB31CE6D9FE03FBD816C4D8119CF9BEBFF94144089DD841E |
| R33EntropyDimension.lean | 5098 | 20CA201EA5D762E39DD523F6E62B161DBDCA347223C26B6AA2DB6392D4810947 |
| R34LadderAndBalance.lean | 10512 | 6F812DB6D43D8F7431BAE92DB5DDBE6F09B9039BFEACEBDFB47E735700A92038 |
| R36Waveguide.lean | 34145 | 94B39DD60556BA46754F6305C6914CA714706BDD10A7DF17F3A512C901BC1BCC |
| R36WaveguideOAI.lean | 2071 | EAC882F6BCB097C3DC7506D49AE737A65A0F22D03FC04F40BC48AF5FED19AB13 |
| R37RelaysAndR25Tally.lean | 13688 | 1D252A691BE7A9958C16F62F044EE4BC1B6750CFBF52D5AA72256799E26DB9C0 |
| build_all.py | 2113 | E92E7354A8973D265AA36EE1C3D40C6766F4723BF67B2E25B3A26CF592160711 |
| check_axioms.py | 5638 | 747136FF04F14D10A27DED92CEB8F98ED294304F36D04328AD62125367879771 |
| test_signature.py | 3819 | A8F52094E17D93DC66FDB3E0F1E576A1F0C66BD6D0354B8EEF447401D36B29B0 |
| README.md | 7238 | FF956523B55AB8E75C5D277C4D44CA89EC2ED7DA0C09BCB72FBBA7796D56EE79 |
