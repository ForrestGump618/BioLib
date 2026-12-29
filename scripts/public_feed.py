"""Read-only, fail-closed export of public bibliography and aggregate operations."""
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


def export(db):
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN")
        def scalar(sql, args=()):
            return conn.execute(sql, args).fetchone()[0]

        worker = conn.execute("SELECT last_seen,status FROM worker_heartbeats ORDER BY last_seen DESC LIMIT 1").fetchone()
        if worker is None:
            raise ValueError("no worker heartbeat")
        sources = {}
        for row in conn.execute("SELECT source,last_status,last_run_at FROM crawl_state"):
            if row[0] in ("pubmed", "europepmc"):
                sources[row[0]] = {"at": row[2], "status": "ok" if row[1] == "ok" else "error"}
        for key in ("signor", "rhea", "reactome", "go_cam"):
            health = conn.execute("SELECT value_json FROM meta WHERE key=?", ("health_" + key,)).fetchone()
            last = scalar("SELECT max(finished_at) FROM source_imports WHERE source=? AND status IN ('completed','unchanged')", (key,))
            info = json.loads(health[0]) if health else {}
            if key == "rhea" and not last:
                last = scalar("SELECT max(retrieved_at) FROM authoritative_records WHERE source='rhea'")
            sources[key] = {"at": info.get("at", last), "success": last, "checked": info.get("checked"),
                            "status": info.get("status", "ok" if last else "unknown")}
        def meta(name):
            value = conn.execute("SELECT value_json FROM meta WHERE key=?", (name,)).fetchone()
            return json.loads(value[0]) if value else {}
        audit = meta("evidence_audit")
        papers = []
        # Never include abstracts, full URLs, error messages, queries or extracted claims.
        for row in conn.execute("""SELECT pmid,title,year,source FROM papers
                WHERE ((source='pubmed' AND query_key='p53_mdm2_feedback')
                OR (source='europepmc' AND query_key='p53_mdm2_europepmc'))
                AND pmid IS NOT NULL ORDER BY updated_at DESC,id DESC LIMIT 200"""):
            if re.fullmatch(r"[1-9][0-9]{0,8}", row[0]):
                papers.append(dict(row))
        jobs = dict(conn.execute("SELECT state,count(*) FROM jobs GROUP BY state"))
        def event(kind):
            return scalar("SELECT max(ts) FROM events WHERE kind=?", (kind,))
        status = worker["status"].split(":")[0]
        return dict(version=1, exported=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    heartbeat=worker["last_seen"], state=status if status in ("idle","running","stopped") else "unknown",
                    blocked=len(audit.get("blocked", [])), conflicts=len(audit.get("conflicts", [])),
                    benchmark_active=scalar("SELECT count(*) FROM claims c LEFT JOIN claim_lifecycle l ON c.id=l.claim_id WHERE c.id IN ('CLM-0001','CLM-0004') AND c.visibility='public' AND COALESCE(l.status,'active')='active'") == 2,
                    jobs={k: jobs.get(k, 0) for k in ("done","pending","running","failed")},
                    sources=sources, papers=papers, crawl=event("crawl.completed"), theory=event("theory.completed"),
                    verified=scalar("SELECT count(*) FROM theorem_registry WHERE kernel_verified=1 AND verified_hash=source_hash"),
                    proof=scalar("SELECT max(created_at) FROM proof_runs WHERE ok=1"),
                    audit=event("theorems.audited"), invalidated=event("knowledge.invalidated"),
                    withdrawn=scalar("SELECT count(*) FROM claim_lifecycle WHERE status='retracted'"),
                    records=scalar("SELECT count(*) FROM authoritative_records"))
    finally:
        conn.close()


if __name__ == "__main__":
    payload = export(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
