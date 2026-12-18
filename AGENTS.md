# BioLib agent instructions

1. Read `README.md`, `HANDOFF` context available to the operator, and current git status before changing code. The live checkout is authoritative for counts and test results.
2. Privacy has priority: never copy from a private evidence directory into this repository, never print credentials into files/logs/tests, and never publish unreviewed workspace candidates automatically.
3. Never use `sorry`, `admit`, or a custom global `axiom` to make a theorem pass. Do not claim a kernel run when no Lean kernel actually ran.
4. Only mark candidate theorems verified after a real `LeanRunner.verify` acceptance with whitelisted axioms. Only mark source theorems verified after the actual audit.
5. Keep proof status and empirical status independent. Empirical observations are never global Lean axioms.
6. Unknown/timeout/missing/finite-only searches never promote to `Robust`.
7. Candidate/workspace records are private by default. Public APIs use allow-list queries; no arbitrary execution endpoints.
8. Tests use the fake runner only as a unit fixture. Real acceptance evidence must record host, real reports, and limitations.
9. Do not commit `.venv`, `.lake`, `.biolib_probe`, `state`, `*.local.json`, SQLite databases, QA screenshots, or private material.
10. When source counts and old notes disagree, recount both declaration forms and document the discrepancy instead of repeating a previous number.
