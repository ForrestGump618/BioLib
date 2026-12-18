# Roadmap

## v0.1.0 — foundation and continuous baseline

- [x] Lean library with explicit models and 98 real top-level theorem declarations (Phase III adds five templates)
- [x] Evidence schema and exact bridge mismatch semantics
- [x] Public p53–MDM2 human and mouse abstract-level evidence
- [x] DYN-03, CON-02, full benchmark report and soundness fixes
- [x] BioAxioms seven layers and BioModelIR Lean/SMT translation
- [x] Phase III real Reactome/SIGNOR/GO-CAM/Rhea imports with version/licence provenance
- [x] Phase III strict unknown-context block, structured review and transitive invalidation
- [x] Three-domain formalization: signal transduction, mass-action metabolism, contractive feedback dynamics
- [x] SQLite workspace, persistent queue, retries and restart recovery
- [x] Public incremental connectors for PubMed, Europe PMC and Crossref
- [x] Transparent no-LLM extraction baseline and automated bounded formalizer
- [x] Three real cross-theorem derived proofs
- [x] Private-by-default candidates, explicit review and dependency graph
- [x] Resident worker and read-only API on the worker host
- [x] Static BioExplorer with real snapshot and research-network navigation
- [x] Tests, CI, package/release, Pages deployment and public privacy audit

## Next stages

- Human full-text curation to upgrade appropriate claims from `pending_verification`; store figure/panel and dose details only when actually read.
- Expand source and derived theorem templates across more reusable models (multi-compartment kinetics, resource competition combinations, feedback/gate compositions), with explicit applicability conditions and counterexamples.
- Add controlled LLM-assisted extraction/proof drafting behind deterministic schema/kernel checks; keep the current baseline as default.
- Rich incremental crawling with curator queues, source health and bibliographic version reconciliation.
- Approved authenticated proxy for a live read-only public API if the operator decides to expose it; static snapshot remains a fallback.
- Scale benchmark task families and add independent expert adjudication while retaining the no-biological-accuracy disclaimer.
- Longer-horizon proofs and resource budgets on dedicated isolated Lean workers.
