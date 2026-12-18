from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from biolib.evidence import Claim
from biolib.knowledge.crawler import (
    CrawlQuery, CrossrefConnector, EuropePMCConnector, HttpResponse, PubMedConnector, parse_pubmed_xml, run_crawl,
)
from conftest import minimal_claim_dict


def make_paper(**overrides):
    paper = {
        "source": "pubmed", "source_id": "12345678", "pmid": "12345678", "doi": "10.1000/test", "pmcid": None,
        "title": "A public test record", "abstract": "Abstract text.", "authors": ["A Person"],
        "journal": "Test Journal", "publication_date": "2026 Jan", "year": 2026, "license": None,
        "url": "https://pubmed.ncbi.nlm.nih.gov/12345678/", "query_key": "test", "classification": {"score": 0.2},
    }
    paper.update(overrides)
    return paper


def test_job_queue_dedupe_claim_retry_backoff_complete(store):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job_id, created = store.enqueue("crawl", {"query_key": "x"}, dedupe_key="crawl:x:1", now=now.isoformat())
    assert created
    assert store.enqueue("crawl", {}, dedupe_key="crawl:x:1", now=now.isoformat()) == (job_id, False)
    claimed = store.claim_job("worker-a", lease_seconds=60, now=now.isoformat())
    assert claimed and claimed["id"] == job_id and claimed["attempts"] == 1
    assert store.claim_job("worker-b", now=now.isoformat()) is None
    store.fail_job(job_id, "temporary", now=now.isoformat(), backoff_seconds=10)
    assert store.get_job(job_id)["state"] == "pending"
    assert store.get_job(job_id)["available_at"] > now.isoformat()
    assert store.claim_job("worker-a", now=now.isoformat()) is None
    later = (now + timedelta(seconds=11)).isoformat()
    claimed = store.claim_job("worker-a", now=later)
    assert claimed and claimed["attempts"] == 2
    store.complete_job(job_id, {"ok": True})
    assert store.get_job(job_id)["state"] == "done" and store.get_job(job_id)["result"] == {"ok": True}


def test_expired_lease_recovery_does_not_duplicate_or_lose_work(store):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job_id, _ = store.enqueue("theory_tick", {}, dedupe_key="tick:1", now=now.isoformat())
    claimed = store.claim_job("dead-worker", lease_seconds=30, now=now.isoformat())
    assert claimed and claimed["id"] == job_id
    assert store.recover_jobs(now=(now + timedelta(seconds=29)).isoformat()) == 0
    assert store.recover_jobs(now=(now + timedelta(seconds=31)).isoformat()) == 1
    assert store.get_job(job_id)["state"] == "pending"
    again = store.claim_job("new-worker", now=(now + timedelta(seconds=32)).isoformat())
    assert again and again["id"] == job_id and again["attempts"] == 2
    from biolib.knowledge.store import KnowledgeStore
    reopened = KnowledgeStore(store.path)
    assert reopened.get_job(job_id)["state"] == "running"


def test_paper_dedupe_by_pmid_doi_and_version_history(store):
    now = "2026-01-01T00:00:00+00:00"
    pid, created, changed = store.save_paper(make_paper(), now=now)
    assert created and not changed
    assert store.save_paper(make_paper(), now=now) == (pid, False, False)
    assert store.save_paper(make_paper(source="crossref", source_id="10.1000/test", pmid=None), now=now) == (pid, False, False)
    changed_id, created2, changed2 = store.save_paper(make_paper(abstract="Corrected abstract."), now="2026-01-02T00:00:00+00:00")
    assert changed_id == pid and not created2 and changed2
    assert store.get_paper(pid)["version"] == 2 and store.get_paper(pid)["abstract"] == "Corrected abstract."
    assert store.counts()["papers"] == 1 and store.counts()["paper_versions"] == 1


def test_claim_and_candidate_dedupe_and_private_by_default(store):
    claim = Claim.model_validate(minimal_claim_dict())
    cid, new = store.save_claim(claim)
    assert new and cid == claim.claim_id
    assert store.save_claim(claim.model_copy(update={"claim_id": "CLM-9002"})) == (cid, False)
    assert store.list_claims(public_only=True) == []
    assert len(store.load_claims()) == 1
    candidate = {
        "pattern_id": "demo", "statement": "demo conclusion", "formal_statement": "True",
        "proof_status": "Proven", "evidence": [cid], "bridges": [], "assumptions": [],
        "scores": {}, "ir": {}, "lean_axioms": [],
    }
    cand_id, created = store.save_candidate(candidate)
    assert created and store.list_candidates(public_only=True) == []
    assert store.save_candidate(candidate) == (cand_id, False)
    assert store.counts()["candidates"] == 1 and store.counts()["public_candidates"] == 0
    with pytest.raises(ValueError, match="reviewer"):
        store.review_candidate(cand_id, visibility="public", note="x")
    # Unit-only store fixture has no kernel proof source; direct public promotion is refused.
    with pytest.raises(ValueError, match="proof_source_checked|kernel proof"):
        store.review_candidate(cand_id, visibility="public", note="fixture", reviewer="tester", checks={"proof_source_checked": True})
    assert store.list_candidates(public_only=True) == []
    assert not store.review_candidate("missing", visibility="public", note="x")


PUBMED_XML = """<?xml version="1.0"?>
<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>12345678</PMID><Article>
<Journal><ISOAbbreviation>J Test</ISOAbbreviation><JournalIssue><PubDate><Year>2026</Year><Month>Jan</Month><Day>02</Day></PubDate></JournalIssue></Journal>
<ArticleTitle>A <i>p53</i> test title</ArticleTitle>
<Abstract><AbstractText Label="BACKGROUND">In human cancer cells, MDM2 inhibits p53.</AbstractText><AbstractText>Second part.</AbstractText></Abstract>
<AuthorList><Author><LastName>Person</LastName><Initials>AP</Initials></Author><Author><CollectiveName>Test Consortium</CollectiveName></Author></AuthorList>
</Article></MedlineCitation><PubmedData><ArticleIdList><ArticleId IdType="pubmed">12345678</ArticleId><ArticleId IdType="doi">10.1000/test</ArticleId><ArticleId IdType="pmc">PMC1</ArticleId></ArticleIdList></PubmedData></PubmedArticle></PubmedArticleSet>"""


class FakeTransport:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def get(self, url, params, headers):
        self.calls.append((url, params, headers))
        return self.handler(url, params, headers)


def test_pubmed_xml_parser_preserves_source_fields_and_abstract_only():
    papers = parse_pubmed_xml(PUBMED_XML, query_key="q")
    assert len(papers) == 1
    paper = papers[0]
    assert paper["pmid"] == "12345678" and paper["doi"] == "10.1000/test" and paper["pmcid"] == "PMC1"
    assert paper["title"] == "A p53 test title"
    assert paper["abstract"] == "BACKGROUND: In human cancer cells, MDM2 inhibits p53. Second part."
    assert paper["authors"] == ["Person AP", "Test Consortium"]
    assert paper["year"] == 2026 and paper["license"] is None
    assert paper["classification"]["mechanistic_candidate"] is True


def test_pubmed_connector_resumes_cursor_and_run_crawl_deduplicates(store):
    def handler(url, params, headers):
        if "esearch" in url:
            offset = int(params.get("retstart", 0))
            return HttpResponse(200, json.dumps({"esearchresult": {"count": "3", "idlist": ["12345678"] if offset == 0 else ["12345679"]}}))
        return HttpResponse(200, PUBMED_XML.replace("12345678", params["id"]))

    transport = FakeTransport(handler)
    query = CrawlQuery("test_pubmed", "pubmed", "p53 MDM2", limit=1, interval_seconds=60)
    connector = PubMedConnector(transport, min_interval=0)
    store.set_crawl_state("test_pubmed", source="pubmed", query=query.query, cursor={"retstart": 1, "count": 3}, total_seen=1)
    result = run_crawl(store, query, connector, now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert result["created"] == 1 and result["fetched"] == 1
    state = store.get_crawl_state("test_pubmed")
    assert state["cursor"]["page_retstart"] == 1, state
    assert state["total_seen"] == 2 and state["last_status"] == "ok"
    assert store.job_counts()["pending"] == 1
    again = run_crawl(store, query, connector, now=datetime(2026, 1, 1, 0, 1, tzinfo=timezone.utc))
    assert again["created"] == 0 and again["duplicates"] == 1
    assert store.counts()["papers"] == 1 and store.job_counts()["pending"] == 1


def test_crawl_failure_preserves_last_good_cursor(store):
    store.set_crawl_state("q", source="pubmed", query="x", cursor={"retstart": 5, "count": 9}, total_seen=4)
    class FailingConnector:
        def fetch(self, *args, **kwargs):
            raise RuntimeError("upstream unavailable")
    with pytest.raises(RuntimeError, match="upstream unavailable"):
        run_crawl(store, CrawlQuery("q", "pubmed", "x"), FailingConnector(), now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    state = store.get_crawl_state("q")
    assert state["cursor"] == {"retstart": 5, "count": 9} and state["total_seen"] == 4
    assert state["last_status"] == "error" and "upstream unavailable" in state["last_error"]


def test_europepmc_and_crossref_connectors_return_traceable_records():
    def epmc(url, params, headers):
        return HttpResponse(200, json.dumps({
            "hitCount": 3, "nextCursorMark": "NEXT",
            "resultList": {"result": [{
                "id": "PMC1", "pmid": "12345678", "doi": "10.1/x", "title": "p53 <i>test</i>",
                "abstractText": "<p>In mice, p53 activates MDM2 in an assay.</p>", "pubYear": "2026",
                "firstPublicationDate": "2026-01-01", "journalTitle": "J Test", "license": "cc-by",
                "source": "PMC", "authorList": {"author": [{"fullName": "A Person"}]},
            }]}
        }))
    page = EuropePMCConnector(FakeTransport(epmc)).fetch("q", cursor={"cursorMark": "*"}, limit=1)
    assert page.total == 3 and page.cursor["cursorMark"] == "NEXT"
    assert page.papers[0]["source"] == "europepmc" and page.papers[0]["license"] == "cc-by"
    assert page.papers[0]["abstract"].startswith("In mice")
    def crossref(url, params, headers):
        return HttpResponse(200, json.dumps({"message": {"total-results": 1, "next-cursor": "NEXT", "items": [{
            "DOI": "10.1/y", "title": ["A test title"], "abstract": "<jats:p>In human cells MDM2 inhibits p53.</jats:p>",
            "author": [{"given": "Ada", "family": "Lovelace"}], "container-title": ["J Test"],
            "issued": {"date-parts": [[2026, 2, 3]]}, "license": [{"URL": "https://creativecommons.org/licenses/by/4.0/"}],
        }]}}))
    page = CrossrefConnector(FakeTransport(crossref)).fetch("q", limit=1)
    assert page.cursor["cursor"] == "NEXT" and page.total == 1
    assert page.papers[0]["year"] == 2026 and page.papers[0]["url"] == "https://doi.org/10.1/y"
    assert page.papers[0]["abstract"] == "In human cells MDM2 inhibits p53."
