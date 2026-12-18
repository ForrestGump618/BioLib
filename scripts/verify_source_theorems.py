#!/usr/bin/env python3
"""Audit every catalogued source theorem with Lean and record the verified registry state."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from biolib.knowledge.formalize import load_catalog, mark_source_theorems_verified, sync_source_theorems  # noqa: E402
from biolib.knowledge.store import KnowledgeStore, utc_now  # noqa: E402
from biolib.reasoning.lean import LeanRunner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=ROOT)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--host", default=None)
    parser.add_argument("--remote-project", default=None)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()
    store = KnowledgeStore(args.db)
    synced = sync_source_theorems(store, args.project, verified=False)
    names = []
    for item in load_catalog(args.project):
        name = item.get("lean_name") or item.get("name")
        if name and name not in names:
            names.append(name)
    runner = LeanRunner(args.project, host=args.host, timeout=args.timeout, remote_project_dir=args.remote_project)
    started = time.time()
    results = runner.audit_axioms(names)
    elapsed = round(time.time() - started, 2)
    ok = {name: result for name, result in results.items() if result.ok}
    failed = {name: result.summary() for name, result in results.items() if not result.ok}
    marked = mark_source_theorems_verified(store, {name: result.axioms for name, result in ok.items()})
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": str(args.project),
        "lean_host": args.host or "local",
        "catalogued": synced,
        "audited": len(results),
        "verified": len(ok),
        "marked_in_registry": marked,
        "failed": failed,
        "axioms_by_theorem": {name: result.axioms for name, result in sorted(ok.items())},
        "elapsed_seconds": elapsed,
        "command": "Audit every catalogued source declaration in one Lean invocation with #print axioms; whitelist propext, Classical.choice, Quot.sound, Lean.ofReduceBool, Lean.ofReduceNat, Lean.trustCompiler.",
    }
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text, encoding="utf-8")
    store.log_event(
        "theorems.audited",
        f"Lean axiom audit: {len(ok)} verified, {len(failed)} failed",
        {"catalogued": synced, "verified": len(ok), "failed": len(failed), "elapsed_seconds": elapsed},
    )
    print(json.dumps({"audited": len(results), "verified": len(ok), "failed": failed, "elapsed_seconds": elapsed, "generated_at": report["generated_at"]}, ensure_ascii=False))
    return 0 if not failed and len(ok) == len(names) else 1


if __name__ == "__main__":
    raise SystemExit(main())
