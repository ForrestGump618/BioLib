from __future__ import annotations

import z3
import pytest

from biolib.reasoning.lean import LeanResult, _extract_axioms, _render_script, parse_axiom_report, try_tactics
from biolib.reasoning.smt import SearchOutcome, check_satisfiable, find_witness, solve
from biolib.reasoning.status import ProofStatus
from biolib.reasoning.verdict import decide_status


def outcome(status: str) -> SearchOutcome:
    return SearchOutcome(status=status)


def test_only_kernel_can_produce_positive_statuses():
    assert decide_status(False, outcome("no_counterexample"), outcome("no_counterexample"), True) is ProofStatus.UNDETERMINED
    assert decide_status(True, None, None, False) is ProofStatus.PROVEN
    assert decide_status(True, outcome("counterexample"), outcome("no_counterexample"), True) is ProofStatus.CONDITIONAL
    assert decide_status(True, outcome("counterexample"), outcome("counterexample"), True) is ProofStatus.COUNTEREXAMPLE
    assert decide_status(True, outcome("no_counterexample"), outcome("no_counterexample"), True) is ProofStatus.ROBUST


def test_unknown_timeout_or_missing_search_is_never_robust():
    assert decide_status(True, outcome("no_counterexample"), outcome("unknown"), True) is ProofStatus.PROVEN
    assert decide_status(True, outcome("unknown"), outcome("no_counterexample"), True) is ProofStatus.PROVEN
    assert decide_status(True, outcome("no_counterexample"), None, True) is ProofStatus.PROVEN
    assert decide_status(True, None, outcome("no_counterexample"), True) is ProofStatus.PROVEN
    assert decide_status(True, outcome("no_counterexample"), outcome("no_counterexample"), False) is ProofStatus.PROVEN


def test_solver_returns_exact_counterexample_and_detects_inconsistent_premises():
    x = z3.Real("x")
    variables = {"x": x}
    assert solve(variables, [], x == x).status == "no_counterexample"
    hit = solve(variables, [], x > 0)
    assert hit.status == "counterexample" and hit.model is not None
    assert check_satisfiable(variables, [x > 0, x < 0]).status == "inconsistent"
    assert solve(variables, [x > 0, x < 0], x == 0).status == "inconsistent"
    assert check_satisfiable(variables, [x > -1, x < 1]).status == "satisfiable"


def test_existence_witness_search_is_separate_from_refutation():
    t = z3.Real("t")
    assert find_witness({"t": t}, [], t == 2).status == "witness"
    assert find_witness({"t": t}, [], z3.And(t > 0, t < 0)).status == "no_witness"
    assert find_witness({"t": t}, [t > 0, t < 0], t == 1).status == "inconsistent"


def test_axiom_parsing_and_script_rendering():
    text = "'demo' depends on axioms: [propext, Classical.choice, Quot.sound]"
    assert _extract_axioms(text) == ["propext", "Classical.choice", "Quot.sound"]
    assert _extract_axioms("'demo' does not depend on any axioms") == []
    assert _render_script(["intro x", "rfl"]) == "  intro x\n  rfl"


def test_parse_multiple_axiom_reports_and_reject_invalid_audit_names():
    report = parse_axiom_report("'A.one' depends on axioms: [propext, Quot.sound]\n'B.two' does not depend on any axioms\n")
    assert report == {"A.one": ["propext", "Quot.sound"], "B.two": []}
    from pathlib import Path
    from biolib.reasoning.lean import LeanRunner
    runner = LeanRunner(Path("."), host="ub", timeout=1)
    with pytest.raises(ValueError, match="invalid Lean declaration"):
        runner.audit_axioms(["A.ok\n#eval IO.println"] )


class SequenceRunner:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def verify(self, source, theorem):
        self.calls.append((source, theorem))
        return self.outcomes.pop(0)


def test_try_tactics_accepts_only_a_standard_axiom_kernel_result():
    runner = SequenceRunner([
        LeanResult(ok=False, errors=["failed"]),
        LeanResult(ok=True, axioms=["propext"], elapsed=0.2),
    ])
    script, result = try_tactics(runner, "import BioLib", "True", "demo", [["exact True.intro"], ["trivial"]])
    assert script == "  trivial" and result.ok and len(runner.calls) == 2
    bad = SequenceRunner([LeanResult(ok=True, axioms=["sorryAx"])])
    script, result = try_tactics(bad, "import BioLib", "True", "demo", [["sorry"]])
    assert script is None and not result.ok and result.axioms == ["sorryAx"]
