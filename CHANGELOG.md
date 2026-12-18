# Changelog

All notable changes follow a human-readable release log.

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
