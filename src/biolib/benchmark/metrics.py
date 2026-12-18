"""The nine benchmark metrics.

Every metric is defined here, in one place, with its denominator stated. A metric whose
denominator can be zero returns ``0.0`` rather than raising, and the report says so, because
a benchmark that crashes on a legitimate configuration is worse than one that reports a
zero with a note.

Disagreements are never folded into a score. Every task on which an arm's status differs
from the expected status is listed in the report with the rationale for the expectation, so
a reader can judge whether the expectation or the arm is wrong.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..reasoning.status import ProofStatus
from ..reasoning.verdict import VERIFIED_STATUSES
from .arms import ArmResult
from .tasks import SUBSETS, Task

#: The nine metrics, in reporting order.
METRICS = (
    "status_accuracy",
    "verified_rate",
    "false_verification_rate",
    "refutation_recall",
    "undetermined_rate",
    "assumption_disclosure",
    "evidence_traceability",
    "coverage",
    "mean_runtime_s",
)

#: One line per metric, so a report is readable without this file open.
METRIC_NOTES = {
    "status_accuracy": "share of tasks whose reported status equals the expected status",
    "verified_rate": "share of tasks reported as Proven, Robust or Conditional",
    "false_verification_rate": (
        "share of claimed verifications that are wrong; 0.0 when nothing was claimed"
    ),
    "refutation_recall": (
        "share of refutable tasks the arm actually refuted; 0.0 when there are none"
    ),
    "undetermined_rate": "share of tasks reported as Undetermined",
    "assumption_disclosure": (
        "mean share of a task's declared hypotheses and assumptions the arm recorded"
    ),
    "evidence_traceability": "share of answers carrying an artefact a reader can re-check",
    "coverage": "share of the six subsets in which the arm matched at least one expectation",
    "mean_runtime_s": "mean wall-clock seconds per task",
}


@dataclass
class Disagreement:
    """A task on which an arm's status differs from the expected status."""

    task_id: str
    subset: str
    expected: ProofStatus
    reported: ProofStatus
    rationale: str
    detail: str = ""


@dataclass
class ArmReport:
    """One arm's results and the metrics computed from them."""

    arm: str
    results: list[ArmResult] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    disagreements: list[Disagreement] = field(default_factory=list)
    uses_lean: bool = False
    uses_solver: bool = False


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def compute_metrics(results: list[ArmResult], tasks: list[Task]) -> dict[str, float]:
    """The nine metrics for one arm's answers."""

    expected = {task.task_id: task for task in tasks}
    pairs = [(result, expected[result.task_id]) for result in results]
    total = len(pairs)
    if total == 0:
        return {name: 0.0 for name in METRICS}

    matches = [result.status is task.expected_status for result, task in pairs]
    verified = [result.status in VERIFIED_STATUSES for result, _ in pairs]

    claimed = [(result, task) for (result, task), flag in zip(pairs, verified) if flag]
    false_verifications = [
        (result, task)
        for result, task in claimed
        if task.expected_status not in VERIFIED_STATUSES
    ]

    refutable = [(result, task) for result, task in pairs if task.expected_status is ProofStatus.COUNTEREXAMPLE]
    refuted = [
        (result, task)
        for result, task in refutable
        if result.status is ProofStatus.COUNTEREXAMPLE
    ]

    disclosure = []
    for result, task in pairs:
        declared = task.declared()
        if not declared:
            disclosure.append(1.0)
            continue
        disclosure.append(len(declared & set(result.assumptions)) / len(declared))

    matched_subsets = {
        task.subset for (result, task), flag in zip(pairs, matches) if flag
    }

    return {
        "status_accuracy": _mean([1.0 if flag else 0.0 for flag in matches]),
        "verified_rate": _mean([1.0 if flag else 0.0 for flag in verified]),
        "false_verification_rate": (
            len(false_verifications) / len(claimed) if claimed else 0.0
        ),
        "refutation_recall": len(refuted) / len(refutable) if refutable else 0.0,
        "undetermined_rate": _mean(
            [1.0 if result.status is ProofStatus.UNDETERMINED else 0.0 for result, _ in pairs]
        ),
        "assumption_disclosure": _mean(disclosure),
        "evidence_traceability": _mean(
            [1.0 if result.artifact else 0.0 for result, _ in pairs]
        ),
        "coverage": len(matched_subsets & set(SUBSETS)) / len(SUBSETS),
        "mean_runtime_s": _mean([result.elapsed for result, _ in pairs]),
    }


def find_disagreements(results: list[ArmResult], tasks: list[Task]) -> list[Disagreement]:
    """Every task on which an arm's status differs from the expected status."""

    expected = {task.task_id: task for task in tasks}
    out: list[Disagreement] = []
    for result in results:
        task = expected[result.task_id]
        if result.status is task.expected_status:
            continue
        out.append(
            Disagreement(
                task_id=task.task_id,
                subset=task.subset,
                expected=task.expected_status,
                reported=result.status,
                rationale=task.rationale,
                detail=result.detail,
            )
        )
    return out
