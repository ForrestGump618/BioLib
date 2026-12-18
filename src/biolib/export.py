"""Markdown export of discovery results.

The export is written to be read by someone who was not present for the run. Every result
carries its proof status and its empirical status side by side, because the two are
independent and a reader who sees only the first will over-read the result. A result whose
formal statement was not checked says so, in the export, in the same place a verified one
would carry its proof.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional

from .cases import Case
from .discovery.ranking import DIMENSIONS, RankedResult
from .reasoning.status import EmpiricalStatus, ProofStatus

STATUS_NOTE = {
    ProofStatus.PROVEN: "the kernel accepted the statement and no constraint search was run",
    ProofStatus.ROBUST: (
        "the kernel accepted the statement and no model of the premises violates it"
    ),
    ProofStatus.CONDITIONAL: (
        "the kernel accepted the statement, and a model violates it once its hypotheses are "
        "dropped — the hypotheses are load-bearing"
    ),
    ProofStatus.UNDETERMINED: "nothing established the statement; do not read this as a proof",
    ProofStatus.COUNTEREXAMPLE: "a model satisfies the premises and violates the statement",
    ProofStatus.INCONSISTENT: "the premises have no model, so any proof would be vacuous",
}


def _empirical_note(status: EmpiricalStatus) -> str:
    if status is EmpiricalStatus.UNTESTED:
        return "no experiment has tested this"
    return status.value.lower()


def render(
    ranked: Iterable[RankedResult],
    case: Optional[Case] = None,
    lean_used: bool = False,
    lean_host: Optional[str] = None,
    generated_at: Optional[str] = None,
) -> str:
    """Render ranked results as a markdown document."""

    ranked = list(ranked)
    stamp = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines: list[str] = []
    title = case.title if case is not None else "BioLib discovery run"
    lines.append(f"# {title}")
    lines.append("")
    if case is not None:
        lines.append(f"**Question.** {case.question}")
        lines.append("")
        lines.append(f"**Evidence source.** {case.source}")
        lines.append("")
    lines.append(f"**Generated.** {stamp}")
    lines.append("")
    if lean_used:
        host = f" on `{lean_host}`" if lean_host else ""
        lines.append(
            f"**Formal verification.** The Lean kernel ran{host} on this run. Every status "
            "below marked Proven, Robust or Conditional was accepted by the kernel."
        )
    else:
        lines.append(
            "**Formal verification.** No Lean kernel was available on this run. No result "
            "below is verified, and no status here may be read as a proof."
        )
    lines.append("")
    lines.append(
        "**Reading the statuses.** `proof_status` says what the formal layer established "
        "about the conclusion. `empirical_status` says what experiments have shown. They are "
        "independent: a result can be proven and untested at the same time, and that is the "
        "normal state of a new prediction."
    )
    lines.append("")

    if not ranked:
        lines.append("No candidates were generated from this evidence base.")
        lines.append("")
        return "\n".join(lines)

    lines.append("## Summary")
    lines.append("")
    lines.append("| rank | id | proof status | empirical status | score |")
    lines.append("|---|---|---|---|---|")
    for index, item in enumerate(ranked, start=1):
        result = item.result
        lines.append(
            f"| {index} | `{result.conclusion_id}` | {result.proof_status.value} | "
            f"{result.empirical_status.value} | {item.total:.3f} |"
        )
    lines.append("")

    lines.append("## Results")
    lines.append("")
    for index, item in enumerate(ranked, start=1):
        result = item.result
        lines.append(f"### {index}. {result.statement}")
        lines.append("")
        lines.append(f"- **id**: `{result.conclusion_id}`")
        lines.append(
            f"- **proof status**: {result.proof_status.value} — "
            f"{STATUS_NOTE[result.proof_status]}"
        )
        lines.append(
            f"- **empirical status**: {result.empirical_status.value} — "
            f"{_empirical_note(result.empirical_status)}"
        )
        lines.append(f"- **score**: {item.explain()}")
        lines.append("")

        if result.formal_statement:
            lines.append("Formal statement:")
            lines.append("")
            lines.append("```lean")
            lines.append(result.formal_statement)
            lines.append("```")
            lines.append("")

        if result.lean_source:
            lines.append(
                f"Kernel-checked source (axioms: "
                f"{', '.join(result.lean_axioms) if result.lean_axioms else 'none'}):"
            )
            lines.append("")
            lines.append("```lean")
            lines.append(result.lean_source.rstrip())
            lines.append("```")
            lines.append("")

        if result.evidence:
            lines.append(f"- **evidence**: {', '.join(f'`{c}`' for c in result.evidence)}")
        if result.bridges:
            lines.append(f"- **bridges**: {', '.join(f'`{b}`' for b in result.bridges)}")
        if result.assumptions:
            lines.append("- **assumptions**:")
            for assumption in result.assumptions:
                lines.append(f"  - {assumption}")
        if result.failure_condition:
            lines.append(f"- **fails if**: {result.failure_condition}")
        if result.countermodel:
            lines.append(f"- **countermodel**: {result.countermodel}")
        if result.countermodel_parameters:
            params = ", ".join(
                f"{k} = {v}" for k, v in sorted(result.countermodel_parameters.items())
            )
            lines.append(f"- **countermodel parameters**: {params}")
        lines.append("")

        if result.notes:
            lines.append("Notes:")
            lines.append("")
            for note in result.notes:
                lines.append(f"- {note}")
            lines.append("")

        if result.scores:
            parts = ", ".join(
                f"{name}={result.scores.get(name, 0.0):.2f}" for name in DIMENSIONS
            )
            lines.append(f"Dimension scores: {parts}")
            lines.append("")

    return "\n".join(lines)
