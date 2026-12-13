# Flexor v1 executable architecture

Established before implementation, 2026-12-01. Source precedence: mission → mathematical conventions → field contracts → observable interface specification → original references. One Python package, one SQLite writer, bounded numerical workers, one frozen local language model. This document describes intended contracts; run receipts determine executed capability.

`K=(T,D,q,E,A,C)` maps to typed records, registered mechanisms, derived numerical state, immutable source ledger, versioned views, and scheduler. Source events are acquired durably before interpretation. Accepted operations are replayed into a candidate snapshot; semantic checks and all affected numerical calculations finish before one transaction publishes record versions and a receipt. Invalid input remains in intake; the previous authoritative revision stays intact.

## Boundaries and ownership

| Module | Owner | Input → output |
|---|---|---|
| `ir.py`, `units.py`, `migration.py` | integrator | strict tagged operations/records, v0.1 → v1 |
| `store.py`, `engine.py`, `cli.py` | integrator | immutable events → validated snapshot → atomic receipt |
| `inference/finite.py` | numeric worker | named variables and factors → bounded exact components |
| `inference/learning.py`, `temporal.py`, `mechanisms.py` | numeric worker | source-indexed observations → NIG/process posterior and predictions |
| `representations/moments.py`, `response.py`, `diffusion.py`, `payload_worker.py` | representation worker | numeric state → views, contracts, bounds and charged recovery |
| `language/` | runtime/language worker | local model proposals and QuerySpec, grounded rendering |
| `controller.py`, integration tests and demonstrations | integrator | immutable snapshots/read sets → concurrent exchange → checked commits |

The public API is `Engine(path).ingest(document, world, event_id, raw_text=None)`, `.ask(query, world)`, `.revise(event_id,replacement)`, `.retract(event_id)`, `.inspect(world)`. CLI commands wrap the same paths. JSON and CSV compile into the same operations as text. No numerical worker receives human prose or imports expected-value fixtures.

## Dependency and transaction rules

Definitions → factors/observations → connected posterior or learned/process state → forecast/moment/response views → answers. A model replacement replays its existing measurements. Source identity is independent of byte identity. Copied lineage contributes no extra likelihood. A second observation needs explicit conditional-independence semantics. Replay and view construction are computations, not acquisition. Every accepted record has a content digest and monotonic version; unchanged unrelated records retain both.

The coordinator uses read versions/digests plus expected write versions. A global revision mismatch alone may be admitted if every read dependency is unchanged; stale dependencies reject. Worker delivery is idempotent. Cyclic dependency proposals and work-budget exhaustion have typed errors. A stop flag prevents new work; bounded jobs join and open transactions roll back or finish before checkpoint.

Exact finite inference is per connected component, capped at 4096 assignments before allocation. Diffusion operates on typed incidence graphs and only prioritizes work; required dependency propagation remains exhaustive. Repeated query has no temporal side effects. Process time is integer steps under a declared timestep, separate from record time/revision.

All persisted arrays are float64 with named axes/domain order, shape/dtype/units and model/basis versions. Content-addressed NumPy blobs use `allow_pickle=False`. Blob publication precedes referencing commits. Orphan blobs may remain after failure; this mission does not delete them.

The answer layer reads computed state, never recomputes factual answers from raw prose. Results distinguish exact/bounded/approximate/ambiguous/needs_refinement/unsupported/inconsistent/rejected/stale/failed. Optional model phrasing cannot supply numeric facts. The inspector is an explicitly labeled replay of saved run data.
