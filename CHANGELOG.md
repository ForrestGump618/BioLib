# Changelog

All notable changes follow a human-readable release log.

## [0.2.0] — 2026-12-18 — Phase III

### Added

- Real versioned authoritative imports: Reactome 98 (curated pathway bootstrap), SIGNOR Oct2026 human causal neighbours (333 curated relations), GO-CAM IL1β human model, Rhea 143 deterministic 40-reaction slice. Each retains original ID/version/evidence type/literature/licence/source URL and payload hash.
- Deterministic authoritative-record to BioIR/model to Lean pipeline across three domains: signal transduction (SIGNOR/GO-CAM), metabolism (Rhea mass action) and dynamics (Reactome Cell Cycle anchored scalar feedback).
- Five new general Lean templates: positive/negative affine sign, two-negative-edge composition, two-reactant mass-action positivity, steady-state monotonicity in drive.
- Authority browser in BioExplorer, `/api/authority`, source/version/licence/evidence display, and explicit "illustrative formalization, not new discovery" classification.

### Fixed / hardened

- Unknown context fields now fail closed: absence is not treated as equality, so legacy abstract-level candidates are withdrawn rather than silently retained.
- Net-effect candidate wording and hypotheses now agree: positive net sign requires explicit activating-arm dominance; old "wiring alone" mismatch was removed from public view.
- Structured formal + scientific review is mandatory before publication; reviewer, proof source, axiom whitelist, evidence traceability and wording checks are recorded.
- Source proof hashes invalidate old `kernel_verified` status; derived theorem dependants and candidate predictions propagate to `needs_recheck`/private. Claim revision/retraction has the same dependency invalidation and removes public prediction-layer copies.
- Proof source is part of candidate content hash; changed proofs require fresh review and cannot reuse an old approval.
- Extraction precision audit no longer mistakes the object of an inhibition phrase for the causal actor.

### Limits

- Authoritative imports are a curated bootstrap subset, not full database mirrors; GO API version is a retrieval-date stamp.
- Authority templates are conditional consequences only and not empirical discoveries; general natural-language→Lean and LLM-assisted proving remain unimplemented.

## [0.1.0] — 2026-12-18

### Added

- Public BioExplorer glass interface, live-API snapshot capture, and research-network links.
- BioAxioms seven-layer ontology and curated starter definitions/laws/principles/assumptions.
- BioModelIR with explicit Lean and exact-SMT translators and fail-closed targets.
- SQLite WAL workspace, persistent lease queue, crash recovery, retries, proof runs and events.
- Incremental PubMed, Europe PMC and Crossref connectors plus transparent no-LLM relation baseline.
- Automated Lean formalizer with three cross-theorem compositions verified by the kernel.
- Private-by-default candidate workflow, explicit review, dependency graph, read-only FastAPI.
- Expanded public p53–MDM2 evidence to 19 abstract-level claims and four explicit bridges.
- Full theorem catalogue for 93 real declarations, tests, CI, Apache-2.0 license, architecture and operations docs.

### Fixed

- DYN-03 now honestly reports `Undetermined`: its bounded scripts deliberately do not invoke the existing proof of the true statement.
- CON-02 succeeds as `Conditional`; its first generated proof script is accepted.
- Full benchmark reports are emitted as complete JSON/Markdown files rather than truncated terminal excerpts.
- UTF-8 Lean output is decoded explicitly on Windows hosts.
- Timeouts, unknown solver results, absent search and finite-only exploration can no longer be reported as `Robust`.
- Rejected Lean scripts do not surface `sorryAx` as theorem axioms.
- Case registry no longer embeds project-specific biological cases; all shipped metadata is read from public JSON.
- Extractor no longer treats the object of an inhibition phrase as an active causal subject.
- All theorem counting now reconciles 79 standalone declarations plus 14 `@[simp]` declarations = 93.

### Release notes

- Curated evidence remains abstract-level and pending full-text human review; this is intentional.
- Automatic extraction is a private conservative baseline, not publication-ready curation.
- The static site shows a real backend snapshot; no public arbitrary-execution service is opened.
