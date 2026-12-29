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
import urllib.request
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


# ---------------------------------------------------------------------- continuous service


def cmd_worker(args: argparse.Namespace) -> int:
    from .knowledge.crawler import DEFAULT_QUERIES
    from .knowledge.store import KnowledgeStore
    from .knowledge.worker import KnowledgeWorker, WorkerConfig

    store = KnowledgeStore(args.db)
    config = WorkerConfig(
        project_dir=args.project,
        evidence_dir=args.evidence,
        queries=() if args.disable_crawler else DEFAULT_QUERIES,
        lean_host=args.host,
        remote_project_dir=args.remote_project,
        lean_timeout=args.timeout,
        poll_seconds=args.poll,
        theory_interval_seconds=args.theory_interval,
        enable_authority=args.authority,
    )
    worker = KnowledgeWorker(store, config)
    if args.once:
        bootstrap = worker.bootstrap()
        processed = worker.run_until_idle(max_jobs=args.max_jobs)
        print(json.dumps({"bootstrap": bootstrap, "processed": processed}, indent=2, ensure_ascii=False, default=str))
        return 0
    worker.run_forever()
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover - depends on optional install
        print("error: install the 'server' extra to run the read-only API", file=sys.stderr)
        return 2
    from .knowledge.store import KnowledgeStore
    from .server import create_app

    app = create_app(KnowledgeStore(args.db))
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    from .knowledge.store import KnowledgeStore

    store = KnowledgeStore(args.db)
    payload = {
        "counts": store.counts(),
        "jobs": store.job_counts(),
        "workers": store.list_workers(),
        "crawl": store.crawl_states(),
        "last_events": store.recent_events(limit=args.limit, public_only=True),
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    print(f"database: {args.db}")
    for key, value in payload["counts"].items():
        print(f"  {key}: {value}")
    print("jobs: " + ", ".join(f"{key}={value}" for key, value in payload["jobs"].items()))
    for worker in payload["workers"]:
        print(f"worker {worker['worker_id']}: {worker['status']} last_seen={worker['last_seen']}")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    from .knowledge.store import KnowledgeStore

    store = KnowledgeStore(args.db)
    candidate = store.get_candidate(args.candidate)
    if candidate is None:
        print(f"error: candidate {args.candidate!r} not found", file=sys.stderr)
        return 2
    visibility = "public" if args.public else "private"
    checks = {
        "proof_source_checked": bool(args.check_proof),
        "axioms_checked": bool(args.check_axioms),
        "evidence_traceable": bool(args.check_evidence),
        "scope_and_wording_checked": bool(args.check_wording),
    }
    store.review_candidate(
        args.candidate, visibility=visibility, note=args.note, review_status=args.status,
        reviewer=args.reviewer, checks=checks if visibility == "public" else None,
    )
    if visibility == "public":
        store.upsert_knowledge_item(
            {
                "id": "AX-PRED-" + candidate["id"],
                "layer": "biological_predictions",
                "name": candidate["statement"],
                "statement": candidate["statement"],
                "scope": {"pattern": candidate["pattern_id"], "evidence": candidate["evidence"], "bridges": candidate["bridges"]},
                "assumptions": candidate["assumptions"],
                "evidence": candidate["evidence"],
                "uncertainty": f"Empirical status: {candidate['empirical_status']}. Formal status: {candidate['proof_status']}. {args.note}",
                "status": "approved_candidate",
                "origin": "workspace_candidate",
                "visibility": "public",
                "details": {"candidate_id": candidate["id"], "formal_statement": candidate["formal_statement"], "lean_theorem": candidate["lean_theorem"], "reviewed_note": args.note, "reviewer": args.reviewer, "result_kind": candidate.get("result_kind", "conditional_pattern_instance")},
            }
        )
    store.log_event("review.completed", f"candidate {args.candidate} visibility set to {visibility}", {"candidate_id": args.candidate, "visibility": visibility}, visibility="private")
    print(f"{args.candidate}: visibility={visibility}, review_status={args.status}")
    return 0


def cmd_snapshot(args: argparse.Namespace) -> int:
    """Fetch a read-only snapshot from a genuinely running API (never fabricate data)."""

    from .public_snapshot import project_snapshot

    base = args.api_url.rstrip("/")
    endpoints = {
        "overview": "/api/overview",
        "theorems": "/api/theorems?limit=500",
        "axioms": "/api/axioms",
        "candidates": "/api/candidates?limit=500",
        "papers": "/api/papers?limit=200",
        "claims": "/api/claims?limit=300",
        "graph": "/api/graph",
        "activity": "/api/activity?limit=80",
        "authority": "/api/authority?limit=500",
    }
    snapshot: dict[str, object] = {"snapshot_format": 1, "source_api": base}
    for key, endpoint in endpoints.items():
        try:
            with urllib.request.urlopen(base + endpoint, timeout=20) as response:
                page = json.loads(response.read().decode("utf-8"))
            if key in ("papers", "authority", "theorems"):
                total = {"papers": page.get("total"), "authority": page.get("summary", {}).get("total"),
                         "theorems": page.get("verified_total")}[key]
                rows = page["items"]
                while len(rows) < total:
                    with urllib.request.urlopen(base + endpoint + f"&offset={len(rows)}", timeout=20) as response:
                        more = json.loads(response.read().decode("utf-8"))["items"]
                    if not more:
                        raise ValueError(f"{key} changed during capture, retry")
                    rows.extend(more)
                id_key = "lean_name" if key == "theorems" else "id"
                if len(rows) != total or len({item[id_key] for item in rows}) != total:
                    raise ValueError(f"{key} changed during capture, retry")
                if key == "theorems":
                    page["returned"] = len(rows)
            snapshot[key] = page
        except Exception as exc:
            print(f"error: failed to fetch {endpoint}: {exc}", file=sys.stderr)
            return 2
    snapshot["fetched_at"] = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    ready = project_snapshot(snapshot)
    temporary = args.out.with_suffix(args.out.suffix + ".tmp")
    temporary.write_text(json.dumps(ready, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(args.out)
    print(f"wrote {args.out} from live API {base}")
    return 0


def cmd_authority_import(args: argparse.Namespace) -> int:
    from .authority.connectors import fetch_gocam, fetch_reactome, fetch_rhea, fetch_signor
    from .knowledge.store import KnowledgeStore

    store = KnowledgeStore(args.db)
    batches = []
    if args.source in ("all", "reactome"):
        batches.append(fetch_reactome(["R-HSA-70171", "R-HSA-109582", "R-HSA-1640170"]))
    if args.source in ("all", "signor"):
        batches.append(fetch_signor("P04637"))
    if args.source in ("all", "go_cam"):
        batches.append(fetch_gocam(["59cc772c00000000"]))
    if args.source in ("all", "rhea"):
        batches.append(fetch_rhea(args.rhea_limit))
    results = [store.save_authority_batch(batch) for batch in batches]
    print(json.dumps({"imports": results}, indent=2, ensure_ascii=False))
    return 0


def cmd_llm_preview(args: argparse.Namespace) -> int:
    from .knowledge.llm import LLMBudget, advise

    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    papers = ((snapshot.get("papers") or {}).get("items") or [])
    result = advise(
        papers, key_file=args.key_file, model=args.model,
        budget=LLMBudget(max_calls=1, max_input_chars=args.max_input_chars, max_tokens=args.max_tokens),
        cache_path=args.cache,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result.get(key) for key in ("status", "model_calls", "cache_hit", "usage", "reason") if key in result}, ensure_ascii=False))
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

    p = sub.add_parser("worker", help="run the persistent crawling/discovery worker")
    p.add_argument("--db", type=Path, required=True, help="durable workspace SQLite path")
    p.add_argument("--evidence", type=Path, default=Path("evidence"))
    p.add_argument("--project", type=Path, default=Path("."))
    p.add_argument("--host", default=None, help="run Lean over ssh instead of locally")
    p.add_argument("--remote-project", default=None)
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--poll", type=float, default=3.0)
    p.add_argument("--theory-interval", type=int, default=300)
    p.add_argument("--disable-crawler", action="store_true")
    p.add_argument("--authority", action="store_true", help="periodically refresh curated authoritative databases")
    p.add_argument("--once", action="store_true", help="bootstrap and drain due jobs, then exit")
    p.add_argument("--max-jobs", type=int, default=100)
    p.set_defaults(func=cmd_worker)

    p = sub.add_parser("api", help="serve the read-only FastAPI surface")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8787)
    p.set_defaults(func=cmd_api)

    p = sub.add_parser("status", help="inspect workspace counts and worker heartbeat")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("review", help="explicitly publish or hold a workspace candidate")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--candidate", required=True)
    visibility = p.add_mutually_exclusive_group(required=True)
    visibility.add_argument("--public", action="store_true")
    visibility.add_argument("--private", action="store_true")
    p.add_argument("--status", default="reviewed")
    p.add_argument("--note", required=True)
    p.add_argument("--reviewer", default="BioLib curator")
    p.add_argument("--check-proof", action="store_true")
    p.add_argument("--check-axioms", action="store_true")
    p.add_argument("--check-evidence", action="store_true")
    p.add_argument("--check-wording", action="store_true")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("snapshot", help="capture read-only JSON from a running API")
    p.add_argument("--api-url", default="http://127.0.0.1:8787")
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(func=cmd_snapshot)

    p = sub.add_parser("authority-import", help="import versioned authoritative database records")
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--source", choices=["all", "reactome", "signor", "go_cam", "rhea"], default="all")
    p.add_argument("--rhea-limit", type=int, default=40)
    p.set_defaults(func=cmd_authority_import)

    p = sub.add_parser("llm-preview", help="one bounded opt-in LLM review of public excerpts (private output)")
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--key-file", type=Path, default=None)
    p.add_argument("--out", type=Path, default=Path("llm-preview.local.json"))
    p.add_argument("--cache", type=Path, default=Path("llm-cache.local.json"))
    p.add_argument("--model", default="deepseek-chat")
    p.add_argument("--max-input-chars", type=int, default=3600)
    p.add_argument("--max-tokens", type=int, default=260)
    p.set_defaults(func=cmd_llm_preview)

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
