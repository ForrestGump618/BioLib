"""Release checks for the read-only API, snapshots and explorer."""
import copy
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from biolib.evidence import Claim
from biolib.public_snapshot import is_conjecture, project_snapshot
from biolib.server.app import create_app
from conftest import minimal_claim_dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_site import attach_titles, build, verify_records  # noqa: E402


def snapshot():
    return json.loads((ROOT / "web/data/snapshot.json").read_text(encoding="utf-8"))


def test_snapshot_and_public_graph_are_consistent(tmp_path):
    data = snapshot()
    assert project_snapshot(copy.deepcopy(data)) == data
    build(tmp_path)
    boot = json.loads(next((tmp_path / "data").glob("index-*.json")).read_text(encoding="utf8"))
    assert "authority" not in boot and "papers" not in boot and "theorems" not in boot
    assert "snapshot.json" not in (tmp_path / "index.html").read_text(encoding="utf8")
    for name, part in boot["parts"].items():
        assert json.loads((tmp_path / part).read_text(encoding="utf8")) == data[name]
    data["graph"]["edges"].pop()
    with pytest.raises(ValueError, match="Missing evidence chain"):
        verify_records(data)


def test_recorded_audit_fails_closed_on_hash_and_location_mismatch():
    data = snapshot()
    t = next(r for r in data["theorems"]["items"] if r["origin"] == "source")
    t["verified_hash"] = "stale"
    with pytest.raises(ValueError, match="stale"):
        verify_records(data)
    t["source_line"] += 1
    with pytest.raises(ValueError, match="location mismatch"):
        verify_records(data)


def test_worker_and_event_fields_are_public_only(store):
    store.heartbeat("unit", status="idle", host="unit-host", pid=42,
                    started_at="2026-01-01T00:00:00+00:00", info={"current_job": "unit-job"})
    store.log_event("fixture", "public event", {"candidate_ids": ["hidden-id"], "created": 2})
    client = TestClient(create_app(store))
    overview = client.get("/api/overview").json()
    assert overview["worker"]["alive"] is True
    assert "unit-host" not in json.dumps(overview)
    assert not set(overview["worker"]).intersection({"pid", "host", "info", "worker_id"})
    assert overview["last_event"]["data"] == {"created": 2}
    assert client.get("/api/activity").json()["items"][0]["data"] == {"created": 2}


def test_conditional_model_examples_are_not_unproved_conjectures():
    assert is_conjecture({"proof_status": "Undetermined", "result_kind": "unproved_conjecture"})
    for status in ("Conditional", "Proven", "Counterexample", "Inconsistent"):
        assert not is_conjecture({"proof_status": status, "result_kind": "unproved_conjecture"})
    assert not is_conjecture({"proof_status": "Undetermined", "result_kind": "illustrative_formalization"})


def test_reviews_require_public_evidence_and_retractions_hide_copies(store):
    key, _ = store.save_claim(Claim.model_validate(minimal_claim_dict()))
    candidate, _ = store.save_candidate({
        "pattern_id": "unit", "statement": "unpublished test", "proof_status": "Undetermined",
        "empirical_status": "Untested", "evidence": [key], "ir": {}, "result_kind": "unproved_conjecture",
    })
    checks = dict.fromkeys(["proof_source_checked", "axioms_checked", "evidence_traceable", "scope_and_wording_checked"], True)
    with pytest.raises(ValueError, match="not active and public"):
        store.review_candidate(candidate, visibility="public", note="fixture", reviewer="tester", checks=checks)
    assert store.list_candidates(public_only=True) == []
    store.upsert_knowledge_item({"id": "AX-OBS-" + key, "layer": "empirical_observations",
                                 "name": "fixture", "statement": "fixture", "status": "test"})
    store.retract_claim(key, reason="test-only record")
    assert store.list_knowledge_items(layer="empirical_observations") == []


def test_snapshot_export_fetches_pages_atomically(tmp_path, monkeypatch):
    from argparse import Namespace
    from io import BytesIO
    from urllib.parse import parse_qs, urlparse
    from biolib.cli import cmd_snapshot
    data = snapshot()
    data["papers"]["total"] = len(data["papers"]["items"])
    out = tmp_path / "snapshot.json"
    options = Namespace(api_url="https://fixture.invalid", out=out)
    offsets = []

    def fetch(url, timeout):
        parsed = urlparse(url)
        kind = parsed.path.split("/")[-1]
        payload = data[kind]
        if kind == "papers":
            offset = int(parse_qs(parsed.query).get("offset", ["0"])[0])
            offsets.append(offset)
            payload = {**payload, "items": payload["items"][offset:offset+20]}
        return BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr("urllib.request.urlopen", fetch)
    assert cmd_snapshot(options) == 0
    body = out.read_bytes()
    assert offsets == list(range(0, data["papers"]["total"], 20))
    assert json.loads(body)["papers"] == data["papers"]
    data["papers"]["total"] += 1
    assert cmd_snapshot(options) == 2
    assert out.read_bytes() == body


def test_reconciled_papers_have_unique_identifiers_and_provenance():
    from restore_papers import validate_listing

    data = snapshot()
    papers = data["papers"]
    if "public_exports" not in papers:
        assert len(papers["items"]) == papers["total"]
        return
    versions = data["overview"]["counts"]["paper_versions"]
    validate_listing(papers, versions)
    recorded_ids = [key for source in papers["public_exports"] for key in source["ids"]]
    assert recorded_ids == [row["id"] for row in papers["items"]]
    papers["items"][-1]["title"] = "modified"
    with pytest.raises(ValueError, match="invalid paper hash"):
        validate_listing(papers, versions)

def test_only_exact_public_titles_receive_display_translations():
    rows = [{"title": "A", "status": "original"}, {"title": "B"}, {"title": "C"}]
    assert attach_titles(rows, {"A": "公开题名", "B extra": "不同版本", "C": "<b>标签</b>"}) == 1
    assert rows == [{"title": "A", "title_zh": "公开题名", "status": "original"},
                    {"title": "B"}, {"title": "C"}]


def test_italic_species_in_original_title():
    rows = [{"title": "A <i>species</i>"}]
    assert attach_titles(rows, {"A species": "某物种"}) == 1
    assert rows[0]["title"] == "A <i>species</i>"
