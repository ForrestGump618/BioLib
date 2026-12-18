"""Durable SQLite storage for BioLib's continuous discovery service.

The database is deliberately outside the public evidence tree by default. It is the working
workspace: crawled paper metadata, unverified extracted claims, private candidate results,
proof attempts, theorem registrations and the persistent job queue. Public exports are
explicit allow-list views over this store; inserting a row never publishes it.

SQLite in WAL mode with short transactions is sufficient for the single-host, single-writer
worker used here. Job claiming and lease recovery use ``BEGIN IMMEDIATE`` so a restart or a
second worker process cannot claim the same row twice.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from ..evidence import Claim

SCHEMA_VERSION = 1


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _shift(now: str, seconds: int) -> str:
    return (datetime.fromisoformat(now) + timedelta(seconds=seconds)).isoformat(timespec="seconds")


def _canonical_hash(payload: Any) -> str:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _loads(value: Optional[str], default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


_SCHEMA = """
CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    pmid TEXT,
    doi TEXT,
    pmcid TEXT,
    title TEXT NOT NULL,
    abstract TEXT NOT NULL DEFAULT '',
    authors_json TEXT NOT NULL DEFAULT '[]',
    journal TEXT,
    publication_date TEXT,
    year INTEGER,
    license TEXT,
    url TEXT,
    query_key TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    content_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'fetched',
    classification_json TEXT NOT NULL DEFAULT '{}',
    fetched_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_papers_pmid ON papers(pmid);
CREATE INDEX IF NOT EXISTS idx_papers_doi ON papers(doi);
CREATE INDEX IF NOT EXISTS idx_papers_source ON papers(source, source_id);

CREATE TABLE IF NOT EXISTS paper_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    archived_at TEXT NOT NULL,
    UNIQUE(paper_id, version, content_hash)
);

CREATE TABLE IF NOT EXISTS crawl_state (
    query_key TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    query TEXT NOT NULL,
    cursor_json TEXT NOT NULL DEFAULT '{}',
    total_seen INTEGER NOT NULL DEFAULT 0,
    last_status TEXT,
    last_error TEXT,
    last_run_at TEXT,
    next_run_at TEXT
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    dedupe_key TEXT UNIQUE,
    payload_json TEXT NOT NULL DEFAULT '{}',
    state TEXT NOT NULL DEFAULT 'pending',
    priority INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    available_at TEXT NOT NULL,
    lease_until TEXT,
    worker_id TEXT,
    result_json TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_claim ON jobs(state, available_at, priority);

CREATE TABLE IF NOT EXISTS claims (
    id TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL UNIQUE,
    paper_id INTEGER REFERENCES papers(id) ON DELETE SET NULL,
    origin TEXT NOT NULL DEFAULT 'extracted',
    visibility TEXT NOT NULL DEFAULT 'private',
    review_status TEXT NOT NULL DEFAULT 'pending_verification',
    claim_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS theorem_registry (
    lean_name TEXT PRIMARY KEY,
    module TEXT NOT NULL,
    source_path TEXT NOT NULL DEFAULT '',
    source_line INTEGER,
    statement TEXT NOT NULL DEFAULT '',
    biological_interpretation TEXT NOT NULL DEFAULT '',
    assumptions_json TEXT NOT NULL DEFAULT '[]',
    example TEXT NOT NULL DEFAULT '',
    failure_condition TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    origin TEXT NOT NULL DEFAULT 'source',
    proof_source TEXT NOT NULL DEFAULT '',
    axioms_json TEXT NOT NULL DEFAULT '[]',
    dependencies_json TEXT NOT NULL DEFAULT '[]',
    kernel_verified INTEGER NOT NULL DEFAULT 0,
    verified_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proof_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    theorem_name TEXT NOT NULL,
    ok INTEGER NOT NULL,
    elapsed REAL NOT NULL DEFAULT 0,
    axioms_json TEXT NOT NULL DEFAULT '[]',
    detail TEXT NOT NULL DEFAULT '',
    stdout TEXT NOT NULL DEFAULT '',
    stderr TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_items (
    id TEXT PRIMARY KEY,
    layer TEXT NOT NULL,
    name TEXT NOT NULL,
    statement TEXT NOT NULL,
    scope_json TEXT NOT NULL DEFAULT '{}',
    assumptions_json TEXT NOT NULL DEFAULT '[]',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    uncertainty TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'curated',
    origin TEXT NOT NULL DEFAULT 'seed',
    visibility TEXT NOT NULL DEFAULT 'public',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_knowledge_layer ON knowledge_items(layer, visibility);

CREATE TABLE IF NOT EXISTS candidates (
    id TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL UNIQUE,
    pattern_id TEXT NOT NULL,
    statement TEXT NOT NULL,
    formal_statement TEXT,
    proof_status TEXT NOT NULL,
    empirical_status TEXT NOT NULL DEFAULT 'Untested',
    proof_source TEXT,
    lean_theorem TEXT,
    lean_axioms_json TEXT NOT NULL DEFAULT '[]',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    bridges_json TEXT NOT NULL DEFAULT '[]',
    assumptions_json TEXT NOT NULL DEFAULT '[]',
    scores_json TEXT NOT NULL DEFAULT '{}',
    ir_json TEXT NOT NULL DEFAULT '{}',
    artifact TEXT NOT NULL DEFAULT '',
    detail TEXT NOT NULL DEFAULT '',
    countermodel TEXT,
    failure_condition TEXT,
    notes_json TEXT NOT NULL DEFAULT '[]',
    visibility TEXT NOT NULL DEFAULT 'private',
    review_status TEXT NOT NULL DEFAULT 'unreviewed',
    review_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_candidates_visibility ON candidates(visibility, proof_status);

CREATE TABLE IF NOT EXISTS candidate_evidence (
    candidate_id TEXT NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    claim_id TEXT NOT NULL,
    PRIMARY KEY(candidate_id, claim_id)
);

CREATE TABLE IF NOT EXISTS candidate_theorems (
    candidate_id TEXT NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    lean_name TEXT NOT NULL,
    relation TEXT NOT NULL DEFAULT 'depends_on',
    PRIMARY KEY(candidate_id, lean_name, relation)
);

CREATE TABLE IF NOT EXISTS worker_heartbeats (
    worker_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'starting',
    pid INTEGER,
    host TEXT,
    info_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    data_json TEXT NOT NULL DEFAULT '{}',
    visibility TEXT NOT NULL DEFAULT 'public'
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(id DESC);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL
);
"""


class KnowledgeStore:
    """One consistent API over the durable workspace database."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    @contextmanager
    def transaction(self, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def _initialize(self) -> None:
        conn = self.connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(_SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        finally:
            conn.close()

    # ------------------------------------------------------------------ events

    def log_event(
        self,
        kind: str,
        message: str,
        data: Optional[dict[str, Any]] = None,
        *,
        visibility: str = "public",
        conn: Optional[sqlite3.Connection] = None,
    ) -> None:
        sql = (
            "INSERT INTO events(ts, kind, message, data_json, visibility) "
            "VALUES (?, ?, ?, ?, ?)"
        )
        values = (utc_now(), kind, message, _dumps(data or {}), visibility)
        if conn is not None:
            conn.execute(sql, values)
        else:
            with self.transaction() as own:
                own.execute(sql, values)

    def recent_events(self, limit: int = 50, public_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM events"
        params: list[Any] = []
        if public_only:
            sql += " WHERE visibility = 'public'"
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 500)))
        conn = self.connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
        return [
            {
                "id": row["id"],
                "ts": row["ts"],
                "kind": row["kind"],
                "message": row["message"],
                "data": _loads(row["data_json"], {}),
            }
            for row in rows
        ]

    # ------------------------------------------------------------------ jobs

    def enqueue(
        self,
        kind: str,
        payload: Optional[dict[str, Any]] = None,
        *,
        dedupe_key: Optional[str] = None,
        priority: int = 0,
        max_attempts: int = 3,
        available_at: Optional[str] = None,
        now: Optional[str] = None,
    ) -> tuple[int, bool]:
        now = now or utc_now()
        available_at = available_at or now
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            existing = None
            if dedupe_key is not None:
                existing = conn.execute(
                    "SELECT id FROM jobs WHERE dedupe_key = ?", (dedupe_key,)
                ).fetchone()
            if existing is not None:
                conn.execute("COMMIT")
                return int(existing["id"]), False
            cur = conn.execute(
                "INSERT INTO jobs(kind, dedupe_key, payload_json, priority, max_attempts, "
                "available_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    kind,
                    dedupe_key,
                    _dumps(payload or {}),
                    priority,
                    max_attempts,
                    available_at,
                    now,
                    now,
                ),
            )
            job_id = int(cur.lastrowid)
            conn.execute("COMMIT")
            return job_id, True
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def claim_job(
        self,
        worker_id: str,
        *,
        lease_seconds: int = 900,
        now: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        now = now or utc_now()
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM jobs WHERE state = 'pending' AND available_at <= ? "
                "ORDER BY priority DESC, id ASC LIMIT 1",
                (now,),
            ).fetchone()
            if row is None:
                conn.execute("COMMIT")
                return None
            lease_until = _shift(now, lease_seconds)
            conn.execute(
                "UPDATE jobs SET state = 'running', worker_id = ?, attempts = attempts + 1, "
                "lease_until = ?, updated_at = ? WHERE id = ? AND state = 'pending'",
                (worker_id, lease_until, now, row["id"]),
            )
            updated = conn.execute("SELECT * FROM jobs WHERE id = ?", (row["id"],)).fetchone()
            conn.execute("COMMIT")
            return self._job_dict(updated)
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    @staticmethod
    def _job_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "kind": row["kind"],
            "dedupe_key": row["dedupe_key"],
            "payload": _loads(row["payload_json"], {}),
            "state": row["state"],
            "priority": row["priority"],
            "attempts": row["attempts"],
            "max_attempts": row["max_attempts"],
            "available_at": row["available_at"],
            "lease_until": row["lease_until"],
            "worker_id": row["worker_id"],
            "result": _loads(row["result_json"], None),
            "error": row["error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_job(self, job_id: int) -> Optional[dict[str, Any]]:
        conn = self.connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        finally:
            conn.close()
        return self._job_dict(row) if row else None

    def complete_job(self, job_id: int, result: Optional[dict[str, Any]] = None) -> None:
        now = utc_now()
        with self.transaction(immediate=True) as conn:
            conn.execute(
                "UPDATE jobs SET state = 'done', result_json = ?, error = NULL, lease_until = NULL, "
                "updated_at = ? WHERE id = ?",
                (_dumps(result or {}), now, job_id),
            )

    def fail_job(
        self,
        job_id: int,
        error: str,
        *,
        now: Optional[str] = None,
        backoff_seconds: int = 20,
    ) -> None:
        now = now or utc_now()
        with self.transaction(immediate=True) as conn:
            row = conn.execute("SELECT attempts, max_attempts FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if row is None:
                return
            if int(row["attempts"]) >= int(row["max_attempts"]):
                conn.execute(
                    "UPDATE jobs SET state = 'failed', error = ?, lease_until = NULL, updated_at = ? "
                    "WHERE id = ?",
                    (error[:4000], now, job_id),
                )
            else:
                delay = backoff_seconds * (2 ** max(0, int(row["attempts"]) - 1))
                conn.execute(
                    "UPDATE jobs SET state = 'pending', error = ?, worker_id = NULL, "
                    "lease_until = NULL, available_at = ?, updated_at = ? WHERE id = ?",
                    (error[:4000], _shift(now, delay), now, job_id),
                )

    def recover_jobs(self, *, now: Optional[str] = None, worker_id: Optional[str] = None) -> int:
        """Return expired running leases to the queue (or fail exhausted jobs)."""

        now = now or utc_now()
        with self.transaction(immediate=True) as conn:
            rows = conn.execute(
                "SELECT id, attempts, max_attempts FROM jobs WHERE state = 'running' "
                "AND (lease_until IS NULL OR lease_until <= ?)",
                (now,),
            ).fetchall()
            recovered = 0
            for row in rows:
                if int(row["attempts"]) >= int(row["max_attempts"]):
                    conn.execute(
                        "UPDATE jobs SET state = 'failed', error = ?, updated_at = ? WHERE id = ?",
                        ("lease expired after maximum attempts", now, row["id"]),
                    )
                else:
                    conn.execute(
                        "UPDATE jobs SET state = 'pending', worker_id = NULL, lease_until = NULL, "
                        "available_at = ?, updated_at = ? WHERE id = ?",
                        (now, now, row["id"]),
                    )
                recovered += 1
        return recovered

    def job_counts(self) -> dict[str, int]:
        conn = self.connect()
        try:
            out = {row["state"]: int(row["count"]) for row in conn.execute(
                "SELECT state, COUNT(*) AS count FROM jobs GROUP BY state"
            )}
        finally:
            conn.close()
        return {state: out.get(state, 0) for state in ("pending", "running", "done", "failed")}

    def list_jobs(self, limit: int = 30) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        finally:
            conn.close()
        return [self._job_dict(row) for row in rows]

    # ------------------------------------------------------------------ crawl state

    def get_crawl_state(self, query_key: str) -> Optional[dict[str, Any]]:
        conn = self.connect()
        try:
            row = conn.execute("SELECT * FROM crawl_state WHERE query_key = ?", (query_key,)).fetchone()
        finally:
            conn.close()
        if row is None:
            return None
        return {
            "query_key": row["query_key"],
            "source": row["source"],
            "query": row["query"],
            "cursor": _loads(row["cursor_json"], {}),
            "total_seen": row["total_seen"],
            "last_status": row["last_status"],
            "last_error": row["last_error"],
            "last_run_at": row["last_run_at"],
            "next_run_at": row["next_run_at"],
        }

    def set_crawl_state(
        self,
        query_key: str,
        *,
        source: str,
        query: str,
        cursor: Optional[dict[str, Any]] = None,
        total_seen: Optional[int] = None,
        last_status: Optional[str] = None,
        last_error: Optional[str] = None,
        next_run_at: Optional[str] = None,
        now: Optional[str] = None,
    ) -> None:
        now = now or utc_now()
        with self.transaction(immediate=True) as conn:
            previous = conn.execute(
                "SELECT cursor_json, total_seen FROM crawl_state WHERE query_key = ?", (query_key,)
            ).fetchone()
            cursor_json = (
                _dumps(cursor)
                if cursor is not None
                else (previous["cursor_json"] if previous is not None else "{}")
            )
            seen = (
                int(total_seen)
                if total_seen is not None
                else (int(previous["total_seen"]) if previous is not None else 0)
            )
            conn.execute(
                "INSERT INTO crawl_state(query_key, source, query, cursor_json, total_seen, "
                "last_status, last_error, last_run_at, next_run_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(query_key) DO UPDATE SET source=excluded.source, query=excluded.query, "
                "cursor_json=excluded.cursor_json, total_seen=excluded.total_seen, "
                "last_status=excluded.last_status, last_error=excluded.last_error, "
                "last_run_at=excluded.last_run_at, next_run_at=excluded.next_run_at",
                (query_key, source, query, cursor_json, seen, last_status, last_error, now, next_run_at),
            )

    def crawl_states(self) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            keys = [row["query_key"] for row in conn.execute("SELECT query_key FROM crawl_state ORDER BY query_key")]
        finally:
            conn.close()
        return [state for key in keys if (state := self.get_crawl_state(key)) is not None]

    # ------------------------------------------------------------------ papers

    @staticmethod
    def _paper_hash(record: dict[str, Any]) -> str:
        # Bibliographic identifiers are merge keys, not content: the same work exported by
        # another service (sometimes without a PMID) must not create a spurious version.
        keys = ("title", "abstract", "authors", "journal", "publication_date", "license")
        return _canonical_hash({key: record.get(key) for key in keys})

    def save_paper(self, record: dict[str, Any], *, now: Optional[str] = None) -> tuple[int, bool, bool]:
        """Insert or version a paper, deduplicating by PMID, DOI, then source id.

        Returns ``(paper_id, created, changed)``. Repeating the same record changes nothing.
        """

        now = now or utc_now()
        normalized = dict(record)
        normalized.setdefault("authors", [])
        normalized.setdefault("abstract", "")
        normalized.setdefault("license", None)
        normalized.setdefault("query_key", None)
        hash_value = self._paper_hash(normalized)
        pmid = (normalized.get("pmid") or "").strip() or None
        doi = (normalized.get("doi") or "").strip() or None
        source = str(normalized["source"])
        source_id = str(normalized["source_id"])
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = None
            if pmid:
                row = conn.execute("SELECT * FROM papers WHERE pmid = ? ORDER BY id LIMIT 1", (pmid,)).fetchone()
            if row is None and doi:
                row = conn.execute(
                    "SELECT * FROM papers WHERE lower(doi) = lower(?) ORDER BY id LIMIT 1", (doi,)
                ).fetchone()
            if row is None:
                row = conn.execute(
                    "SELECT * FROM papers WHERE source = ? AND source_id = ? ORDER BY id LIMIT 1",
                    (source, source_id),
                ).fetchone()
            if row is not None and row["content_hash"] == hash_value:
                conn.execute("COMMIT")
                return int(row["id"]), False, False
            if row is None:
                cur = conn.execute(
                    "INSERT INTO papers(source, source_id, pmid, doi, pmcid, title, abstract, "
                    "authors_json, journal, publication_date, year, license, url, query_key, version, "
                    "content_hash, classification_json, fetched_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)",
                    (
                        source,
                        source_id,
                        pmid,
                        doi,
                        normalized.get("pmcid"),
                        normalized["title"],
                        normalized.get("abstract") or "",
                        _dumps(normalized.get("authors") or []),
                        normalized.get("journal"),
                        normalized.get("publication_date"),
                        normalized.get("year"),
                        normalized.get("license"),
                        normalized.get("url"),
                        normalized.get("query_key"),
                        hash_value,
                        _dumps(normalized.get("classification") or {}),
                        now,
                        now,
                    ),
                )
                paper_id = int(cur.lastrowid)
                conn.execute("COMMIT")
                return paper_id, True, False
            # Preserve the old snapshot before replacing it.
            conn.execute(
                "INSERT OR IGNORE INTO paper_versions(paper_id, version, content_hash, snapshot_json, archived_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(row["id"]), int(row["version"]), row["content_hash"], _dumps(dict(row)), now),
            )
            next_version = int(row["version"]) + 1
            # Prefer filling missing identifiers while retaining the canonical paper id.
            merged_pmid = row["pmid"] or pmid
            merged_doi = row["doi"] or doi
            merged_pmcid = row["pmcid"] or normalized.get("pmcid")
            merged_source = row["source"]
            merged_source_id = row["source_id"]
            conn.execute(
                "UPDATE papers SET pmid=?, doi=?, pmcid=?, title=?, abstract=?, authors_json=?, "
                "journal=?, publication_date=?, year=?, license=?, url=?, query_key=?, version=?, "
                "content_hash=?, classification_json=?, fetched_at=?, updated_at=? WHERE id=?",
                (
                    merged_pmid,
                    merged_doi,
                    merged_pmcid,
                    normalized["title"],
                    normalized.get("abstract") or "",
                    _dumps(normalized.get("authors") or []),
                    normalized.get("journal"),
                    normalized.get("publication_date"),
                    normalized.get("year"),
                    normalized.get("license"),
                    normalized.get("url"),
                    normalized.get("query_key"),
                    next_version,
                    hash_value,
                    _dumps(normalized.get("classification") or {}),
                    now,
                    now,
                    int(row["id"]),
                ),
            )
            conn.execute("COMMIT")
            return int(row["id"]), False, True
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    @staticmethod
    def _paper_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "source": row["source"],
            "source_id": row["source_id"],
            "pmid": row["pmid"],
            "doi": row["doi"],
            "pmcid": row["pmcid"],
            "title": row["title"],
            "abstract": row["abstract"],
            "authors": _loads(row["authors_json"], []),
            "journal": row["journal"],
            "publication_date": row["publication_date"],
            "year": row["year"],
            "license": row["license"],
            "url": row["url"],
            "query_key": row["query_key"],
            "version": row["version"],
            "content_hash": row["content_hash"],
            "status": row["status"],
            "classification": _loads(row["classification_json"], {}),
            "fetched_at": row["fetched_at"],
            "updated_at": row["updated_at"],
        }

    def get_paper(self, paper_id: int) -> Optional[dict[str, Any]]:
        conn = self.connect()
        try:
            row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        finally:
            conn.close()
        return self._paper_dict(row) if row else None

    def list_papers(self, limit: int = 30, offset: int = 0, public_only: bool = True) -> list[dict[str, Any]]:
        # Published metadata are public; the abstract remains a source excerpt, not a BioLib claim.
        sql = "SELECT * FROM papers"
        params: list[Any] = []
        if public_only:
            sql += " WHERE source IN ('pubmed', 'europepmc', 'crossref')"
        sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([max(1, min(int(limit), 200)), max(0, int(offset))])
        conn = self.connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
        return [self._paper_dict(row) for row in rows]

    # ------------------------------------------------------------------ evidence

    def save_claim(
        self,
        claim: Claim | dict[str, Any],
        *,
        paper_id: Optional[int] = None,
        origin: str = "extracted",
        visibility: str = "private",
        now: Optional[str] = None,
    ) -> tuple[str, bool]:
        now = now or utc_now()
        model = claim if isinstance(claim, Claim) else Claim.model_validate(claim)
        hash_payload = model.model_dump(mode="json")
        hash_payload.pop("claim_id", None)
        content_hash = _canonical_hash(hash_payload)
        with self.transaction(immediate=True) as conn:
            existing = conn.execute("SELECT id FROM claims WHERE content_hash = ?", (content_hash,)).fetchone()
            if existing is not None:
                return str(existing["id"]), False
            conn.execute(
                "INSERT INTO claims(id, content_hash, paper_id, origin, visibility, review_status, "
                "claim_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    model.claim_id,
                    content_hash,
                    paper_id,
                    origin,
                    visibility,
                    model.review_status.value,
                    model.model_dump_json(),
                    now,
                    now,
                ),
            )
            return model.claim_id, True

    def load_claims(self, *, public_only: bool = False) -> list[Claim]:
        sql = "SELECT claim_json FROM claims"
        if public_only:
            sql += " WHERE visibility = 'public'"
        sql += " ORDER BY created_at, id"
        conn = self.connect()
        try:
            rows = conn.execute(sql).fetchall()
        finally:
            conn.close()
        return [Claim.model_validate_json(row["claim_json"]) for row in rows]

    def list_claims(self, limit: int = 50, public_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT c.*, p.pmid, p.doi, p.title AS paper_title, p.url AS paper_url FROM claims c LEFT JOIN papers p ON p.id=c.paper_id"
        if public_only:
            sql += " WHERE c.visibility = 'public'"
        sql += " ORDER BY c.id DESC LIMIT ?"
        conn = self.connect()
        try:
            rows = conn.execute(sql, [max(1, min(int(limit), 300))]).fetchall()
        finally:
            conn.close()
        out = []
        for row in rows:
            item = _loads(row["claim_json"], {})
            item["paper"] = {
                "id": row["paper_id"],
                "pmid": row["pmid"],
                "doi": row["doi"],
                "title": row["paper_title"],
                "url": row["paper_url"],
            }
            out.append(item)
        return out

    # ------------------------------------------------------------------ knowledge items

    def upsert_knowledge_item(self, item: dict[str, Any], *, now: Optional[str] = None) -> bool:
        now = now or utc_now()
        with self.transaction(immediate=True) as conn:
            existing = conn.execute("SELECT 1 FROM knowledge_items WHERE id = ?", (item["id"],)).fetchone()
            if existing is not None:
                return False
            conn.execute(
                "INSERT INTO knowledge_items(id, layer, name, statement, scope_json, assumptions_json, "
                "evidence_json, uncertainty, status, origin, visibility, details_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    item["id"],
                    item["layer"],
                    item["name"],
                    item["statement"],
                    _dumps(item.get("scope") or {}),
                    _dumps(item.get("assumptions") or []),
                    _dumps(item.get("evidence") or []),
                    item.get("uncertainty") or "",
                    item.get("status") or "curated",
                    item.get("origin") or "seed",
                    item.get("visibility") or "public",
                    _dumps(item.get("details") or {}),
                    now,
                    now,
                ),
            )
        return True

    def list_knowledge_items(self, *, layer: Optional[str] = None, public_only: bool = True, limit: int = 500) -> list[dict[str, Any]]:
        sql = "SELECT * FROM knowledge_items"
        clauses = []
        params: list[Any] = []
        if layer:
            clauses.append("layer = ?")
            params.append(layer)
        if public_only:
            clauses.append("visibility = 'public'")
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY layer, id LIMIT ?"
        params.append(int(limit))
        conn = self.connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
        return [
            {
                "id": row["id"],
                "layer": row["layer"],
                "name": row["name"],
                "statement": row["statement"],
                "scope": _loads(row["scope_json"], {}),
                "assumptions": _loads(row["assumptions_json"], []),
                "evidence": _loads(row["evidence_json"], []),
                "uncertainty": row["uncertainty"],
                "status": row["status"],
                "origin": row["origin"],
                "details": _loads(row["details_json"], {}),
            }
            for row in rows
        ]

    def count_knowledge_layers(self) -> dict[str, int]:
        conn = self.connect()
        try:
            return {
                row["layer"]: int(row["count"])
                for row in conn.execute(
                    "SELECT layer, COUNT(*) AS count FROM knowledge_items WHERE visibility='public' GROUP BY layer"
                )
            }
        finally:
            conn.close()

    # ------------------------------------------------------------------ theorems

    def upsert_theorem(self, item: dict[str, Any], *, verified: Optional[bool] = None, now: Optional[str] = None) -> None:
        now = now or utc_now()
        with self.transaction(immediate=True) as conn:
            conn.execute(
                "INSERT INTO theorem_registry(lean_name, module, source_path, source_line, statement, "
                "biological_interpretation, assumptions_json, example, failure_condition, tags_json, "
                "origin, proof_source, axioms_json, dependencies_json, kernel_verified, verified_at, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(lean_name) DO UPDATE SET module=excluded.module, source_path=excluded.source_path, "
                "source_line=excluded.source_line, statement=excluded.statement, "
                "biological_interpretation=excluded.biological_interpretation, assumptions_json=excluded.assumptions_json, "
                "example=excluded.example, failure_condition=excluded.failure_condition, tags_json=excluded.tags_json, "
                "origin=excluded.origin, proof_source=CASE WHEN excluded.proof_source <> '' THEN excluded.proof_source ELSE theorem_registry.proof_source END, "
                "axioms_json=CASE WHEN excluded.axioms_json <> '[]' THEN excluded.axioms_json ELSE theorem_registry.axioms_json END, "
                "dependencies_json=excluded.dependencies_json, kernel_verified=MAX(theorem_registry.kernel_verified, excluded.kernel_verified), "
                "verified_at=COALESCE(excluded.verified_at, theorem_registry.verified_at), updated_at=excluded.updated_at",
                (
                    item["lean_name"],
                    item.get("module") or "",
                    item.get("source_path") or "",
                    item.get("source_line"),
                    item.get("statement") or "",
                    item.get("biological_interpretation") or "",
                    _dumps(item.get("assumptions") or []),
                    item.get("example") or "",
                    item.get("failure_condition") or "",
                    _dumps(item.get("tags") or []),
                    item.get("origin") or "source",
                    item.get("proof_source") or "",
                    _dumps(item.get("axioms") or []),
                    _dumps(item.get("dependencies") or []),
                    1 if (verified if verified is not None else item.get("kernel_verified")) else 0,
                    now if (verified if verified is not None else item.get("kernel_verified")) else None,
                    now,
                    now,
                ),
            )

    def get_theorem(self, lean_name: str) -> Optional[dict[str, Any]]:
        conn = self.connect()
        try:
            row = conn.execute("SELECT * FROM theorem_registry WHERE lean_name = ?", (lean_name,)).fetchone()
        finally:
            conn.close()
        return self._theorem_dict(row) if row else None

    @staticmethod
    def _theorem_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "lean_name": row["lean_name"],
            "module": row["module"],
            "source_path": row["source_path"],
            "source_line": row["source_line"],
            "statement": row["statement"],
            "biological_interpretation": row["biological_interpretation"],
            "assumptions": _loads(row["assumptions_json"], []),
            "example": row["example"],
            "failure_condition": row["failure_condition"],
            "tags": _loads(row["tags_json"], []),
            "origin": row["origin"],
            "proof_source": row["proof_source"],
            "axioms": _loads(row["axioms_json"], []),
            "dependencies": _loads(row["dependencies_json"], []),
            "kernel_verified": bool(row["kernel_verified"]),
            "verified_at": row["verified_at"],
        }

    def list_theorems(self, *, verified_only: bool = True, limit: int = 300, offset: int = 0) -> list[dict[str, Any]]:
        sql = "SELECT * FROM theorem_registry"
        if verified_only:
            sql += " WHERE kernel_verified = 1"
        sql += " ORDER BY origin, module, lean_name LIMIT ? OFFSET ?"
        conn = self.connect()
        try:
            rows = conn.execute(sql, [int(limit), int(offset)]).fetchall()
        finally:
            conn.close()
        return [self._theorem_dict(row) for row in rows]

    def record_proof_run(self, *, subject_kind: str, subject_id: str, theorem_name: str, result: Any, now: Optional[str] = None) -> None:
        now = now or utc_now()
        with self.transaction(immediate=True) as conn:
            conn.execute(
                "INSERT INTO proof_runs(subject_kind, subject_id, theorem_name, ok, elapsed, axioms_json, "
                "detail, stdout, stderr, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    subject_kind,
                    subject_id,
                    theorem_name,
                    1 if result.ok else 0,
                    float(result.elapsed),
                    _dumps(list(result.axioms)),
                    result.detail or "",
                    (result.stdout or "")[-20000:],
                    (result.stderr or "")[-20000:],
                    now,
                ),
            )

    # ------------------------------------------------------------------ candidates

    @staticmethod
    def candidate_id(result: Any, pattern_id: str = "") -> str:
        payload = {
            "conclusion_id": result.conclusion_id,
            "pattern_id": pattern_id,
            "statement": result.statement,
            "formal_statement": result.formal_statement,
            "evidence": sorted(result.evidence),
            "bridges": sorted(result.bridges),
        }
        return "cand-" + _canonical_hash(payload)[:16]

    def save_candidate(
        self,
        candidate: dict[str, Any],
        *,
        theorem_dependencies: Optional[list[tuple[str, str]]] = None,
        now: Optional[str] = None,
    ) -> tuple[str, bool]:
        """Persist a candidate without publishing it. Repeating an identical result is a no-op."""

        now = now or utc_now()
        content_hash = _canonical_hash(
            {
                "pattern_id": candidate["pattern_id"],
                "statement": candidate["statement"],
                "formal_statement": candidate.get("formal_statement"),
                "evidence": sorted(candidate.get("evidence") or []),
                "bridges": sorted(candidate.get("bridges") or []),
            }
        )
        candidate_id = candidate.get("id") or ("cand-" + content_hash[:16])
        with self.transaction(immediate=True) as conn:
            existing = conn.execute("SELECT id FROM candidates WHERE content_hash = ?", (content_hash,)).fetchone()
            if existing is not None:
                return str(existing["id"]), False
            conn.execute(
                "INSERT INTO candidates(id, content_hash, pattern_id, statement, formal_statement, proof_status, "
                "empirical_status, proof_source, lean_theorem, lean_axioms_json, evidence_json, bridges_json, "
                "assumptions_json, scores_json, ir_json, artifact, detail, countermodel, failure_condition, notes_json, "
                "visibility, review_status, review_note, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'private', 'unreviewed', '', ?, ?)",
                (
                    candidate_id,
                    content_hash,
                    candidate["pattern_id"],
                    candidate["statement"],
                    candidate.get("formal_statement"),
                    candidate["proof_status"],
                    candidate.get("empirical_status") or "Untested",
                    candidate.get("proof_source"),
                    candidate.get("lean_theorem"),
                    _dumps(candidate.get("lean_axioms") or []),
                    _dumps(candidate.get("evidence") or []),
                    _dumps(candidate.get("bridges") or []),
                    _dumps(candidate.get("assumptions") or []),
                    _dumps(candidate.get("scores") or {}),
                    _dumps(candidate.get("ir") or {}),
                    candidate.get("artifact") or "",
                    candidate.get("detail") or "",
                    candidate.get("countermodel"),
                    candidate.get("failure_condition"),
                    _dumps(candidate.get("notes") or []),
                    now,
                    now,
                ),
            )
            for claim_id in candidate.get("evidence") or []:
                conn.execute(
                    "INSERT OR IGNORE INTO candidate_evidence(candidate_id, claim_id) VALUES (?, ?)",
                    (candidate_id, claim_id),
                )
            for lean_name, relation in theorem_dependencies or []:
                conn.execute(
                    "INSERT OR IGNORE INTO candidate_theorems(candidate_id, lean_name, relation) VALUES (?, ?, ?)",
                    (candidate_id, lean_name, relation),
                )
            return candidate_id, True

    @staticmethod
    def _candidate_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "pattern_id": row["pattern_id"],
            "statement": row["statement"],
            "formal_statement": row["formal_statement"],
            "proof_status": row["proof_status"],
            "empirical_status": row["empirical_status"],
            "proof_source": row["proof_source"],
            "lean_theorem": row["lean_theorem"],
            "lean_axioms": _loads(row["lean_axioms_json"], []),
            "evidence": _loads(row["evidence_json"], []),
            "bridges": _loads(row["bridges_json"], []),
            "assumptions": _loads(row["assumptions_json"], []),
            "scores": _loads(row["scores_json"], {}),
            "ir": _loads(row["ir_json"], {}),
            "artifact": row["artifact"],
            "detail": row["detail"],
            "countermodel": row["countermodel"],
            "failure_condition": row["failure_condition"],
            "notes": _loads(row["notes_json"], []),
            "visibility": row["visibility"],
            "review_status": row["review_status"],
            "review_note": row["review_note"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_candidate(self, candidate_id: str) -> Optional[dict[str, Any]]:
        conn = self.connect()
        try:
            row = conn.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
            if row is None:
                return None
            item = self._candidate_dict(row)
            item["theorem_links"] = [
                dict(link)
                for link in conn.execute(
                    "SELECT lean_name, relation FROM candidate_theorems WHERE candidate_id = ? ORDER BY lean_name",
                    (candidate_id,),
                )
            ]
        finally:
            conn.close()
        return item

    def list_candidates(self, *, public_only: bool = True, limit: int = 100) -> list[dict[str, Any]]:
        sql = "SELECT * FROM candidates"
        if public_only:
            sql += " WHERE visibility = 'public'"
        sql += " ORDER BY updated_at DESC, id LIMIT ?"
        conn = self.connect()
        try:
            rows = conn.execute(sql, [max(1, min(int(limit), 500))]).fetchall()
            out = []
            for row in rows:
                item = self._candidate_dict(row)
                item["theorem_links"] = [
                    dict(link)
                    for link in conn.execute(
                        "SELECT lean_name, relation FROM candidate_theorems WHERE candidate_id = ? ORDER BY lean_name",
                        (item["id"],),
                    )
                ]
                out.append(item)
            return out
        finally:
            conn.close()

    def review_candidate(self, candidate_id: str, *, visibility: str, note: str = "", review_status: str = "reviewed") -> bool:
        if visibility not in ("private", "public"):
            raise ValueError("visibility must be private or public")
        with self.transaction(immediate=True) as conn:
            cur = conn.execute(
                "UPDATE candidates SET visibility = ?, review_status = ?, review_note = ?, updated_at = ? WHERE id = ?",
                (visibility, review_status, note, utc_now(), candidate_id),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------ counts / heartbeat

    def counts(self) -> dict[str, Any]:
        conn = self.connect()
        try:
            def scalar(table: str, where: str = "") -> int:
                return int(conn.execute(f"SELECT COUNT(*) FROM {table} {where}").fetchone()[0])

            return {
                "papers": scalar("papers"),
                "paper_versions": scalar("paper_versions"),
                "claims": scalar("claims"),
                "public_claims": scalar("claims", "WHERE visibility='public'"),
                "candidates": scalar("candidates"),
                "public_candidates": scalar("candidates", "WHERE visibility='public'"),
                "theorems_total": scalar("theorem_registry"),
                "theorems_source": scalar("theorem_registry", "WHERE origin='source'"),
                "theorems_derived": scalar("theorem_registry", "WHERE origin='derived'"),
                "theorems_verified": scalar("theorem_registry", "WHERE kernel_verified=1"),
                "axioms": scalar("knowledge_items", "WHERE visibility='public'"),
                "proof_runs": scalar("proof_runs"),
                "events": scalar("events"),
                "jobs": scalar("jobs"),
            }
        finally:
            conn.close()

    def heartbeat(self, worker_id: str, *, status: str, pid: int, host: str, started_at: str, info: Optional[dict[str, Any]] = None) -> None:
        now = utc_now()
        with self.transaction(immediate=True) as conn:
            conn.execute(
                "INSERT INTO worker_heartbeats(worker_id, started_at, last_seen, status, pid, host, info_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(worker_id) DO UPDATE SET last_seen=excluded.last_seen, "
                "status=excluded.status, pid=excluded.pid, host=excluded.host, info_json=excluded.info_json",
                (worker_id, started_at, now, status, pid, host, _dumps(info or {})),
            )

    def list_workers(self) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute("SELECT * FROM worker_heartbeats ORDER BY last_seen DESC").fetchall()
        finally:
            conn.close()
        return [
            {
                "worker_id": row["worker_id"],
                "started_at": row["started_at"],
                "last_seen": row["last_seen"],
                "status": row["status"],
                "pid": row["pid"],
                "host": row["host"],
                "info": _loads(row["info_json"], {}),
            }
            for row in rows
        ]

    def get_meta(self, key: str, default: Any = None) -> Any:
        conn = self.connect()
        try:
            row = conn.execute("SELECT value_json FROM meta WHERE key = ?", (key,)).fetchone()
        finally:
            conn.close()
        return _loads(row["value_json"], default) if row else default

    def set_meta(self, key: str, value: Any) -> None:
        with self.transaction(immediate=True) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value_json TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO meta(key, value_json) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json",
                (key, _dumps(value)),
            )


__all__ = ["KnowledgeStore", "SCHEMA_VERSION", "utc_now"]
