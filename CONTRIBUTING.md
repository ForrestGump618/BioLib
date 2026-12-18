# Contributing to BioLib

Thank you for helping build a trustworthy formal biology commons.

## Non-negotiable rules

1. **Do not fabricate.** No invented citations, DOIs, PMIDs, experiments, figure panels, kernel results, runtime numbers, or benchmark scores.
2. **Do not fake proofs.** `sorry`, `admit`, or an unreviewed global `axiom` is not an accepted proof. Only the kernel's reported standard axioms count.
3. **Keep statuses separate.** Proof status is formal; empirical status is independent. A conditional theorem is not a validated biological mechanism.
4. **Respect context.** Species, tissue, cell state, disease, experimental model, and time window cannot be silently merged. Add an explicit `BridgeAssumption` with limitations; unreviewed bridges are disabled.
5. **Protect private material.** Never add unpublished project data, private evidence directories, local findings, secrets, or `*.local.json` to this repository. Public contributions use published sources only.
6. **Abstract is not full text.** A claim read only from an abstract stays `pending_verification` with source location and limitations. Never promote it to `reviewed`.
7. **Candidates stay private by default.** Public display of a candidate requires explicit review with a recorded note.
8. **No arbitrary public execution.** Do not add endpoints that accept Lean, shell, SQL, filesystem paths, or arbitrary user queries for execution. Reasoners run internally on generated, bounded jobs with timeouts and axiom checks.

## Development workflow

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[all]"
pytest
```

- Keep Python compatible with 3.11+.
- Core decisions belong in one place: `reasoning/verdict.py` for statuses, `evidence/store.py` for bridge coverage, `discovery/ranking.py` for ranking. Do not fork this logic in an arm or UI.
- Add tests for every bug fix. Mock transports and the test kernel stand-in belong only in `tests/`; never present them as real proof evidence.
- A real Lean proof change must pass `lake build`, the axiom audit, and be reflected in `docs/THEOREMS.md` and `docs/theorem_catalog.json`.
- New biological evidence requires primary bibliographic identifiers, abstract-level wording, and explicit limitations.
- Update `CHANGELOG.md` and `DEVELOPMENT_LOG.md` with actual commands and results.

## Pull request checklist

- [ ] `pytest` passes
- [ ] No private or local-only files are staged
- [ ] Evidence validator reports no errors and no unverified claim is relabelled `reviewed`
- [ ] New/changed Lean declarations build and pass the axiom audit
- [ ] Documentation avoids turning model proofs into empirical claims
- [ ] For site changes, build/test and verify the real deployed URL

By contributing, you agree that your contributions are licensed under Apache-2.0.
