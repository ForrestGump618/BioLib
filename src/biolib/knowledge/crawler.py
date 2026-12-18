"""Incremental, source-attributed literature acquisition.

Only public bibliographic APIs are used: PubMed E-utilities, Europe PMC REST and Crossref.
The crawler stores metadata and the abstract as returned by the service. It never invents a
full-text detail, never claims a license the API did not state, and never bypasses a paywall.
Each successful page advances a persisted cursor; failures leave the previous cursor intact.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol, Sequence

USER_AGENT = "BioLib/0.1 public-literature-crawler (research metadata; contact via repository)"
MAX_RESPONSE_BYTES = 20 * 1024 * 1024


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


@dataclass
class HttpResponse:
    status: int
    text: str
    headers: dict[str, str] = field(default_factory=dict)


class Transport(Protocol):
    def get(self, url: str, params: dict[str, Any], headers: dict[str, str]) -> HttpResponse: ...


class UrllibTransport:
    """Small standard-library transport with polite bounded retries."""

    def __init__(self, timeout: float = 30.0, sleep=time.sleep):
        self.timeout = timeout
        self.sleep = sleep

    def get(self, url: str, params: dict[str, Any], headers: dict[str, str]) -> HttpResponse:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        target = f"{url}?{query}" if query else url
        request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json, application/xml, text/xml;q=0.9, */*;q=0.5"}
        request_headers.update(headers)
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                request = urllib.request.Request(target, headers=request_headers)
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    raw = response.read(MAX_RESPONSE_BYTES + 1)
                    if len(raw) > MAX_RESPONSE_BYTES:
                        raise ValueError("upstream response exceeded the size limit")
                    return HttpResponse(response.status, raw.decode("utf-8", "replace"), dict(response.headers))
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait = float(retry_after) if retry_after and retry_after.isdigit() else 1.5 * (2**attempt)
                self.sleep(min(wait, 10.0))
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                last_error = exc
                if attempt == 2:
                    raise
                self.sleep(1.0 * (2**attempt))
        if last_error is not None:
            raise last_error
        raise RuntimeError("request failed without an exception")


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _xml_text(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return _clean("".join(element.itertext()))


def _classify(title: str, abstract: str) -> dict[str, Any]:
    """Transparent keyword-based screening; it prioritises review, it never asserts truth."""

    text = f"{title} {abstract}".lower()
    mechanism_terms = (
        "mechanism", "mechanistic", "signals", "signalling", "signaling", "pathway",
        "activates", "activation", "inhibits", "inhibition", "feedback", "regulates",
        "regulation", "phosphorylat", "binds", "binding", "degradation", "ubiquitin",
        "catalytic", "kinetic", "steady state", "homeostasis", "mass balance",
    )
    experimental_terms = (
        "experiment", "assay", "knockout", "knockdown", "crispr", "mutation", "in vivo",
        "in vitro", "cell line", "mice", "mouse", "patients", "cohort", "crystal structure",
    )
    role_terms = ("review", "perspective", "commentary", "editorial")
    mechanism_hits = [term for term in mechanism_terms if term in text]
    experimental_hits = [term for term in experimental_terms if term in text]
    role_hits = [term for term in role_terms if term in text]
    score = min(1.0, 0.12 * len(mechanism_hits) + 0.05 * len(experimental_hits))
    if role_hits:
        score *= 0.7
    # Screening prioritises recall of mechanistic candidates for later extraction; a single
    # explicit directional mechanism term is enough to enter the candidate queue.
    mechanistic = bool(mechanism_hits and not role_hits)
    if "cancer" in text or "tumour" in text or "tumor" in text or "carcinoma" in text:
        area = "oncology"
    elif "neuron" in text or "brain" in text or "neural" in text:
        area = "neuroscience"
    elif "immune" in text or "t cell" in text or "antibody" in text:
        area = "immunology"
    elif any(term in text for term in ("metabol", "enzyme", "kinetic", "flux", "phosphate")):
        area = "metabolism"
    else:
        area = "general_biology"
    return {
        "mechanistic_candidate": mechanistic,
        "mechanism_score": round(score, 3),
        "area": area,
        "mechanism_hits": mechanism_hits,
        "experimental_hits": experimental_hits,
        "review_or_commentary": bool(role_hits),
        "method": "transparent keyword screening; not a scientific quality judgement",
    }


def _ncbi_identity() -> dict[str, str]:
    identity = {"tool": "BioLib"}
    email = os.environ.get("NCBI_EMAIL", "").strip()
    if email:
        identity["email"] = email
    api_key = os.environ.get("NCBI_API_KEY", "").strip()
    if api_key:
        identity["api_key"] = api_key
    return identity


def parse_pubmed_xml(text: str, query_key: str | None = None) -> list[dict[str, Any]]:
    root = ET.fromstring(text)
    papers: list[dict[str, Any]] = []
    for article_node in root.findall(".//PubmedArticle"):
        citation = article_node.find("MedlineCitation")
        if citation is None:
            continue
        pmid = _xml_text(citation.find("PMID"))
        article = citation.find("Article")
        if not pmid or article is None:
            continue
        title = _xml_text(article.find("ArticleTitle"))
        abstract_parts: list[str] = []
        for node in article.findall("Abstract/AbstractText"):
            value = _xml_text(node)
            if value:
                label = node.attrib.get("Label")
                abstract_parts.append(f"{label}: {value}" if label else value)
        abstract = " ".join(abstract_parts)
        journal_node = article.find("Journal")
        journal = _xml_text(journal_node.find("ISOAbbreviation")) if journal_node is not None else ""
        if not journal and journal_node is not None:
            journal = _xml_text(journal_node.find("Title"))
        authors: list[str] = []
        for author in article.findall("AuthorList/Author"):
            collective = _xml_text(author.find("CollectiveName"))
            if collective:
                authors.append(collective)
                continue
            last = _xml_text(author.find("LastName"))
            initials = _xml_text(author.find("Initials"))
            fore = _xml_text(author.find("ForeName"))
            if last:
                authors.append(f"{last} {initials or fore}".strip())
        date_node = article.find("Journal/JournalIssue/PubDate")
        year_text = _xml_text(date_node.find("Year")) if date_node is not None else ""
        month_text = _xml_text(date_node.find("Month")) if date_node is not None else ""
        day_text = _xml_text(date_node.find("Day")) if date_node is not None else ""
        if not year_text and date_node is not None:
            year_text = _xml_text(date_node.find("MedlineDate"))[:4]
        year_match = re.search(r"\d{4}", year_text)
        year = int(year_match.group()) if year_match else None
        pub_date = " ".join(part for part in (year_text, month_text, day_text) if part)
        doi = ""
        pmcid = ""
        for identifier in article_node.findall(".//PubmedData/ArticleIdList/ArticleId"):
            kind = identifier.attrib.get("IdType", "").lower()
            value = _xml_text(identifier)
            if kind == "doi" and not doi:
                doi = value
            elif kind == "pmc" and not pmcid:
                pmcid = value
        if not doi:
            for identifier in article.findall("ELocationID"):
                if identifier.attrib.get("EIdType", "").lower() == "doi":
                    doi = _xml_text(identifier)
                    if doi:
                        break
        record = {
            "source": "pubmed",
            "source_id": pmid,
            "pmid": pmid,
            "doi": doi or None,
            "pmcid": pmcid or None,
            "title": title,
            "abstract": abstract,
            "authors": authors,
            "journal": journal or None,
            "publication_date": pub_date or None,
            "year": year,
            "license": None,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "query_key": query_key,
        }
        record["classification"] = _classify(title, abstract)
        papers.append(record)
    return papers


@dataclass
class CrawlPage:
    papers: list[dict[str, Any]]
    cursor: dict[str, Any]
    total: int
    screened: int = 0
    source: str = ""


class PubMedConnector:
    source = "pubmed"
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    def __init__(self, transport: Transport | None = None, min_interval: float = 0.4):
        self.transport = transport or UrllibTransport()
        self.min_interval = min_interval
        self._last_request = 0.0

    def _get(self, endpoint: str, params: dict[str, Any]) -> HttpResponse:
        # Polite spacing between consecutive requests to the same public service.
        wait = self.min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        response = self.transport.get(
            f"{self.base}/{endpoint}",
            {**params, **_ncbi_identity(), "retmode": "json" if endpoint == "esearch.fcgi" else "xml"},
            {},
        )
        self._last_request = time.monotonic()
        if response.status != 200:
            raise RuntimeError(f"PubMed {endpoint} returned HTTP {response.status}")
        return response

    def fetch(self, query: str, *, cursor: dict[str, Any] | None = None, limit: int = 8, query_key: str | None = None) -> CrawlPage:
        cursor = dict(cursor or {})
        retmax = max(1, min(int(limit), 20))
        search = self._get(
            "esearch.fcgi",
            {
                "db": "pubmed", "term": query, "retstart": 0, "retmax": retmax,
                "sort": "pub_date", **({"mindate": cursor["mindate"], "maxdate": cursor["maxdate"], "datetype": "mdat"} if cursor.get("mindate") and cursor.get("maxdate") else {}),
            },
        )
        try:
            payload = json.loads(search.text)
            result = payload["esearchresult"]
            total = int(result.get("count", 0))
            ids = [str(value) for value in result.get("idlist", [])]
        except (ValueError, KeyError, TypeError) as exc:
            raise RuntimeError("PubMed returned an unexpected search payload") from exc
        if not ids or total == 0:
            return CrawlPage([], {"retstart": 0, "count": total}, total, 0, self.source)
        retstart = int(cursor.get("retstart", 0))
        if retstart < 0 or retstart >= total:
            retstart = 0
        # If cursor changed window, a new search may be required to get the right offset.
        if retstart:
            search = self._get(
                "esearch.fcgi",
                {"db": "pubmed", "term": query, "retstart": retstart, "retmax": retmax, "sort": "pub_date"},
            )
            payload = json.loads(search.text)
            result = payload["esearchresult"]
            ids = [str(value) for value in result.get("idlist", [])]
            total = int(result.get("count", total))
        fetch = self._get("efetch.fcgi", {"db": "pubmed", "id": ",".join(ids)})
        papers = parse_pubmed_xml(fetch.text, query_key=query_key)
        next_start = retstart + len(ids)
        if next_start >= total:
            next_start = 0
        return CrawlPage(
            papers=papers,
            cursor={"retstart": next_start, "count": total, "page_retstart": retstart, "page_size": len(ids)},
            total=total,
            screened=sum(1 for paper in papers if paper["classification"]["mechanistic_candidate"]),
            source=self.source,
        )


def _strip_markup(value: str | None) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    return _clean(value).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


class EuropePMCConnector:
    source = "europepmc"
    base = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def __init__(self, transport: Transport | None = None):
        self.transport = transport or UrllibTransport()

    def fetch(self, query: str, *, cursor: dict[str, Any] | None = None, limit: int = 8, query_key: str | None = None) -> CrawlPage:
        cursor = dict(cursor or {})
        page_size = max(1, min(int(limit), 25))
        cursor_mark = str(cursor.get("cursorMark", "*"))
        response = self.transport.get(
            self.base,
            {"query": query, "format": "json", "pageSize": page_size, "resultType": "core", "cursorMark": cursor_mark},
            {},
        )
        if response.status != 200:
            raise RuntimeError(f"Europe PMC returned HTTP {response.status}")
        payload = json.loads(response.text)
        results = payload.get("resultList", {}).get("result", [])
        papers: list[dict[str, Any]] = []
        for row in results:
            identifier = str(row.get("id") or row.get("pmid") or row.get("doi") or "").strip()
            title = _strip_markup(row.get("title"))
            if not identifier or not title:
                continue
            pmid = str(row.get("pmid") or "").strip() or None
            pmcid = str(row.get("pmcid") or "").strip() or None
            doi = str(row.get("doi") or "").strip() or None
            authors = [
                _clean(author.get("fullName") or f"{author.get('firstName', '')} {author.get('lastName', '')}")
                for author in (row.get("authorList", {}) or {}).get("author", [])
                if author
            ]
            year = int(row["pubYear"]) if str(row.get("pubYear", "")).isdigit() else None
            abstract = _strip_markup(row.get("abstractText"))
            record = {
                "source": "europepmc", "source_id": identifier, "pmid": pmid, "doi": doi, "pmcid": pmcid,
                "title": title, "abstract": abstract, "authors": authors,
                "journal": _clean(row.get("journalTitle") or row.get("bookOrReportDetails", {}).get("publisher")) or None,
                "publication_date": str(row.get("firstPublicationDate") or year or "") or None, "year": year,
                "license": row.get("license") or None,
                "url": f"https://europepmc.org/article/{row.get('source', 'MED')}/{identifier}",
                "query_key": query_key,
            }
            record["classification"] = _classify(title, abstract)
            papers.append(record)
        next_cursor = payload.get("nextCursorMark") or cursor_mark
        total = int(payload.get("hitCount", 0))
        if next_cursor == cursor_mark:
            next_cursor = "*"
        return CrawlPage(papers, {"cursorMark": next_cursor, "total": total}, total, sum(1 for p in papers if p["classification"]["mechanistic_candidate"]), self.source)


class CrossrefConnector:
    source = "crossref"
    base = "https://api.crossref.org/works"

    def __init__(self, transport: Transport | None = None):
        self.transport = transport or UrllibTransport()

    def fetch(self, query: str, *, cursor: dict[str, Any] | None = None, limit: int = 8, query_key: str | None = None) -> CrawlPage:
        cursor = dict(cursor or {})
        rows = max(1, min(int(limit), 20))
        email = os.environ.get("CROSSREF_MAILTO", "").strip()
        params = {"query.bibliographic": query, "rows": rows, "cursor": cursor.get("cursor", "*"), "filter": "type:journal-article"}
        if email:
            params["mailto"] = email
        response = self.transport.get(self.base, params, {})
        if response.status != 200:
            raise RuntimeError(f"Crossref returned HTTP {response.status}")
        message = json.loads(response.text).get("message", {})
        items = message.get("items", [])
        papers: list[dict[str, Any]] = []
        for row in items:
            doi = str(row.get("DOI") or "").strip()
            titles = row.get("title") or []
            title = _clean(titles[0] if titles else "")
            if not doi or not title:
                continue
            abstract = _strip_markup(row.get("abstract"))
            authors = []
            for author in row.get("author", []) or []:
                name = " ".join(part for part in (author.get("given", ""), author.get("family", "")) if part)
                if name:
                    authors.append(_clean(name))
            journal_values = row.get("container-title") or []
            date_parts = None
            for key in ("published", "published-print", "published-online", "issued", "created"):
                parts = (row.get(key) or {}).get("date-parts") or []
                if parts and parts[0] and parts[0][0]:
                    date_parts = parts[0]
                    break
            year = int(date_parts[0]) if date_parts else None
            pub_date = "-".join(str(v) for v in date_parts) if date_parts else None
            license_value = None
            licenses = row.get("license") or []
            if licenses:
                license_value = licenses[0].get("URL") or None
            record = {
                "source": "crossref", "source_id": doi, "pmid": None, "doi": doi, "pmcid": None,
                "title": title, "abstract": abstract, "authors": authors,
                "journal": _clean(journal_values[0] if journal_values else "") or None,
                "publication_date": pub_date, "year": year, "license": license_value,
                "url": f"https://doi.org/{doi}", "query_key": query_key,
            }
            record["classification"] = _classify(title, abstract)
            papers.append(record)
        next_cursor = message.get("next-cursor") or cursor.get("cursor", "*")
        total = int(message.get("total-results", 0))
        return CrawlPage(papers, {"cursor": next_cursor, "total": total}, total, sum(1 for p in papers if p["classification"]["mechanistic_candidate"]), self.source)


@dataclass(frozen=True)
class CrawlQuery:
    key: str
    source: str
    query: str
    limit: int = 8
    interval_seconds: int = 1800
    priority: int = 0


#: Deliberately small baseline queries. Queries target general, published mechanisms only.
DEFAULT_QUERIES: tuple[CrawlQuery, ...] = (
    CrawlQuery(
        key="p53_mdm2_feedback",
        source="pubmed",
        query='p53[Title/Abstract] AND MDM2[Title/Abstract] AND (feedback OR degradation OR inhibition) AND (human[Title/Abstract] OR mouse[Title/Abstract] OR mice[Title/Abstract])',
        limit=8,
        interval_seconds=1800,
        priority=10,
    ),
    CrawlQuery(
        key="p53_mdm2_europepmc",
        source="europepmc",
        query='(TITLE:"p53" OR ABSTRACT:"p53") AND (TITLE:"MDM2" OR ABSTRACT:"MDM2") AND (OPEN_ACCESS:Y) AND (SRC:MED OR SRC:PMC)',
        limit=8,
        interval_seconds=3600,
        priority=5,
    ),
)


def connector_for(source: str, transport: Transport | None = None):
    if source == "pubmed":
        return PubMedConnector(transport=transport)
    if source == "europepmc":
        return EuropePMCConnector(transport=transport)
    if source == "crossref":
        return CrossrefConnector(transport=transport)
    raise ValueError(f"unknown literature source {source!r}")


def run_crawl(
    store,
    query: CrawlQuery,
    connector,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Fetch one resumable page, store metadata, and enqueue extraction for material changes."""

    now = now or _now()
    previous = store.get_crawl_state(query.key)
    cursor = previous["cursor"] if previous else {}
    try:
        page = connector.fetch(query.query, cursor=cursor, limit=query.limit, query_key=query.key)
    except Exception as exc:  # cursor remains at the last completed page
        store.set_crawl_state(
            query.key, source=query.source, query=query.query, cursor=cursor,
            total_seen=previous["total_seen"] if previous else 0, last_status="error",
            last_error=str(exc)[:1000], next_run_at=_iso(now + timedelta(seconds=min(query.interval_seconds, 300))), now=_iso(now),
        )
        store.log_event("crawl.error", f"{query.key}: literature fetch failed", {"query_key": query.key, "error": str(exc)[:300]})
        raise
    created = updated = duplicate = 0
    new_papers = 0
    for record in page.papers:
        paper_id, was_created, changed = store.save_paper(record, now=_iso(now))
        if was_created:
            created += 1
        elif changed:
            updated += 1
        else:
            duplicate += 1
        if was_created or changed:
            new_papers += 1
            job_id, queued = store.enqueue(
                "extract_evidence", {"paper_id": paper_id}, dedupe_key=f"extract:{paper_id}:{record.get('content_hash', '')}" if record.get("content_hash") else f"extract:{paper_id}:v{store.get_paper(paper_id)['version']}",
                priority=query.priority, now=_iso(now),
            )
    total_seen = (previous["total_seen"] if previous else 0) + created
    store.set_crawl_state(
        query.key, source=query.source, query=query.query, cursor=page.cursor, total_seen=total_seen,
        last_status="ok", last_error=None, next_run_at=_iso(now + timedelta(seconds=query.interval_seconds)), now=_iso(now),
    )
    result = {
        "query_key": query.key, "source": query.source, "fetched": len(page.papers), "created": created,
        "updated": updated, "duplicates": duplicate, "mechanistic_candidates": page.screened,
        "total_available": page.total, "cursor": page.cursor,
    }
    store.log_event("crawl.completed", f"{query.key}: fetched {len(page.papers)}, new {created}", result)
    return result


__all__ = [
    "CrawlPage", "CrawlQuery", "CrossrefConnector", "DEFAULT_QUERIES", "EuropePMCConnector",
    "HttpResponse", "PubMedConnector", "UrllibTransport", "connector_for", "parse_pubmed_xml", "run_crawl",
]
