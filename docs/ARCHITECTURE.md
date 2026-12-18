# BioLib architecture

## Knowledge layers

BioLib refuses to collapse different kinds of statement into one “fact” table.

| Layer | Representation | May enter Lean as a global axiom? |
|---|---|---|
| Definitions / formal semantics | Lean `def`, `inductive`, type classes | No; definitions only |
| Physical laws | Scoped curated `knowledge_items` linked to kernel theorems | No |
| Biological principles | Scoped curated principles linked to conditional theorems | No |
| Empirical observations | `Claim` records with provenance, direction, uncertainty and review state | Never |
| Mechanistic assumptions | Explicit model hypotheses or reviewed `BridgeAssumption` | Never |
| Formal theorems | Source declarations or generated derived declarations accepted by Lean | n/a; proved, not assumed |
| Biological predictions | Private discovery candidates; explicitly approved subset in public knowledge layer | Never |

The Lean kernel's standard foundational axioms are audited separately from domain knowledge. An empirical paper sentence is not a Lean axiom.

## Lean library

Nine modules under `BioLib/` define:

- nonnegative amounts and finite sums (`Foundations`);
- causal models with hard interventions and context bridges (`Causality/Basic`);
- explicit mediation, two-pathway and threshold-gate families (`Causality/Models`);
- stoichiometric reaction networks and open balance (`Conservation`);
- proportional resource sharing and capacity-limited flux (`Metabolism`);
- transport conservation (`Transport`);
- affine discrete dynamics, fixed points, contraction, amplification and thresholds (`Dynamics`);
- deterministic observation and parameter symmetries (`Identifiability`).

There are **98 real theorem declarations: 84 standalone + 14 simp-attributed** (v0.1.0 had 93 before five Phase III templates). The catalogue at `docs/theorem_catalog.json` stores every declaration with source location and seven documentation aspects. `docs/source_axiom_audit.json` records an actual `#print axioms` audit of all 93.

## Evidence and statuses

`Claim` follows a strict Pydantic schema. **Phase III rule:** `EvidenceStore.combine` first refuses any context field left unspecified by either claim; unknown is not evidence of equality. Only when both records state every axis does it compute mismatches and consider reviewed bridges. A bridge applies only when its declared mismatch set equals the claims' actual mismatches, in either direction. Only `reviewed` bridges are used. Legacy abstract-level candidates relying on open fields were withdrawn for re-audit.

`reasoning/verdict.py` is the single status chooser:

1. A counterexample satisfying hypotheses and premises ⇒ `Counterexample`.
2. No kernel proof ⇒ `Undetermined`.
3. Kernel proof and a necessity counterexample when hypotheses are dropped ⇒ `Conditional`.
4. Kernel proof and exact no-counterexample results for both necessity and the hypothesis-bearing statement ⇒ `Robust`.
5. Kernel proof but no complete robustness proof (missing, unknown, timeout, finite-only) ⇒ `Proven`.
6. Unsatisfiable premises are short-circuited to `Inconsistent` by callers before positive promotion.

The exact Z3 encodings are over real/rational constraints, not bounded parameter sweeps. Unknown is never treated as unsat. Empirical status is independent and starts at `Untested`.

## BioModelIR

`BioModelIR` is a typed Pydantic object covering entities, contexts, states, observations, reactions, interventions, causal relations, constraints, dynamics, assumptions, theorem/evidence/bridge references.

Translation is explicit and fails closed:

- `to_lean(model)` supports named templates: fixed-point persistence, feedback contraction, mediation decomposition, full mediation, parallel sign, and balance.
- `to_computational(model)` uses the exact corresponding Z3 family. For explicit constraint lists it compiles through a whitelisted AST supporting numbers, declared names, `+ - * /`, comparisons, unary signs and `abs`; attribute access, imports and calls other than `abs` are rejected.
- Unsupported targets raise `UnsupportedModel`.

## Persistent workspace

`src/biolib/knowledge/store.py` implements SQLite WAL with foreign keys and short transactions. Important tables:

- `papers` (canonical record with content hash/version), `paper_versions` (old snapshots), `crawl_state` (durable cursor);
- `jobs` (state/priority/attempts/backoff/lease/result/error) with `BEGIN IMMEDIATE` claiming;
- `claims` (content-hash deduplicated, private by default);
- `knowledge_items` (seven BioAxioms layers);
- `theorem_registry`, `proof_runs`;
- `candidates`, `candidate_evidence`, `candidate_theorems`, `events`, `worker_heartbeats`, `meta`.

The database lives outside the repository by default (`~/BioLib-state/biolib.sqlite3` on the worker host). SQLite stores private extracted statements; they do not become public evidence files.

## Acquisition and extraction

Connectors use public HTTP APIs. PubMed search paginates by `retstart`, persists the next offset after a completed page, fetches XML metadata/abstracts and handles inline markup. Europe PMC stores `cursorMark` and licence text returned by the API. Crossref stores DOI metadata, cursor and supplied licence URL when present. No connector accesses a paywall or fabricates full text.

Rule extraction is active-voice and conservative: recognised molecular symbol, explicit verb, unambiguous species in the sentence/abstract, clause-start subject check, negation filter, deterministic ID and hash. Results are `pending_verification`, carry the exact sentence, and stay private. A precision audit retracts false positives rather than editing public claims.

## Theory loop

`KnowledgeWorker` runs two cooperating cycles:

- **Knowledge growth:** crawl → persist/version → extract pending claims → trigger discovery.
- **Theory growth:** load theorem registry → generate/verify missing derived compositions → load public + workspace claims respecting bridges → pattern candidates → solver + kernel + eight-dimensional ranking → persist private candidates and dependency edges.

Result reuse is both in-process (Lean text cache) and durable (content hashes/unique keys). Repeating a completed cycle does not create new rows; expired leases return running jobs to pending, and a SIGTERM marks the worker stopped without erasing work.

## Public boundary

`server/app.py` has only GET/HEAD/OPTIONS via FastAPI. Public responses are allow-list views: verified theorems, public axioms/observations/approved predictions, public source papers, public claims, approved candidates and sanitized activity. POST/PUT/DELETE have no routes (405). The API binds loopback; it cannot accept Lean code, shell commands, queries to execute, or writes.

`biolib snapshot` calls the running API and writes its responses with capture time. The static BioExplorer defaults to this labeled snapshot. A configured live API is shown only after all read-only endpoints succeed; otherwise the page falls back to the snapshot with an explanation.

## Privacy and release

No private evidence directory is read by the backend or tests. Only public claims/bridges in `evidence/` are curated inputs. Extracted statements and candidates remain in the workspace DB unless explicitly approved. Release archives exclude virtual environments, Lake build caches, runtime state, probes and QA outputs. Public case IDs/files form an explicit allow-list in the privacy tests.
