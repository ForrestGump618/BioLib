# BioLib development log

All dates are 2026-12-18 unless noted. Counts below come from commands actually run on the checkout/workspace; when an earlier handoff disagreed with live source, the source recount is recorded here.

## Phase 0 — recover, privacy cleanup, harden baseline

- Inspected the publishable checkout and public evidence. Private evidence was treated as off-limits; no private claim content was read or copied.
- Removed the embedded biological case registry. Cases now load strictly validated JSON from `evidence/cases.json`; shipped cases are `p53-mdm2`, `p53-mouse`, `p53-cross-context`.
- Removed empty scaffolds and Python bytecode caches, ignored private/local evidence, virtual environments, Lake output, probes, SQLite databases and QA artifacts.
- Initial clean commit: `c50cd83 chore: establish privacy-clean BioLib baseline`.
- Verified actual Lean declarations: **79 standalone `theorem` + 14 `@[simp] theorem` = 93 total**. This corrects the handoff's 79-only count by accounting for the attribute-prefixed declarations rather than calling real Lean theorems lemmas.
- `scripts/privacy_scan.py` with an ephemeral non-repository pattern list: 0 findings at final local run (exact count recorded in final validation section).

## Phase 1 — reasoning soundness and Lean runner

- Added explicit UTF-8/error-replacement decoding for local and SSH Lean subprocesses.
- `try_tactics` and the engine/benchmark arms now independently reject nonstandard axioms such as `sorryAx`; rejected attempts expose an empty accepted-axiom list.
- `decide_status` now promotes to `Robust` only with kernel proof and exact `no_counterexample` outcomes for both necessity and refutation. Missing, unknown or incomplete searches yield `Proven`, never `Robust`.
- Z3 `solve`/`find_witness` distinguish unknown premise satisfiability from inconsistency; the discovery engine and benchmark arms skip positive robustness claims when satisfiability is unknown.
- DYN-03 scripts now deliberately do not invoke the library's `fixedPoint_persists`; both bounded attempts fail.
- Real remote diagnosis before switching to local warm-cache benchmark: DYN-03 `Undetermined`; CON-02 `Conditional` with `propext`, `Classical.choice`, `Quot.sound`.

## Phase 2 — public evidence and explicit bridges

- Curated only public literature via PubMed/Crossref: 9 mouse-context claims added (CLM-0011–CLM-0019), all abstract-level, `pending_verification`, with limitations.
- Verified source records: PMID 7477327 (Jones 1995), PMID 9651526 (Léveillard 1998), PMID 22666487 (Clegg 2012). The second is explicitly the respiratory-epithelium paper, not the different 1998 dental paper.
- Added four bridges: three reviewed within-human modelling assumptions and one `pending_review` human-to-mouse bridge that the store never uses.
- Full public evidence: 19 claims, 4 bridges, 0 validation errors; all 19 still pending; no claim promoted to reviewed.
- Public discovery generates six conditionally supported pattern candidates using curated evidence. No cross-species evidence pair is admitted through the pending bridge.

## Phase 3 — BioAxioms, BioModelIR and theorem compositions

- Implemented seven axiom layers and curated definitions/laws/principles/assumptions without creating Lean global axioms.
- Implemented BioModelIR with all required model element classes, typed fail-closed Lean templates and exact Z3 translations, plus whitelisted AST constraint compiler.
- Generated three new Lean declarations:
  - `biolib_derived_mediation_decomposition_v1` (3 theorem dependencies);
  - `biolib_derived_fixed_point_is_steady_state_v1` (2 dependencies);
  - `biolib_derived_parallel_residual_and_total_v1` (2 dependencies).
- Real Lean accepted all three with `propext`, `Classical.choice`, `Quot.sound`. The parallel proof initially caught a wrong constructor spelling (`.m₁` vs `.m1`); corrected source was re-verified rather than hidden.
- Real source-theorem audit on ub: 93 catalogued declarations audited in one Lean invocation, 93 accepted with standard axioms. Stored in `docs/source_axiom_audit.json`.
- Real `lake build`: completed successfully, 2135 jobs, exit 0 (warnings are Mathlib module-system notices).

## Phase 4 — persistent backend and crawler

- Implemented SQLite WAL workspace, schema, durable crawlers, extraction, formalizer, worker, read-only FastAPI, snapshot tool and CLI.
- Unit/integration tests use an explicit fake Lean runner and fake HTTP transport for deterministic orchestration tests; this is never counted as real kernel evidence.
- Real worker on ub:
  - service active and idle after completing real jobs;
  - one observed snapshot at 15:19 local: 32 crawled papers, 22 stored claims (19 curated public + 3 extracted private), 6 real Lean-backed conditional candidates, 3 newly verified composed theorems, 93 audited source theorems; 0 failed jobs;
  - a precision audit found one automated extraction had mistaken the object of an inhibition phrase for the causal subject. That extracted private claim was retracted; extractor now requires a clause-start subject and handles lowercase gene sentence starts. Final workspace: 32 papers, 21 stored claims (19 curated public + 2 extracted private), 6 candidates.
  - after explicit review of four candidates whose evidence is public curated claims and whose kernel axioms are standard, public candidates = 4; all remain `Conditional` / `Untested`.
- Real snapshot `web/data/snapshot.json` generated by `biolib snapshot` from loopback API: fetched 2026-12-18T07:23:26+00:00; 32 papers, 19 public claims, 4 public candidates, 96 verified theorem records (93 audited source + 3 derived), 16 graph nodes, 17 edges.
- Read-only API exposes no POST/PUT/DELETE route; tests assert 405 for writes and verify private claims/candidates do not leak.

## Phase 5 — benchmark

- Real full run executed on ub against local warm Lean build; complete JSON `docs/benchmarks/v0.1.0.json` (73,282 bytes). All 14 tasks × 5 arms present, kernel available.
- Full arm: formal status accuracy 1.000, false-verification rate 0.000, refutation recall 1.000, assumption disclosure 1.000, traceability 0.929, coverage 1.000, zero disagreements.
- `solver_only`: refutation recall 1.000. `graph_only`: honest Undetermined. `random_baseline`: false-verification 0.333. `lean_only`: fails to identify contradiction, false-verification 0.091.
- `DYN-03`: full `Undetermined`; `CON-02`: full `Conditional` with standard axioms. Full metrics were extracted from the complete JSON rather than truncated terminal output.
- Report and interpretation: `docs/BENCHMARK.md`.

## Phase 6 — frontend, docs, tests, release

- Built static BioExplorer (`web/index.html`, CSS, JavaScript, logo) with seven deep-link views, responsive/glass layout, evidence/proof status separation, graph, activity and snapshot/live labeling.
- Validated real snapshot with `scripts/check_site.py`: 32 papers, 19 public claims, 4 candidates, 96 verified theorems, 16 nodes, 17 edges.
- Added documentation: README, Chinese README, theorem catalogue, architecture, continuous operations, derived theorems, benchmark, roadmap, changelog, contributing and citation metadata.
- Unit/integration suite: 59 tests passed locally after extraction precision fix; also run under Python 3.12 on Linux worker. Test domains include evidence, bridge exactness, verdict semantics, SMT, ranking, benchmark shape, durable queue/recovery, paper/claim/candidate dedupe, all three connectors/parser, extraction, IR both translations, Axioms, formalizer templates, worker end-to-end with fakes, FastAPI privacy/read-only and structural privacy.
- Continuous integration and GitHub Pages workflow added. Public release, Pages status and final remote validation are recorded in the final verification section when published.

## Reproducing checks

```bash
pytest -q
python scripts/privacy_scan.py
python scripts/check_site.py
node --check web/assets/app.js
biolib validate --evidence evidence
biolib benchmark --project . --out docs/benchmarks/v0.1.0.json
```

On a worker with Mathlib restored, the source-theorem audit is:

```bash
PATH="$HOME/.elan/bin:$PATH" PYTHONPATH=src .venv-server/bin/python \
  scripts/verify_source_theorems.py --db "$HOME/BioLib-state/biolib.sqlite3" \
  --report docs/source_axiom_audit.json
```

## Publication and live verification

- GitHub repository created public: `ForrestGump618/BioLib`, with the required description and all nine required topics. Initial implementation pushed as commit `916c6198bbe9fe33fe205d1fa29ef2c713e53ee5` on `main`.
- GitHub Actions **CI** run `50249415291`: completed **success** for Python 3.11, Python 3.12, and **Lean build and axiom audit** on Ubuntu.
- GitHub Pages was enabled with `build_type=workflow`; rerun `50249415347` completed **success** (verify + deploy). `https://forrestgump618.github.io/BioLib/` returns HTTP 200 with the 24,593-byte explorer shell, 212,690-byte JavaScript and 457,180-byte real snapshot.
- Headless Edge against the deployed HTTPS page returned HTTP 200, title `BioExplorer · BioLib 形式生物发现台`, showed `后端快照`, formal/empirical separation, p53 content and research-network links; zero page errors and zero console errors. The explorer displayed 96/96 verified theorem records, 4 approved candidates, 19 public evidence records in the evidence page, and all seven knowledge-layer counts.
- Navigation integration pushed and deployed:
  - AI4S Medicine radar commit `208684f` (subsequently refreshed by its scheduled snapshot workflow): live HTML contains BioLib plus sibling links.
  - Clinical Evidence radar commit `d2d15cb`: live HTML contains BioLib plus sibling links; workflow success.
  - Echo blog commit `549e671`: live homepage contains BioLib, live post `/posts/biolib形式化生物学与自动发现/` returns 200 with title, 93-declaration reconciliation and repository link. Blog unit tests 262 pass; type checks 0 errors/0 warnings; production build succeeded. The repository's pre-existing lint baseline still reports five unrelated errors in old source files; BioLib-related files were separately lint-clean.
- The runtime worker/API on `ub` were restarted with the precision-fixed extractor and final CLI. The SSH forwarding helper was intermittently reset during the final documentation pass, so public pages continue to serve the captured real-backend snapshot independently of that workstation tunnel.
- After the final restart, the live loopback API answered `status=ok`, worker alive, all services **active/enabled**, 57 completed jobs, 0 failed, 0 pending. The worker had advanced continuously from 32 to **39 crawled papers**, 22 stored claims (19 public curated + 3 private extracted, all three from real published abstracts and reviewed for subject accuracy), 7 candidates (4 explicitly public, 3 private), 3 derived theorems, 96 verified theorem records. The final public snapshot was refreshed at `2026-12-18T07:49:23+00:00`; `check_site.py` passes with 39 papers, 19 public claims, 4 public candidates, 96 verified theorems, 16 graph nodes and 17 edges. New private evidence/candidates were not automatically published.

## Phase III — authoritative integration, audit and invalidation

- Corrected context composition: any unspecified condition blocks combination. Withdrew seven legacy pattern candidates from public display (private `withdrawn_for_reaudit`), including the earlier net-sign wording that did not match its formal dominance hypothesis. Corrected assumptions/wording in source patterns.
- Added five reusable Lean templates in `BioLib/PhaseIII/Basic.lean`; real `lake build` completed (2137 jobs) and the real axiom audit accepted all **98** source declarations. Live module/count catalogue updated.
- Added SQLite migrations/tables for authoritative records, import runs, candidate reviews, claim lifecycle and theorem source/verified hashes. Real tests cover transitive theorem invalidation, claim retract/revise, candidate privacy invalidation, structured review rejection and proof-versioned candidate hashing.
- Real ub imports: Reactome 98 (4 records incl selection), SIGNOR Oct2026 (334 incl 333 curated interactions + selection), GO-CAM IL1β model (1), Rhea 143 (41 incl40 reactions + slice). **380 active authoritative records**, original IDs/versions/evidence/licence/literature retained in runtime workspace.
- Generated six edge/record-specific templates with real Lean: all 6 accepted with standard axioms across signal transduction (SIGNOR + two GO-CAM edges), metabolism (Rhea) and dynamics (Reactome-anchored conditional template). Four representative records passed structured reviewer/checklist review and publication; result kind `illustrative_formalization`, not discovery.
- Added BioExplorer 权威知识 browser and “推论与猜想” classification; real API `/api/authority`; snapshot check validates 380 external records, 101 verified theorems, 4 reviewed public illustrative formalizations and public-only evidence links. Final snapshot from live API at `2026-12-18T09:33:07+00:00`: 62 papers, 380 authority records, 101 verified theorems, 4 public candidates.
- Opt-in local LLM advisor added with hard budget/cache/fallback. One actual DeepSeek call uploaded only two public excerpts and consumed **813 total tokens**; two private unverified leads stayed in ignored local output, not public knowledge.
- Biological-expression pass: candidate primary statements are now phrased as biological relations using SIGNOR effect/mechanism and GO-CAM curated entity/function labels (for example MDM2 ubiquitination lowering TP53 protein stability; IL1R1 positively regulating IL1RAP coreceptor activity), while formal affine/mass-action formulas remain in proof details. Earlier math-first candidate wordings were superseded privately; four newly worded conclusions were re-verified by Lean, structurally reviewed and published. Full public snapshot now carries all 380/380 authority records from API capture `2026-12-18T10:08:43+00:00` (69 papers).
