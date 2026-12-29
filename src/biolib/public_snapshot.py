"""Public projections shared by the API and the static snapshot exporter."""

from __future__ import annotations

from typing import Any

Row = dict[str, Any]


def _project(record: Row, keys: str) -> Row:
    return {key: record[key] for key in keys.split() if key in record}


def public_event(event: Row) -> Row:
    # Keep aggregate outcomes. Raw errors, cursors, job IDs, worker IDs and revoked
    # candidate IDs are operator metadata, even when the event itself is public.
    data = _project(event.get("data") or {}, (
        "source version records created updated unchanged fetched duplicates "
        "new_candidates generated verified failed catalogued elapsed_seconds "
        "claims_created claims_matched skipped_ambiguous_context sentences_scanned "
        "total_available signal result_kind theorem"
    ))
    return {**_project(event, "id ts kind message"), "data": data}


def public_overview(record: Row) -> Row:
    info = _project(record, (
        "service version generated_at status counts jobs knowledge_layers authority "
        "last_theory_tick disclaimer api_mode"
    ))
    info["workers"] = [
        _project(worker, "started_at last_seen status age_seconds alive")
        for worker in record.get("workers", [])
    ]
    info["worker"] = info["workers"][0] if info["workers"] else None
    info["crawl"] = [
        _project(item, "source total_seen last_status last_run_at next_run_at")
        for item in record.get("crawl", [])
    ]
    last = record.get("last_event")
    info["last_event"] = public_event(last) if last else None
    return info


def is_conjecture(item: Row) -> bool:
    # Neither a conditional result nor a refuted statement is an open conjecture.
    return item.get("result_kind") == "unproved_conjecture" and item.get("proof_status") == "Undetermined"


def project_snapshot(snapshot: Row) -> Row:
    """Strip legacy service metadata and derive a consistent public subset."""
    snapshot["overview"] = public_overview(snapshot["overview"])
    snapshot["activity"]["items"] = [public_event(row) for row in snapshot["activity"]["items"]]
    open_items = [row for row in snapshot["candidates"]["items"] if is_conjecture(row)]
    snapshot["conjectures"] = {"items": open_items, "count": len(open_items)}
    return snapshot
