# Phase III audit and authoritative-knowledge report

Date: 2026-12-18. This report records actual checks on the public repository, local test environment and the resident `ub` worker/API workspace.

## 1. Critical audit findings and fixes

| Finding | Severity | Resolution and evidence |
|---|---|---|
| Context fields left `None` were treated as compatible unless both sides differed | high — could merge unspecified tissue/model/time conditions | `combine` now refuses any unspecified field before mismatch/bridge logic. Legacy published pattern candidates were explicitly withdrawn to private `needs_recheck`, and their prediction-layer copies removed. Public evidence still validates; it no longer auto-produces candidates from incomplete contexts. |
| `net_effect_sign` natural wording said the net sign was not determined, while its Lean formula assumed `w1+w2>0` and proved positive effect | high — wrong wording and missing dominance assumption | Statement is now explicitly a conditional prediction; assumptions include activating-arm dominance and additive linearity; failure condition is sum ≤0. Old candidates withdrawn. |
| Linear/additive mediation assumptions absent from some natural candidate disclosures | medium | Added explicit linear/additive model assumptions to downstream/partial mediation patterns. |
| Updated theorem source could keep old `kernel_verified=1` | high — stale proof status | Registry stores source and verified hashes; proof-source hash change invalidates the declaration, transitive derived dependants and linked candidates. Re-verification is required. |
| Publication lacked mandatory structured formal/scientific review | high | `review_candidate(public)` requires named reviewer, scientific note, and four true checks: proof source, standard axioms, evidence traceability, scope/wording. Review row binds to candidate content hash; changed proof gets a new hash and needs re-review. |
| Revised/retracted knowledge did not propagate | high | Claim retraction/revision invalidates linked candidates, marks `needs_recheck`, removes public `AX-PRED` copies and emits an audit event. Authoritative record payload/release changes now invoke the same invalidation path. Tests cover claim revision/retraction, authoritative record update, transitive theorem dependency and removal. |
| Authoritative data not imported; abstract extraction was primary dynamic source | high | Added versioned imports and separate `authoritative_records` / `source_imports`. Abstract extraction remains a conservative private baseline; it is not counted as authoritative curated knowledge. |
| Generated Lean names for two edges from one GO-CAM model collided | medium | Name seed now includes participant labels; regenerated six unique declarations. Superseded pre-review rows remain only as private audit history. |
| Extractor could invert subject of “inhibition of regulator X increased Y” | high for private extraction accuracy | Clause-start subject check added; one private false extraction was retracted, not re-labeled. |
| Frontend labeled all candidates “discovery” and lacked authority browser | medium | New 权威知识 view with sources/versions/evidence/licence/original literature/links; “推论与猜想” replaces “发现候选”; illustrative formalizations visibly marked non-discovery. |
| Source theorem count stale after adding templates | medium | Live source and catalogue now reconcile **84 standalone + 14 simp = 98**. Real kernel audit covers all 98. |

## 2. Real authoritative imports on ub

All records are in the private runtime workspace, retaining raw payload/hash; public snapshot exposes normalized provenance only. Raw third-party database payloads are not committed to the Apache-licensed source tree.

| source | actual release/version observed | records imported | evidence / literature / licence |
|---|---|---:|---|
| Reactome | 98 (`/ContentService/data/database/version`) | 4 (3 curated pathways + selection record) | curated pathway, Summation text/PMID literature where supplied, CC BY 4.0. IDs R-HSA-70171 Glycolysis, R-HSA-109582 Hemostasis, R-HSA-1640170 Cell Cycle. |
| SIGNOR | Oct2026 official latest release (`getLatestRelease.php` content disposition) | 334 (333 causal interactions for human TP53 UniProt P04637 + selection) | original effect/mechanism/PMID/direct/score/sentence, CC BY 4.0 per official About page. Includes SIGNOR-196116 MDM2 down-regulates TP53 by ubiquitination, PMID 22337874. |
| GO-CAM | retrieval stamp 2026-12-18 (API serialization has no single release header) | 1 model (`gomodel:59cc772c00000000`) | IL1β-mediated signaling pathway (Human), 9 activities, 9 downstream causal edges, evidence codes/PMIDs retained, CC BY 4.0. |
| Rhea | release 143, dated 2026-11-04 | 41 (40 real reaction entries + deterministic slice record) | curated stable IDs, definitions, CHEBI equation with coefficients, EC, CC BY 4.0 LICENSE. First reaction RHEA:10000 pentanamide + H2O = pentanoate + NH4(+). |

**Total active authoritative records: 380.** Repeat import returns unchanged and does not duplicate. Writer keeps release version, original IDs, payload hashes and licence. Selection records make explicit these are curated bootstrap subsets, not complete mirrors.

## 3. Three-domain formalization with real Lean

Six generated declarations from authoritative records were actually sent to Lean on ub; all six were accepted with `propext`, `Classical.choice`, `Quot.sound`, and recorded in `proof_runs` (21 proof records total after verification/regeneration runs):

- **Signal transduction — SIGNOR:** MDM2 → TP53 negative-edge model consequence, dependency `BioLib.PhaseIII.negative_edge_decreases`.
- **Signal transduction — GO-CAM:** two distinct curated positive edges in the IL1β model, dependencies `BioLib.PhaseIII.positive_edge_increases`, with edge-specific generated theorem names.
- **Metabolism — Rhea:** RHEA:10000 two-reactant mass-action positive-flux consequence, dependency `BioLib.PhaseIII.mass_action_positive_two_reactants`.
- **Dynamics — Reactome:** Cell Cycle anchored contractive scalar feedback steady-state monotonicity template, dependency `BioLib.PhaseIII.steady_state_monotone_in_drive`. Reactome supplies process identity only; no gain/drive parameters are claimed from it.

Four representative candidates were published only after structured review: one SIGNOR, one GO-CAM, one Rhea and one Reactome. All have `result_kind=illustrative_formalization`, `proof_status=Conditional`, `empirical_status=Untested`, reviewer and four recorded checks. They are **not counted as novel discoveries**.

**Biological expression review:** The primary conclusion text is written in biological language, with the formal formula confined to proof details. Examples from the live reviewed candidates: “在人类细胞中，MDM2 通过泛素化作用使 TP53 的蛋白稳定性（丰度）降低…若把这种负向调控近似为单调响应，那么增强 MDM2 的作用时，TP53 的蛋白稳定性（丰度）应进一步降低”；“在人类 IL-1 信号通路中，GO-CAM 模型记录：IL1R1 直接正向促进 IL1RAP 的共受体活性”；“对 Rhea 记录的反应 RHEA:10000（戊酰胺 + 水 ⇌ 戊酸根 + 铵离子）…正向反应通量为正”；以及以 Reactome 细胞周期为锚点的可收缩负反馈条件性稳态推论。GO-CAM 英文基因/功能标签在展示前做中文短语映射，原始术语、UniProt/GO 标识与原始句子仍保留在 provenance 中。所有生物语境外推均明确列出模型假设、响应强度未知和证据边界。

## 4. Final code/runtime verification

- Local tests: 64 passed before final integration; CI runs Python 3.11/3.12 plus Lean build/audit after push.
- Real source audit: 98/98 verified, report in `docs/source_axiom_audit.json`.
- Real Lean build: 2137 jobs completed successfully including new module.
- Real authority import: Reactome 98, SIGNOR Oct2026, GO-CAM one model, Rhea 143; 380 active records; raw payload hashes/licenses stored in workspace.
- Real formalization: 6/6 generated templates accepted by kernel with standard axioms.
- Real public review records: 4 approved illustrative formalizations, bound to candidate hashes and structured checks; legacy 7 pattern candidates withdrawn/private.
- Live worker continues on ub with `--authority` scheduled refresh; API snapshot is refreshed from loopback only after deployment.
- Public snapshot after biological-expression revision: fetched `2026-12-18T10:08:43+00:00`, 69 public papers, all **380/380** authority records carried, 101 verified theorem records, 4 structured-reviewed conditionally worded conclusions.

## 5. Honest scope

This is a minimal Phase III foundation, not a complete biology axiomatization. Bulk full-release mirrors, additional high-quality databases, LLM-assisted full-text/proof assistance, general natural-language translation, and treating these generic templates as empirical discovery are not claimed. The repository's abstract evidence remains abstract-level pending verification.

## 6. Opt-in bounded LLM advisor

`biolib.knowledge.llm` is an optional helper, never a validator or publisher. The API key stays in memory on the operator workstation (environment or local file); it is not copied into the repository, logs, snapshot or worker host. Only selected public paper titles/short abstract excerpts are sent. Hard limits: one call, 3,100 input chars, 220 output tokens, 35-second timeout, one retry, content-hash cache and deterministic fallback.

One real local DeepSeek advisory call was made on two public excerpts (papers 62 and 61). Usage reported by the API: **655 prompt tokens + 158 completion tokens = 813 total**. Two private suggestions were returned, both clearly marked `llm_unverified_suggestion` in the ignored local output. They were **not** inserted into public evidence, Lean, the authoritative store or the site. No API key was printed or uploaded.
