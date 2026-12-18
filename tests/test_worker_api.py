from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from biolib.evidence import EvidenceStore
from biolib.knowledge.crawler import CrawlQuery, HttpResponse, PubMedConnector
from biolib.knowledge.formalize import mark_source_theorems_verified
from biolib.knowledge.store import utc_now
from biolib.knowledge.worker import KnowledgeWorker, WorkerConfig
from biolib.server import create_app
from conftest import ROOT


ABSTRACT = "In human cancer cells, MDM2 inhibits p53. p53 activates MDM2 in the same cell assay."
XML = f"""<?xml version="1.0"?><PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>12345678</PMID><Article>
<Journal><ISOAbbreviation>J Test</ISOAbbreviation><JournalIssue><PubDate><Year>2026</Year></PubDate></JournalIssue></Journal>
<ArticleTitle>p53 MDM2 mechanism in human cells</ArticleTitle>
<Abstract><AbstractText>{ABSTRACT}</AbstractText></Abstract></Article></MedlineCitation>
<PubmedData><ArticleIdList><ArticleId IdType="doi">10.1000/test</ArticleId></ArticleIdList></PubmedData></PubmedArticle></PubmedArticleSet>"""


class Handler:
    def get(self, url, params, headers):
        if "esearch" in url:
            return HttpResponse(200, '{"esearchresult":{"count":"1","idlist":["12345678"]}}')
        return HttpResponse(200, XML)


def make_worker(store, fake_runner):
    query = CrawlQuery("test", "pubmed", "p53 MDM2 mechanism", limit=1, interval_seconds=3600, priority=10)
    config = WorkerConfig(
        project_dir=ROOT, evidence_dir=ROOT / "evidence", queries=(query,),
        theory_interval_seconds=3600, poll_seconds=1.0,
    )
    return KnowledgeWorker(
        store, config, runner=fake_runner,
        connector_factory=lambda source: PubMedConnector(Handler(), min_interval=0),
        now_fn=lambda: datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc),
        worker_id="test-worker",
    )


def seed_authority(store):
    record = {
        "id": "signor:SIGNOR-196116", "source": "signor", "source_record_id": "SIGNOR-196116", "source_version": "Oct2026",
        "record_type": "causal_relation", "name": "MDM2 down-regulates TP53", "species": "Homo sapiens",
        "evidence_type": "database_curated_causal_relation", "license_name": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/", "source_url": "https://signor.uniroma2.it/relation_result.php?id=SIGNOR-196116",
        "original_literature": ["PMID:22337874"], "retrieved_at": "2026-12-18T08:00:00+00:00", "payload_hash": "fixture-hash",
        "payload": {"row": ["fixture"]}, "normalized": {"signor_id": "SIGNOR-196116", "relation": "inhibits", "effect": "down-regulates quantity by destabilization", "mechanism": "ubiquitination", "pmid": "22337874", "score": 0.969, "sentence": "MDM2 suppresses p53.", "source_entity": {"name": "MDM2", "identifier": "Q00987"}, "target_entity": {"name": "TP53", "identifier": "P04637"}},
    }
    batch = SimpleNamespace(source="signor", version="Oct2026", records=[record], source_urls=["https://signor.uniroma2.it/"], license_name="CC BY 4.0", license_url="https://creativecommons.org/licenses/by/4.0/", retrieved_at="2026-12-18T08:00:00+00:00", notes="test fixture")
    store.save_authority_batch(batch)


def test_end_to_end_crawl_extract_formalize_persist_and_deduplicate(store, fake_runner):
    worker = make_worker(store, fake_runner)
    boot = worker.bootstrap()
    assert boot["source_theorems"] == 98 and boot["axioms_added"] >= 15
    assert store.counts()["theorems_source"] == 98 and store.counts()["theorems_verified"] == 0
    assert store.counts()["papers"] == 0
    seed_authority(store)
    processed = worker.run_until_idle(max_jobs=30)
    kinds = [item["kind"] for item in processed]
    assert kinds[:2] == ["crawl", "extract_evidence"]
    assert all(item["ok"] for item in processed)
    assert "theory_tick" in kinds
    counts = store.counts()
    assert counts["papers"] == 1 and counts["claims"] == 21
    assert counts["theorems_derived"] == 3 and counts["theorems_verified"] == 3
    assert counts["candidates"] == 1 and counts["public_candidates"] == 0
    assert counts["proof_runs"] >= 3
    assert store.job_counts()["pending"] == 0 and store.job_counts()["failed"] == 0
    paper = store.get_paper(1)
    assert paper and paper["pmid"] == "12345678" and paper["version"] == 1 and paper["classification"]["mechanistic_candidate"]
    extracted = [claim for claim in store.load_claims() if claim.claim_id.startswith("EXT-")]
    assert len(extracted) == 2 and all(claim.review_status.value == "pending_verification" for claim in extracted)
    assert any(call[0].startswith("biolib_derived_") for call in fake_runner.calls)
    derived = store.get_theorem("biolib_derived_mediation_decomposition_v1")
    assert derived and derived["kernel_verified"] and len(derived["dependencies"]) == 3
    assert "theorem biolib_derived_mediation_decomposition_v1" in derived["proof_source"]
    before = counts.copy()
    processed_again = worker.run_until_idle(max_jobs=30)
    assert processed_again == []
    assert store.counts() == before


def test_public_api_is_read_only_and_hides_unreviewed_candidates(store, fake_runner):
    worker = make_worker(store, fake_runner)
    worker.bootstrap()
    seed_authority(store)
    worker.run_until_idle(max_jobs=30)
    store.heartbeat(worker.worker_id, status="idle", pid=1, host="test-host", started_at=worker.started_at, info={})
    app = create_app(store)
    client = TestClient(app)
    overview = client.get("/api/overview").json()
    assert overview["status"] == "ok" and overview["worker"]["alive"] is True
    assert overview["counts"]["papers"] == 1 and overview["counts"]["candidates"] > 0
    assert overview["counts"]["public_candidates"] == 0
    assert overview["knowledge_layers"]["empirical_observations"] == 19
    assert overview["knowledge_layers"]["formal_theorems"] == 3
    assert client.get("/api/health").json()["worker_alive"] is True
    assert client.get("/api/candidates").json()["items"] == []
    assert client.get("/api/candidates").json()["private_held"] > 0
    papers = client.get("/api/papers?limit=1").json()
    assert papers["total"] == 1 and papers["items"][0]["url"].startswith("https://pubmed.ncbi.nlm.nih.gov/")
    assert client.get("/api/papers/1").status_code == 200
    assert client.get("/api/papers/999").status_code == 404
    claims = client.get("/api/claims").json()
    assert claims["count"] == 19 and all(not item["claim_id"].startswith("EXT-") for item in claims["items"])
    # Query flags cannot turn the public view into a private dump.
    assert client.get("/api/claims?public_only=false").json()["count"] == 19
    axioms = client.get("/api/axioms").json()
    assert axioms["counts"]["definitions"] == 4 and axioms["counts"]["formal_theorems"] == 3
    assert client.get("/api/axioms?layer=bad").status_code == 400
    assert client.get("/api/axioms?layer=physical_laws").json()["counts"]["physical_laws"] == 2
    theorems = client.get("/api/theorems").json()
    assert theorems["verified_total"] == 3 and all(item["origin"] == "derived" and item["kernel_verified"] for item in theorems["items"])
    assert all(item["proof_source"].startswith("import BioLib") for item in theorems["items"])
    activity = client.get("/api/activity").json()["items"]
    assert any(item["kind"] == "crawl.completed" for item in activity)
    assert any(item["kind"] == "theory.kernel_verified" for item in activity)
    assert client.get("/api/graph").json()["public_candidates"] == 0
    # No write or inference surface exists.
    assert client.post("/api/candidates", json={}).status_code == 405
    assert client.post("/api/overview", json={}).status_code == 405
    assert client.delete("/api/candidates").status_code == 405
    # Only an explicit review action publishes a curated-evidence candidate.
    curated_ids = {claim.claim_id for claim in EvidenceStore.from_dir(ROOT / "evidence").claims}
    candidates = store.list_candidates(public_only=False)
    chosen = next(
        item for item in candidates
        if item["pattern_id"].startswith("authority_")
    )
    mark_source_theorems_verified(store, {"BioLib.PhaseIII.negative_edge_decreases": ["propext"]})
    with __import__("pytest").raises(ValueError, match="mandatory checks"):
        store.review_candidate(chosen["id"], visibility="public", note="fixture", reviewer="tester", checks={"proof_source_checked": True})
    checks = {"proof_source_checked": True, "axioms_checked": True, "evidence_traceable": True, "scope_and_wording_checked": True}
    assert store.review_candidate(chosen["id"], visibility="public", note="unit-test structured curation review", reviewer="tester", checks=checks)
    review = store.get_candidate_review(chosen["id"])
    assert review and review["decision"] == "public" and review["checks"] == checks
    public = client.get("/api/candidates").json()
    assert [item["id"] for item in public["items"]] == [chosen["id"]]
    graph = client.get("/api/graph").json()
    assert graph["public_candidates"] == 1
    node_ids = {node["id"] for node in graph["nodes"]}
    assert "candidate:" + chosen["id"] in node_ids
    assert any(node_id.startswith("authority:") for node_id in node_ids)
    assert any(node_id.startswith("theorem:") for node_id in node_ids)
    assert graph["edges"] and all(edge["relation"] for edge in graph["edges"])
    assert "private_held" in public
    authority = client.get("/api/authority").json()
    assert authority["summary"]["by_source"]["signor"] == 1
    assert authority["items"][0]["source_version"] == "Oct2026" and authority["items"][0]["license_name"] == "CC BY 4.0"
    assert client.get("/api/authority/signor:SIGNOR-196116").status_code == 200


def test_worker_failure_is_retried_not_marked_done(store, fake_runner):
    worker = make_worker(store, fake_runner)
    worker.bootstrap()
    job_id, _ = store.enqueue("unknown_kind", {}, dedupe_key="bad:1", now="2026-12-18T08:00:00+00:00")
    outcome = worker.process_one(datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc))
    assert outcome and not outcome["ok"] and outcome["job_id"] == job_id
    job = store.get_job(job_id)
    assert job["state"] == "pending" and job["attempts"] == 1 and "unknown job kind" in job["error"]
