"""The ``biolib`` command line.

Six subcommands, one per capability the specification asks for, plus ``cases`` for
discovery. No subcommand requires an LLM API key, because v1 uses no LLM anywhere: the
kernel and the constraint solver are the only components that decide anything, and the
LLM-assist hook the roadmap describes is not implemented.

Every command states, in its own output, whether a Lean kernel actually ran. A run without a
kernel produces results, but it produces no proofs, and the output says so where a proof
would otherwise appear.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .benchmark import METRICS, run_benchmark
from .cases import load_case, load_registry
from .discovery import DiscoveryEngine, EngineConfig, RankingWeights
from .discovery.patterns import Candidate, generate_candidates
from .evidence import EvidenceStore, validate_directory
from .export import render
from .reasoning import LeanRunner
from .reasoning.status import ReasoningResult


# ---------------------------------------------------------------------- helpers


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--evidence",
        type=Path,
        default=Path("evidence"),
        help="evidence directory (default: evidence)",
    )
    parser.add_argument(
        "--project",
        type=Path,
        default=Path("."),
        help="BioLib Lean project directory (default: .)",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="run Lean over ssh on this host instead of locally",
    )
    parser.add_argument(
        "--remote-project",
        default=None,
        help="project directory on the remote host (default: the local path)",
    )
    parser.add_argument(
        "--timeout", type=int, default=300, help="seconds allowed per Lean invocation"
    )
    parser.add_argument(
        "--no-lean",
        action="store_true",
        help="do not run the Lean kernel at all; no result will be verified",
    )


def _runner(args: argparse.Namespace) -> Optional[LeanRunner]:
    if args.no_lean:
        return None
    return LeanRunner(
        args.project,
        host=args.host,
        timeout=args.timeout,
        remote_project_dir=args.remote_project,
    )


def _store(args: argparse.Namespace, case_id: Optional[str]) -> tuple[Optional[object], EvidenceStore]:
    if case_id is None:
        return None, EvidenceStore.from_dir(args.evidence)
    case, store = load_case(case_id, args.evidence)
    return case, store


def _kernel_notice(runner: Optional[LeanRunner], args: argparse.Namespace) -> tuple[str, bool]:
    """One line saying whether a kernel ran, and whether it is usable."""

    if runner is None:
        return "no Lean kernel was used (--no-lean); nothing below is verified", False
    if not runner.available():
        where = f"on {args.host}" if args.host else "locally"
        return (
            f"the Lean kernel is not usable {where}; nothing below is verified",
            False,
        )
    where = f"on {args.host}" if args.host else "locally"
    return f"the Lean kernel ran {where}", True


def _result_dict(result: ReasoningResult) -> dict:
    return {
        "conclusion_id": result.conclusion_id,
        "statement": result.statement,
        "proof_status": result.proof_status.value,
        "empirical_status": result.empirical_status.value,
        "search_kind": result.search_kind.value,
        "formal_statement": result.formal_statement,
        "lean_theorem": result.lean_theorem,
        "lean_source": result.lean_source,
        "lean_axioms": list(result.lean_axioms),
        "assumptions": list(result.assumptions),
        "evidence": list(result.evidence),
        "bridges": list(result.bridges),
        "countermodel": result.countermodel,
        "countermodel_parameters": dict(result.countermodel_parameters),
        "failure_condition": result.failure_condition,
        "notes": list(result.notes),
        "scores": dict(result.scores),
    }


# ---------------------------------------------------------------------- validate


def cmd_validate(args: argparse.Namespace) -> int:
    issues = validate_directory(args.evidence)
    errors = [issue for issue in issues if issue.severity == "error"]
    warnings = [issue for issue in issues if issue.severity != "error"]

    if args.json:
        print(
            json.dumps(
                {
                    "evidence": str(args.evidence),
                    "errors": [{"path": i.path, "message": i.message} for i in errors],
                    "warnings": [{"path": i.path, "message": i.message} for i in warnings],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 1 if errors else 0

    print(f"evidence directory: {args.evidence}")
    for issue in errors:
        print(f"  error   {issue.path}: {issue.message}")
    for issue in warnings:
        print(f"  warning {issue.path}: {issue.message}")
    if errors:
        print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
        return 1

    store = EvidenceStore.from_dir(args.evidence)
    pending = [
        claim for claim in store.claims if claim.review_status.value == "pending_verification"
    ]
    print(f"{len(store.claims)} claim(s), {len(store.bridges)} bridge(s), no errors")
    if pending:
        print(
            f"  {len(pending)} claim(s) are pending_verification: "
            f"{', '.join(c.claim_id for c in pending)}"
        )
    if warnings:
        print(f"  {len(warnings)} warning(s)")
    return 0


# ---------------------------------------------------------------------- cases


def cmd_cases(args: argparse.Namespace) -> int:
    registry = load_registry(args.evidence)
    if args.json:
        print(
            json.dumps(
                {
                    "cases": [
                        {
                            "case_id": case.case_id,
                            "title": case.title,
                            "question": case.question,
                            "claim_files": list(case.claim_files),
                            "source": case.source,
                            "focus": list(case.focus),
                        }
                        for case in sorted(registry.values(), key=lambda item: item.case_id)
                    ]
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    for case in sorted(registry.values(), key=lambda item: item.case_id):
        print(f"{case.case_id}")
        print(f"  {case.title}")
        print(f"  {case.question}")
        print(f"  claims: {', '.join(case.claim_files)}")
        print(f"  source: {case.source}")
        print()
    return 0


# ---------------------------------------------------------------------- discover


def cmd_discover(args: argparse.Namespace) -> int:
    case, store = _store(args, args.case)
    runner = _runner(args)
    notice, kernel = _kernel_notice(runner, args)

    engine = DiscoveryEngine(
        store,
        runner=runner,
        weights=RankingWeights(),
        config=EngineConfig(use_lean=runner is not None, use_solver=not args.no_solver),
    )
    ranked = engine.discover()
    if args.top:
        ranked = ranked[: args.top]

    if args.json:
        print(
            json.dumps(
                {
                    "case": case.case_id if case is not None else None,
                    "kernel": kernel,
                    "kernel_notice": notice,
                    "results": [
                        {**_result_dict(item.result), "total": item.total, "breakdown": item.breakdown}
                        for item in ranked
                    ],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    if args.markdown:
        print(
            render(
                ranked,
                case=case,
                lean_used=kernel,
                lean_host=args.host,
            )
        )
        return 0

    if case is not None:
        print(f"case: {case.case_id} — {case.title}")
        print(f"question: {case.question}")
    print(f"kernel: {notice}")
    print(f"candidates: {len(ranked)}")
    print()
    for index, item in enumerate(ranked, start=1):
        result = item.result
        print(f"{index:2d}. {result.conclusion_id}")
        print(f"    proof status:     {result.proof_status.value}")
        print(f"    empirical status: {result.empirical_status.value}")
        print(f"    score:            {item.total:.3f}")
        print(f"    statement:        {result.statement}")
        if result.evidence:
            print(f"    evidence:         {', '.join(result.evidence)}")
        if result.bridges:
            print(f"    bridges:          {', '.join(result.bridges)}")
        if result.lean_axioms:
            print(f"    lean axioms:      {', '.join(result.lean_axioms)}")
        if result.countermodel:
            print(f"    countermodel:     {result.countermodel}")
        for note in result.notes:
            print(f"    note:             {note}")
        print()
    return 0


# ---------------------------------------------------------------------- prove / counterexample


def _candidates_for_claim(store: EvidenceStore, claim_id: str) -> list[Candidate]:
    return [
        candidate
        for candidate in generate_candidates(store)
        if claim_id in candidate.evidence
    ]


def _check_claim(store: EvidenceStore, claim_id: str) -> Optional[str]:
    try:
        store.claim(claim_id)
    except KeyError:
        return f"no claim with id {claim_id!r} in this evidence base"
    return None


def cmd_prove(args: argparse.Namespace) -> int:
    case, store = _store(args, args.case)
    problem = _check_claim(store, args.claim)
    if problem is not None:
        print(problem, file=sys.stderr)
        return 2

    runner = _runner(args)
    notice, kernel = _kernel_notice(runner, args)
    engine = DiscoveryEngine(
        store, runner=runner, config=EngineConfig(use_lean=runner is not None, use_solver=True)
    )

    candidates = _candidates_for_claim(store, args.claim)
    if not candidates:
        print(f"claim {args.claim} is in the evidence base, but no inference pattern produced")
        print("a candidate conclusion that uses it. Nothing was proved, and nothing was refuted.")
        return 0

    results = [engine.evaluate(candidate) for candidate in candidates]

    if args.json:
        print(
            json.dumps(
                {
                    "claim": args.claim,
                    "kernel": kernel,
                    "kernel_notice": notice,
                    "results": [_result_dict(result) for result in results],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    claim = store.claim(args.claim)
    print(f"claim {args.claim}: {claim.subject} —{claim.relation}→ {claim.object}")
    print(f"  context: {claim.species}, {claim.tissue or 'tissue unspecified'}")
    print(f"  review status: {claim.review_status.value}")
    print(f"kernel: {notice}")
    print()
    for result in results:
        print(f"{result.conclusion_id}")
        print(f"  proof status: {result.proof_status.value}")
        print(f"  statement:    {result.statement}")
        if result.formal_statement:
            print(f"  formal:       {result.formal_statement}")
        if result.lean_source:
            print(f"  lean axioms:  {', '.join(result.lean_axioms) or 'none'}")
            print("  kernel-checked source:")
            for line in result.lean_source.rstrip().splitlines():
                print(f"    {line}")
        else:
            print("  no kernel-checked source: this result is not a proof")
        for note in result.notes:
            print(f"  note: {note}")
        print()
    return 0


def cmd_counterexample(args: argparse.Namespace) -> int:
    case, store = _store(args, args.case)
    problem = _check_claim(store, args.claim)
    if problem is not None:
        print(problem, file=sys.stderr)
        return 2

    engine = DiscoveryEngine(
        store,
        runner=None,
        config=EngineConfig(use_lean=False, use_solver=True),
    )
    candidates = _candidates_for_claim(store, args.claim)
    if not candidates:
        print(f"claim {args.claim} is in the evidence base, but no inference pattern produced")
        print("a candidate conclusion that uses it, so there is nothing to search against.")
        return 0

    results = [engine.evaluate(candidate) for candidate in candidates]

    if args.json:
        print(
            json.dumps(
                {"claim": args.claim, "results": [_result_dict(r) for r in results]},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    print(f"claim {args.claim}: countermodel search (no kernel is used by this command)")
    print()
    for result in results:
        print(f"{result.conclusion_id}")
        print(f"  proof status: {result.proof_status.value}")
        print(f"  statement:    {result.statement}")
        if result.countermodel:
            print(f"  countermodel: {result.countermodel}")
        if result.countermodel_parameters:
            params = ", ".join(
                f"{k} = {v}" for k, v in sorted(result.countermodel_parameters.items())
            )
            print(f"  parameters:   {params}")
        else:
            print("  no countermodel was found in the searched fragment")
        if result.failure_condition:
            print(f"  fails if:     {result.failure_condition}")
        for note in result.notes:
            print(f"  note: {note}")
        print()
    print(
        "A countermodel here is a model of the stated assumptions, not a measurement. It "
        "shows that the conclusion does not follow from the assumptions alone."
    )
    return 0


# ---------------------------------------------------------------------- benchmark


def cmd_benchmark(args: argparse.Namespace) -> int:
    runner = _runner(args)
    report = run_benchmark(runner=runner, seed=args.seed)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            report.to_json() if args.out.suffix == ".json" else report.to_markdown(),
            encoding="utf-8",
        )
        print(f"wrote {args.out}")
        return 0

    if args.json:
        print(report.to_json())
        return 0
    if args.markdown:
        print(report.to_markdown())
        return 0

    print(f"tasks: {len(report.tasks)}")
    print(
        "kernel: "
        + (
            f"the Lean kernel ran on {report.lean_host or 'the local machine'}"
            if report.lean_available
            else "no Lean kernel was available; no arm could verify anything"
        )
    )
    print()
    header = f"{'arm':16s} " + " ".join(f"{name[:12]:>12s}" for name in METRICS)
    print(header)
    for arm in report.arms:
        cells = " ".join(f"{arm.metrics[name]:12.2f}" for name in METRICS)
        print(f"{arm.arm:16s} {cells}")
    print()
    for arm in report.arms:
        if not arm.disagreements:
            continue
        print(f"{arm.arm}: {len(arm.disagreements)} disagreement(s)")
        for item in arm.disagreements:
            print(
                f"  {item.task_id} expected {item.expected.value}, "
                f"reported {item.reported.value}"
            )
        print()
    print(
        "This benchmark measures formal status reporting on statements whose formal status "
        "is known. It is not a measure of biological prediction accuracy."
    )
    return 0


# ---------------------------------------------------------------------- export


def cmd_export(args: argparse.Namespace) -> int:
    if args.format != "markdown":
        print(f"unsupported export format {args.format!r}; only markdown is implemented")
        return 2
    case, store = _store(args, args.case)
    runner = _runner(args)
    notice, kernel = _kernel_notice(runner, args)
    engine = DiscoveryEngine(
        store, runner=runner, config=EngineConfig(use_lean=runner is not None, use_solver=True)
    )
    ranked = engine.discover()
    if args.top:
        ranked = ranked[: args.top]
    text = render(ranked, case=case, lean_used=kernel, lean_host=args.host)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
        print(notice)
        return 0
    print(text)
    return 0


# ---------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="biolib",
        description=(
            "A formal foundation for biological discovery: composable biological knowledge, "
            "machine-verified reasoning, and automated scientific conjecture generation."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate", help="validate an evidence directory")
    _add_common(p)
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("cases", help="list the shipped cases")
    p.add_argument(
        "--evidence",
        type=Path,
        default=Path("evidence"),
        help="evidence directory containing cases.json (default: evidence)",
    )
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.set_defaults(func=cmd_cases)

    p = sub.add_parser("discover", help="generate, verify and rank candidate conclusions")
    _add_common(p)
    p.add_argument("--case", default=None, help="a case id from evidence/cases.json")
    p.add_argument("--no-solver", action="store_true", help="skip the constraint search")
    p.add_argument("--top", type=int, default=0, help="show only the first N results")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--markdown", action="store_true", help="emit markdown")
    p.set_defaults(func=cmd_discover)

    p = sub.add_parser("prove", help="check the candidates that use one claim")
    _add_common(p)
    p.add_argument("--claim", required=True, help="a claim id such as CLM-0001")
    p.add_argument("--case", default=None, help="restrict to a case id from evidence/cases.json")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.set_defaults(func=cmd_prove)

    p = sub.add_parser("counterexample", help="search for a countermodel to one claim's candidates")
    _add_common(p)
    p.add_argument("--claim", required=True, help="a claim id such as CLM-0001")
    p.add_argument("--case", default=None, help="restrict to a case id from evidence/cases.json")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.set_defaults(func=cmd_counterexample)

    p = sub.add_parser("benchmark", help="run the BioProof benchmark")
    _add_common(p)
    p.add_argument("--seed", type=int, default=0, help="seed for the random baseline")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--markdown", action="store_true", help="emit markdown")
    p.add_argument("--out", type=Path, default=None, help="write the report to this path")
    p.set_defaults(func=cmd_benchmark)

    p = sub.add_parser("export", help="export results as a document")
    _add_common(p)
    p.add_argument("--format", default="markdown", help="only markdown is implemented")
    p.add_argument("--case", default=None, help="a case id from evidence/cases.json")
    p.add_argument("--top", type=int, default=0, help="export only the first N results")
    p.add_argument("--out", type=Path, default=None, help="write to this path")
    p.set_defaults(func=cmd_export)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (KeyError, FileNotFoundError, ValueError) as exc:
        message = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
        print(f"error: {message}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
