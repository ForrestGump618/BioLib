"""Continuous discovery worker: durable queue, literature loop and theory loop.

The worker has no public control endpoint. It reads only public configured queries and
internal templates, never accepts arbitrary Lean source from a queue payload, and keeps
candidate results private until a separate review action marks them public.
"""

from __future__ import annotations

import os
import signal
import socket
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from ..axioms import seed_axioms_into_store
from ..discovery import DiscoveryEngine, EngineConfig
from ..discovery.patterns import generate_candidates
from ..discovery.ranking import rank
from ..evidence import EvidenceStore
from ..ir import from_claim, from_pattern_candidate
from ..reasoning.lean import LeanRunner
from .crawler import CrawlQuery, DEFAULT_QUERIES, connector_for, run_crawl
from .extract import extract_claims
from .formalize import (
    candidate_payload,
    ensure_derived_theorems,
    sync_source_theorems,
    theorem_links_for,
)
from .store import KnowledgeStore, utc_now


def _as_utc(value: Optional[datetime] = None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


@dataclass
class WorkerConfig:
    project_dir: Path
    evidence_dir: Path
    queries: tuple[CrawlQuery, ...] = field(default_factory=lambda: DEFAULT_QUERIES)
    lean_host: Optional[str] = None
    remote_project_dir: Optional[str] = None
    lean_timeout: int = 900
    lease_seconds: int = 1200
    poll_seconds: float = 3.0
    theory_interval_seconds: int = 300
    enable_authority: bool = False
    authority_refresh_seconds: int = 21600


class KnowledgeWorker:
    """Single-threaded lifecycle for the persistent queue and its job handlers."""

    def __init__(
        self,
        store: KnowledgeStore,
        config: WorkerConfig,
        *,
        runner: Optional[LeanRunner] = None,
        connector_factory: Optional[Callable[[str], Any]] = None,
        now_fn: Optional[Callable[[], datetime]] = None,
        worker_id: Optional[str] = None,
    ):
        self.store = store
        self.config = config
        self.runner = runner or LeanRunner(
            config.project_dir,
            host=config.lean_host,
            timeout=config.lean_timeout,
            remote_project_dir=config.remote_project_dir,
        )
        self.connector_factory = connector_factory or (lambda source: connector_for(source))
        self.now_fn = now_fn or (lambda: datetime.now(timezone.utc))
        self.worker_id = worker_id or f"{socket.gethostname()}-{os.getpid()}"
        self.started_at = utc_now()
        self._stop = threading.Event()
        self._stop_signal: Optional[str] = None
        self._current_job: Optional[int] = None
        self.config.project_dir = Path(self.config.project_dir)
        self.config.evidence_dir = Path(self.config.evidence_dir)

    # ------------------------------------------------------------------ bootstrap

    def bootstrap(self) -> dict[str, int]:
        recovered = self.store.recover_jobs(now=utc_now())
        public_store = EvidenceStore.from_dir(self.config.evidence_dir)
        axioms = seed_axioms_into_store(self.store, public_store.claims)
        for claim in public_store.claims:
            self.store.save_claim(
                claim, origin="curated_public", visibility="public"
            )
        source_theorems = sync_source_theorems(self.store, self.config.project_dir, verified=False)
        self.store.set_meta("last_bootstrap_at", utc_now())
        self.store.log_event(
            "service.bootstrap",
            "workspace initialised from public sources",
            {"recovered_jobs": recovered, "curated_axioms_added": axioms, "source_theorems_registered": source_theorems},
        )
        return {"recovered_jobs": recovered, "axioms_added": axioms, "source_theorems": source_theorems}

    # ------------------------------------------------------------------ scheduling

    def schedule_due(self, now: Optional[datetime] = None) -> int:
        now = _as_utc(now or self.now_fn())
        queued = 0
        for query in self.config.queries:
            state = self.store.get_crawl_state(query.key)
            due = state is None or not state.get("next_run_at") or state["next_run_at"] <= _iso(now)
            if not due:
                continue
            bucket = int(now.timestamp()) // max(1, int(query.interval_seconds))
            _job_id, created = self.store.enqueue(
                "crawl", {"query_key": query.key},
                dedupe_key=f"crawl:{query.key}:{bucket}", priority=query.priority, now=_iso(now),
            )
            queued += int(created)
        theory_bucket = int(now.timestamp()) // max(1, int(self.config.theory_interval_seconds))
        _job_id, created = self.store.enqueue(
            "theory_tick", {}, dedupe_key=f"theory_tick:{theory_bucket}", priority=-5, now=_iso(now),
        )
        queued += int(created)
        if self.config.enable_authority:
            authority_bucket = int(now.timestamp()) // max(1, int(self.config.authority_refresh_seconds))
            _job_id, created = self.store.enqueue(
                "authority_import", {}, dedupe_key=f"authority_import:{authority_bucket}",
                priority=1, max_attempts=2, now=_iso(now),
            )
            queued += int(created)
        return queued

    # ------------------------------------------------------------------ handlers

    def _handle_crawl(self, payload: dict[str, Any]) -> dict[str, Any]:
        key = payload.get("query_key")
        queries = {query.key: query for query in self.config.queries}
        if key not in queries:
            raise ValueError(f"crawl query {key!r} is not configured; arbitrary remote queries are not accepted")
        query = queries[key]
        connector = self.connector_factory(query.source)
        result = run_crawl(self.store, query, connector, now=self.now_fn())
        return result

    def _handle_extract(self, payload: dict[str, Any]) -> dict[str, Any]:
        paper_id = int(payload["paper_id"])
        paper = self.store.get_paper(paper_id)
        if paper is None:
            raise ValueError(f"paper {paper_id} does not exist")
        outcome = extract_claims(paper)
        created = 0
        for claim in outcome.claims:
            _claim_id, was_created = self.store.save_claim(claim, paper_id=paper_id, origin="abstract_rule_extraction", visibility="private")
            created += int(was_created)
        result = {
            "paper_id": paper_id, "sentences_scanned": outcome.sentences_scanned,
            "claims_created": created, "claims_matched": len(outcome.claims),
            "skipped_ambiguous_context": outcome.skipped_ambiguous_context, "reason": outcome.reason,
        }
        self.store.log_event("extraction.completed", f"paper {paper_id}: extracted {created} new traceable abstract-level claim(s)", result)
        if created:
            now = _as_utc(self.now_fn())
            bucket = int(now.timestamp()) // 10
            self.store.enqueue(
                "theory_tick", {"trigger": "new_evidence"},
                dedupe_key=f"theory_tick:evidence:{bucket}", priority=-1, now=_iso(now),
            )
            self.store.set_meta("theory_due_at", _iso(now))
        return result

    def _load_discovery_store(self) -> EvidenceStore:
        curated = EvidenceStore.from_dir(self.config.evidence_dir)
        # bootstrap has imported the curated claims. Re-reading them here would
        # silently restore withdrawn evidence on the very next cycle.
        claims = self.store.load_claims()
        active = {c.claim_id for c in claims}
        return EvidenceStore(claims, [b for b in curated.bridges if set(b.supporting_claims) <= active])

    def _handle_theory(self, payload: dict[str, Any]) -> dict[str, Any]:
        if os.getenv("BIOLIB_REQUIRE_BUILD") and not (self.config.project_dir / ".lake/build/lib/lean/BioLib.olean").is_file():
            raise RuntimeError("Lean library not built yet")
        derived = ensure_derived_theorems(self.store, self.runner)
        store = self._load_discovery_store()
        from ..evidence.assessment import audit, historical_model
        rows = [c.model_dump(mode="json") for c in store.claims]
        self.store.set_meta("evidence_audit", audit(rows))
        self.store.set_meta("benchmark_model", historical_model(rows))
        candidates = generate_candidates(store)
        engine = DiscoveryEngine(store, runner=self.runner, config=EngineConfig(use_lean=True, use_solver=True))
        results = []
        created_candidates = 0
        status_counts: dict[str, int] = {}
        for candidate in candidates:
            result = engine.evaluate(candidate)
            ranked = rank([result])[0]
            ir_model = from_pattern_candidate(candidate, result)
            observations = [from_claim(store.claim(claim_id)) for claim_id in candidate.evidence if claim_id in {c.claim_id for c in store.claims}]
            if observations:
                ir_model = ir_model.model_copy(update={"observations": observations})
            payload_row = candidate_payload(candidate, ranked, ir_model)
            candidate_id, was_created = self.store.save_candidate(payload_row, theorem_dependencies=theorem_links_for(candidate.pattern_id, result))
            created_candidates += int(was_created)
            status_counts[result.proof_status.value] = status_counts.get(result.proof_status.value, 0) + 1
            results.append(candidate_id)
        summary = {
            "generated": len(candidates), "new_candidates": created_candidates,
            "status_counts": status_counts, "derived_attempted": sorted(derived),
            "candidate_ids": results,
        }
        from ..authority.reasoning import formalize_authority_candidates
        authority_summary = formalize_authority_candidates(self.store, self.runner)
        summary["authority"] = authority_summary
        self.store.set_meta("last_theory_tick", utc_now())
        self.store.set_meta("last_theory_summary", summary)
        self.store.log_event(
            "theory.completed",
            f"discovery cycle evaluated {len(candidates)} candidate(s); {created_candidates} new",
            {"generated": len(candidates), "new_candidates": created_candidates, "status_counts": status_counts},
        )
        return summary

    def _handle_authority_import(self, payload: dict[str, Any]) -> dict[str, Any]:
        from ..authority.connectors import fetch_gocam, fetch_reactome, fetch_rhea, fetch_signor

        sources = {
            "reactome": lambda: fetch_reactome(["R-HSA-70171", "R-HSA-109582", "R-HSA-1640170"]),
            "signor": lambda: fetch_signor("P04637"),
            "go_cam": lambda: fetch_gocam(["59cc772c00000000"]),
            "rhea": lambda: fetch_rhea(40),
        }
        results, errors = [], []
        for name, fetch in sources.items():
            try:
                batch = fetch()
                if not batch.records or batch.version == "unknown":
                    raise ValueError("empty or unversioned import")
                results.append(self.store.save_authority_batch(batch))
                status = "ok"
            except Exception as exc:
                status = "error"
                if name == "rhea":
                    from ..authority.connectors import check_rhea_parents
                    try:
                        checked = check_rhea_parents(self.store.list_authority_records(source="rhea", limit=100))
                        status = "partial"
                        self.store.log_event("authority.partial", f"Rhea: {checked} master equations match, archive unavailable", {"source": name, "records": checked})
                    except Exception as fallback_error:
                        self.store.log_event("authority.error", f"Rhea REST: {type(fallback_error).__name__}", {"source": name})
                if status == "error":
                    errors.append(name)
                    self.store.log_event("authority.error", f"{name}: {type(exc).__name__}", {"source": name})
            self.store.set_meta("health_" + name, {"status": status, "at": utc_now(), "checked": checked if status == "partial" else None})
        if errors:
            raise RuntimeError("Failed source(s): " + ", ".join(errors))
        self.store.set_meta("last_authority_import", utc_now())
        self.store.log_event("authority.refreshed", "authoritative source versions checked/imported", {"imports": results})
        return {"imports": results}

    def _dispatch(self, job: dict[str, Any]) -> dict[str, Any]:
        kind = job["kind"]
        if kind == "crawl":
            return self._handle_crawl(job["payload"])
        if kind == "extract_evidence":
            return self._handle_extract(job["payload"])
        if kind == "theory_tick":
            return self._handle_theory(job["payload"])
        if kind == "authority_import":
            return self._handle_authority_import(job["payload"])
        raise ValueError(f"unknown job kind {kind!r}")

    # ------------------------------------------------------------------ processing

    def process_one(self, now: Optional[datetime] = None) -> Optional[dict[str, Any]]:
        now_dt = _as_utc(now or self.now_fn())
        job = self.store.claim_job(self.worker_id, lease_seconds=self.config.lease_seconds, now=_iso(now_dt))
        if job is None:
            return None
        self._current_job = int(job["id"])
        self.store.heartbeat(self.worker_id, status=f"running:{job['kind']}", pid=os.getpid(), host=socket.gethostname(), started_at=self.started_at, info={"current_job": job["id"]})
        finished = threading.Event()

        def renew():
            while not finished.wait(min(15, max(1, self.config.lease_seconds // 3))):
                now = _as_utc(self.now_fn())
                with self.store.transaction(immediate=True) as conn:
                    if not conn.execute(
                        "UPDATE jobs SET lease_until=? WHERE id=? AND worker_id=? AND state='running'",
                        (_iso(now + timedelta(seconds=self.config.lease_seconds)), job["id"], self.worker_id),
                    ).rowcount:
                        return
                self.store.heartbeat(self.worker_id, status=f"running:{job['kind']}", pid=os.getpid(),
                                     host=socket.gethostname(), started_at=self.started_at)

        pulse = threading.Thread(target=renew, daemon=True)
        pulse.start()
        try:
            result = self._dispatch(job)
            self.store.complete_job(int(job["id"]), result)
            return {"job_id": job["id"], "kind": job["kind"], "ok": True, "result": result}
        except Exception as exc:  # retry is durable; the error is retained for operators
            self.store.fail_job(int(job["id"]), f"{type(exc).__name__}: {exc}", now=_iso(now_dt))
            self.store.log_event("job.failed", f"job {job['id']} ({job['kind']}) failed; retry state recorded", {"job_id": job["id"], "kind": job["kind"], "error": str(exc)[:300]})
            return {"job_id": job["id"], "kind": job["kind"], "ok": False, "error": str(exc)}
        finally:
            finished.set()
            pulse.join()
            self._current_job = None

    def run_until_idle(self, *, max_jobs: int = 100, now: Optional[datetime] = None) -> list[dict[str, Any]]:
        now_dt = _as_utc(now or self.now_fn())
        self.schedule_due(now_dt)
        processed: list[dict[str, Any]] = []
        for _ in range(max_jobs):
            outcome = self.process_one(now_dt)
            if outcome is None:
                break
            processed.append(outcome)
        return processed

    def request_stop(self, reason: str = "requested") -> None:
        self._stop_signal = reason
        self._stop.set()

    def run_forever(self) -> None:
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, lambda signum, frame: self.request_stop(signal.Signals(signum).name))
        self.bootstrap()
        self.store.log_event("worker.started", "continuous discovery worker started", {"worker_id": self.worker_id})
        last_recovery = time.monotonic()
        try:
            while not self._stop.is_set():
                now = _as_utc(self.now_fn())
                if time.monotonic() - last_recovery > 30:
                    self.store.recover_jobs(now=_iso(now))
                    last_recovery = time.monotonic()
                self.schedule_due(now)
                outcome = self.process_one(now)
                if outcome is None:
                    counts = self.store.counts()
                    jobs = self.store.job_counts()
                    self.store.heartbeat(
                        self.worker_id, status="idle", pid=os.getpid(), host=socket.gethostname(),
                        started_at=self.started_at,
                        info={"summary": counts, "jobs": jobs, "stop_signal": self._stop_signal},
                    )
                    self._stop.wait(self.config.poll_seconds)
        finally:
            self.store.heartbeat(
                self.worker_id, status="stopped", pid=os.getpid(), host=socket.gethostname(),
                started_at=self.started_at, info={"stop_signal": self._stop_signal, "current_job": self._current_job},
            )
            self.store.log_event("worker.stopped", "continuous discovery worker stopped", {"worker_id": self.worker_id, "signal": self._stop_signal})


__all__ = ["KnowledgeWorker", "WorkerConfig", "utc_now"]
