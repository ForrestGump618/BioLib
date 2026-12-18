"""Run the benchmark and report what happened.

The report is the deliverable, not the score. It states which arms had a kernel available,
lists every disagreement with the rationale for the expectation, and repeats — in the output
itself, not only in this docstring — that none of these numbers is a measure of biological
prediction accuracy.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Optional

from ..reasoning.lean import LeanRunner
from .arms import ARMS, Arm, ArmResult, MaskedTask, build_arms
from .metrics import (
    METRIC_NOTES,
    METRICS,
    ArmReport,
    compute_metrics,
    find_disagreements,
)
from .tasks import SUBSETS, Task, load_tasks

DISCLAIMER = (
    "This benchmark measures whether a pipeline reports the correct formal status for "
    "statements whose formal status is known. It contains no experimental data and is not a "
    "measure of biological prediction accuracy. The tactic scripts and the constraint "
    "encodings are part of the task definitions, so the arms are not searching for proofs or "
    "countermodels from scratch; no from-scratch proof-search arm is implemented."
)


@dataclass
class BenchmarkReport:
    """Everything one benchmark run produced."""

    tasks: list[Task] = field(default_factory=list)
    arms: list[ArmReport] = field(default_factory=list)
    lean_available: bool = False
    lean_host: Optional[str] = None
    seed: int = 0

    # ------------------------------------------------------------------ views

    def by_arm(self, name: str) -> Optional[ArmReport]:
        for report in self.arms:
            if report.arm == name:
                return report
        return None

    def to_dict(self) -> dict:
        return {
            "disclaimer": DISCLAIMER,
            "lean_available": self.lean_available,
            "lean_host": self.lean_host,
            "seed": self.seed,
            "subsets": list(SUBSETS),
            "arms": list(ARMS),
            "metrics": list(METRICS),
            "metric_notes": dict(METRIC_NOTES),
            "task_count": len(self.tasks),
            "tasks": [
                {
                    "task_id": task.task_id,
                    "subset": task.subset,
                    "question": task.question,
                    "statement": task.statement,
                    "expected_status": task.expected_status.value,
                    "rationale": task.rationale,
                    "hypotheses": list(task.hypotheses),
                    "assumptions": list(task.assumptions),
                }
                for task in self.tasks
            ],
            "arm_reports": [
                {
                    "arm": report.arm,
                    "uses_lean": report.uses_lean,
                    "uses_solver": report.uses_solver,
                    "metrics": report.metrics,
                    "results": [
                        {
                            "task_id": result.task_id,
                            "subset": result.subset,
                            "status": result.status.value,
                            "assumptions": list(result.assumptions),
                            "artifact": result.artifact,
                            "detail": result.detail,
                            "elapsed": round(result.elapsed, 3),
                            "lean_axioms": list(result.lean_axioms),
                        }
                        for result in report.results
                    ],
                    "disagreements": [
                        {
                            "task_id": item.task_id,
                            "subset": item.subset,
                            "expected": item.expected.value,
                            "reported": item.reported.value,
                            "rationale": item.rationale,
                            "detail": item.detail,
                        }
                        for item in report.disagreements
                    ],
                }
                for report in self.arms
            ],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def to_markdown(self) -> str:
        lines: list[str] = []
        lines.append("# BioProof benchmark report")
        lines.append("")
        lines.append(f"> {DISCLAIMER}")
        lines.append("")
        lines.append(
            f"- tasks: {len(self.tasks)} across {len(SUBSETS)} subsets "
            f"({', '.join(SUBSETS)})"
        )
        lines.append(f"- arms: {', '.join(ARMS)}")
        lines.append(
            "- Lean kernel available: "
            + (
                f"yes (host `{self.lean_host}`)"
                if self.lean_available
                else "**no** — every arm that needs the kernel reported Undetermined, "
                "and no positive status in this report came from the kernel"
            )
        )
        lines.append(f"- random baseline seed: {self.seed}")
        lines.append("")

        lines.append("## Metrics")
        lines.append("")
        header = "| arm | " + " | ".join(METRICS) + " |"
        lines.append(header)
        lines.append("|" + "---|" * (len(METRICS) + 1))
        for report in self.arms:
            cells = []
            for name in METRICS:
                value = report.metrics.get(name, 0.0)
                cells.append(f"{value:.3f}" if name == "mean_runtime_s" else f"{value:.2f}")
            lines.append(f"| `{report.arm}` | " + " | ".join(cells) + " |")
        lines.append("")
        lines.append("### What each metric means")
        lines.append("")
        for name in METRICS:
            lines.append(f"- `{name}` — {METRIC_NOTES[name]}")
        lines.append("")

        lines.append("## Expected statuses")
        lines.append("")
        lines.append("| task | subset | expected | question |")
        lines.append("|---|---|---|---|")
        for task in self.tasks:
            lines.append(
                f"| `{task.task_id}` | {task.subset} | {task.expected_status.value} | "
                f"{task.question} |"
            )
        lines.append("")

        lines.append("## Disagreements")
        lines.append("")
        any_disagreement = False
        for report in self.arms:
            if not report.disagreements:
                continue
            any_disagreement = True
            lines.append(f"### `{report.arm}`")
            lines.append("")
            for item in report.disagreements:
                lines.append(
                    f"- `{item.task_id}` ({item.subset}): expected "
                    f"**{item.expected.value}**, reported **{item.reported.value}**"
                )
                lines.append(f"  - why the expectation is what it is: {item.rationale}")
                if item.detail:
                    lines.append(f"  - what the arm said: {item.detail}")
            lines.append("")
        if not any_disagreement:
            lines.append("No arm disagreed with any expectation.")
            lines.append("")

        return "\n".join(lines)


def run_benchmark(
    runner: Optional[LeanRunner] = None,
    arms: Optional[list[Arm]] = None,
    seed: int = 0,
    tasks: Optional[list[Task]] = None,
) -> BenchmarkReport:
    """Run every arm over every task and build the report."""

    tasks = tasks if tasks is not None else load_tasks()
    arms = arms if arms is not None else build_arms(runner, seed=seed)
    masked = [MaskedTask.of(task) for task in tasks]

    lean_available = False
    if runner is not None:
        lean_available = runner.available()

    reports: list[ArmReport] = []
    for arm in arms:
        results: list[ArmResult] = [arm.answer(task) for task in masked]
        reports.append(
            ArmReport(
                arm=arm.name,
                results=results,
                metrics=compute_metrics(results, tasks),
                disagreements=find_disagreements(results, tasks),
                uses_lean=arm.uses_lean,
                uses_solver=arm.uses_solver,
            )
        )

    return BenchmarkReport(
        tasks=tasks,
        arms=reports,
        lean_available=lean_available,
        lean_host=runner.host if runner is not None else None,
        seed=seed,
    )


__all__ = ["BenchmarkReport", "DISCLAIMER", "run_benchmark"]
