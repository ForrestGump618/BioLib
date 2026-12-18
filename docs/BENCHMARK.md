# BioProof benchmark — v0.1.0 real report

> This benchmark measures whether a pipeline reports the correct **formal status** for statements whose formal status is known. It contains no experimental data and is not a measure of biological prediction accuracy. The tactic scripts and constraint encodings are part of the task definitions, so the arms are not discovering proofs or countermodels from scratch; no from-scratch proof-search arm is implemented.

Full machine-readable result: [benchmarks/v0.1.0.json](benchmarks/v0.1.0.json).

## Run conditions

- Date: 2026-12-18 (Asia/Shanghai).
- Host: `ub` Linux worker, using the real local Lean kernel, built BioLib/Mathlib, and the worker service Python environment.
- Tasks: 14 across six subsets (`deduction`, `intervention`, `counterexample`, `identifiability`, `dynamics`, `conservation`).
- Arms: five (`full`, `lean_only`, `solver_only`, `graph_only`, `random_baseline`, seed 0).
- Kernel available: **yes**. All five arms returned all 14 task results; the JSON parses completely (73,282 bytes). Metrics below are copied from that report, not from an earlier truncated terminal log.
- Evidence: full arm reports zero disagreements with the expectations. `full` formal accuracy 1.000, false-verification rate 0.000.

## Metrics

| arm | status accuracy | verified rate | false verification rate | refutation recall | undetermined rate | assumption disclosure | evidence traceability | coverage | mean runtime (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 1.000 | 0.714 | 0.000 | 1.000 | 0.071 | 1.000 | 0.929 | 1.000 | 1.56 |
| lean_only | 0.143 | 0.786 | 0.091 | 0.000 | 0.214 | 0.348 | 0.786 | 0.333 | 0.08 |
| solver_only | 0.286 | 0.000 | 0.000 | 1.000 | 0.786 | 0.652 | 0.214 | 0.333 | 0.00 |
| graph_only | 0.071 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.167 | 0.00 |
| random_baseline | 0.143 | 0.643 | 0.333 | 0.000 | 0.000 | 0.000 | 0.000 | 0.333 | 0.00 |

`verified_rate` counts reported Proven/Robust/Conditional; `false_verification_rate` is the wrong share of those claims. `refutation_recall` is the share of the three refutable counterexample tasks actually returned as Counterexample. `coverage` is the share of six subsets with at least one matching expectation. `mean_runtime_s` is per-task arm elapsed time in seconds; Lean startup/import and runner cache effects make very small means possible on a warm local host. It is not a benchmark of proof-search speed.

## What the failures of comparison arms show

- **full** combines contradictory-premise screening, the kernel, exact Z3 searches, disclosure and artifacts. It gets all 14 expected statuses, including three counterexamples and the deliberate proof-budget failure `DYN-03`.
- **lean_only** has no solver. In particular it reports `CEX-03` (contradictory record) as Proven/Vacuously accepted rather than Inconsistent: exactly the unsound-but-kernel-accepted failure mode the arm exists to expose. Its false-verification rate is 1/11 ≈ 0.091.
- **solver_only** has no kernel. It returns all three refutation-subset outcomes correctly (two `Counterexample`, one `Inconsistent`) and `Undetermined` on the no-encoding dynamics task, but cannot establish positive proofs and honestly reports Undetermined elsewhere. It is not a prover.
- **graph_only** does no verification and reports Undetermined for every task.
- **random_baseline** shows why guessed “verification” is dangerous: its false-verification rate is about one third while returning any of six statuses uniformly.

## Three previously blocking defects

### DYN-03

The statement — a fixed point of the affine update stays fixed — is true, and the library contains `fixedPoint_persists`. The task intentionally tests bounded proof search: its supplied scripts do not invoke that theorem. The first makes no `simp` progress; the second performs induction and rewrites but leaves the fixed-point step unsolved. The Lean verifier rejects both (including a generated `sorryAx` dependency), so **full returns Undetermined**. It does not borrow the known theorem. The real JSON result records `Undetermined` and an empty axiom list for the rejected attempt.

### CON-02

The balance statement has a valid accepted proof (`intro …; linarith`). The real full arm returns **Conditional**; the kernel reports only `propext`, `Classical.choice`, `Quot.sound`. The prior failure was not a Z3 issue and was partly exposed by locale-dependent output decoding on Windows; the Lean runner now requests UTF-8 explicitly and turns failures into clean rejected results.

### Complete output

The old terminal capture used `tail -120` and lost metrics. The release runs with `--out` and serializes a complete JSON object (or Markdown via `benchmark --markdown --out …`) through the normal report writer. The archived JSON contains all 14 task records and all five arms with 14 results, nine metrics, disagreements and proof details. `test_no_lean_benchmark_report_is_complete_and_reports_disagreements` checks this shape on every test run.

## Status semantics correction

The earlier draft returned `Robust` whenever Lean passed and `searched=True`, even if a search was UNKNOWN or returned no usable result. That is no longer allowed. `Robust` now requires exact `no_counterexample` outcomes for both refutation and necessity; otherwise a kernel-accepted statement is `Proven`. In the solver wrapper an undecidable premise-satisfiability check returns no usable verdict; contradictory premises remain `Inconsistent` only when proven contradictory. This change is independent of the benchmark score and prevents timeout/unknown overclaiming in live discovery.

## Honest scope

- No LLM is used by any arm or task generation.
- No empirical animal/cell measurement is scored.
- Scripts and SMT encodings are supplied in task definitions; this is not from-scratch theorem discovery.
- The result supports reliability of formal-status reporting for this benchmark suite only. It is not evidence that a biological hypothesis is true.
