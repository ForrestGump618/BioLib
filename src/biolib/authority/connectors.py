"""Deterministic imports from official open biological databases.

No LLM and no PubMed abstract guessing are used here. Every record names its database,
original identifier, database release, curator evidence type, literature identifiers when
supplied by the database, source URL and licence. Unknown conditions stay ``None``.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import html
import io
import json
import re
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from ..knowledge.crawler import Transport, UrllibTransport

REACTOME_VERSION_URL = "https://reactome.org/ContentService/data/database/version"
REACTOME_QUERY_URL = "https://reactome.org/ContentService/data/query/{stable_id}"
REACTOME_LICENSE = ("CC BY 4.0", "https://reactome.org/license")
GOCAM_VERSION = "2026-12-18"  # GO API does not expose a single release stamp per model; retrieve date is explicit.
GOCAM_LICENSE = ("CC BY 4.0", "https://geneontology.org/docs/go-citation-policy/")
SIGNOR_RELEASE = "Oct2026"
SIGNOR_URL = "https://signor.uniroma2.it/getData.php?organism=9606&id={identifier}"
SIGNOR_LICENSE = ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")
RHEA_RELEASE_URL = "https://ftp.expasy.org/databases/rhea/rhea-release.properties"
RHEA_TEXT_URL = "https://ftp.expasy.org/databases/rhea/txt/rhea-reactions.txt.gz"
RHEA_LICENSE = ("CC BY 4.0", "https://ftp.expasy.org/databases/rhea/LICENSE.txt")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hash(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _clean_html(value: Any) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()


def _pms(value: Any) -> list[str]:
    found = sorted(set(re.findall(r"(?:PMID[:\s]*|pubmed[^0-9]*?)(\d{5,9})", str(value or ""), re.IGNORECASE)))
    return ["PMID:" + item for item in found]


@dataclass
class AuthorityBatch:
    source: str
    version: str
    source_urls: list[str]
    license_name: str
    license_url: str
    records: list[dict[str, Any]] = field(default_factory=list)
    retrieved_at: str = field(default_factory=_now)
    notes: str = ""


def _record(source: str, source_record_id: str, version: str, record_type: str, name: str, payload: dict[str, Any], normalized: dict[str, Any], literature: Optional[list[str]] = None, species: Optional[str] = None, evidence_type: str = "database_curated", license_name: str = "", license_url: str = "", source_url: str = "") -> dict[str, Any]:
    base = {"source": source, "source_record_id": source_record_id, "source_version": version, "record_type": record_type, "name": name, "species": species, "evidence_type": evidence_type, "license_name": license_name, "license_url": license_url, "source_url": source_url, "original_literature": literature or [], "retrieved_at": _now(), "payload": payload, "normalized": normalized}
    return {**base, "id": f"{source}:{source_record_id}", "payload_hash": _hash({"payload": payload, "normalized": normalized})}


def parse_reactome_event(payload: dict[str, Any], version: str) -> dict[str, Any]:
    stable = payload.get("stId") or str(payload.get("dbId"))
    if not stable:
        raise ValueError("Reactome payload has no stable identifier")
    literature = []
    for item in payload.get("literatureReference") or []:
        if item.get("pubMedIdentifier"):
            literature.append("PMID:" + str(item["pubMedIdentifier"]))
        elif item.get("dbId"):
            literature.append("REACTOME_LITERATURE:" + str(item["dbId"]))
    for summation in payload.get("summation") or []:
        literature.extend(_pms(summation.get("text") or ""))
    literature = sorted(set(literature))
    events = [{"stable_id": child.get("stId"), "name": _clean_html(child.get("displayName") or child.get("name")), "schema_class": child.get("schemaClass")} for child in (payload.get("hasEvent") or []) if child.get("stId")]
    summation = next((_clean_html(item.get("text")) for item in (payload.get("summation") or []) if item.get("text")), "")
    normalized = {
        "stable_id": stable, "name": _clean_html(payload.get("displayName") or payload.get("name")), "schema_class": payload.get("schemaClass"),
        "species": payload.get("speciesName"), "summation": summation[:4000], "compartment": [_clean_html(c.get("displayName") or c.get("name")) for c in (payload.get("compartment") or []) if isinstance(c, dict)],
        "go_biological_process": [_clean_html(g.get("displayName") or g.get("name")) for g in (payload.get("goBiologicalProcess") or []) if isinstance(g, dict)],
        "child_events": events, "literature": literature, "review_status": payload.get("reviewStatus"), "release_date": payload.get("releaseDate"),
    }
    return _record("reactome", stable, version, "pathway", normalized["name"], payload, normalized, literature, payload.get("speciesName"), "database_curated_pathway", REACTOME_LICENSE[0], REACTOME_LICENSE[1], REACTOME_QUERY_URL.format(stable_id=stable))


def fetch_reactome(stable_ids: list[str], transport: Optional[Transport] = None) -> AuthorityBatch:
    transport = transport or UrllibTransport()
    response = transport.get(REACTOME_VERSION_URL, {}, {})
    if response.status != 200 or not response.text.strip():
        raise RuntimeError("Reactome database version endpoint failed")
    version = response.text.strip().splitlines()[0]
    records = []
    urls = [REACTOME_VERSION_URL]
    for stable_id in stable_ids:
        url = REACTOME_QUERY_URL.format(stable_id=stable_id)
        urls.append(url)
        payload = transport.get(url, {}, {})
        if payload.status != 200:
            raise RuntimeError(f"Reactome {stable_id} returned HTTP {payload.status}")
        records.append(parse_reactome_event(json.loads(payload.text), version))
    notes = "Curated pathway bootstrap subset; child hierarchy retained, not full proteome."
    if len(records) > 1:
        network = _record("reactome", "curated-bootstrap-" + "-".join(stable_ids), version, "pathway_batch", "Reactome curated pathway bootstrap", {"stable_ids": stable_ids}, {"stable_ids": stable_ids, "record_count": len(records)}, [], "Homo sapiens", "database_curated_pathway_selection", REACTOME_LICENSE[0], REACTOME_LICENSE[1], REACTOME_VERSION_URL)
        records.append(network)
    return AuthorityBatch("reactome", version, urls, *REACTOME_LICENSE, records=records, notes=notes)


_SIGNOR_FIELDS = ["ENTITYA", "TYPEA", "IDA", "DATABASEA", "ENTITYB", "TYPEB", "IDB", "DATABASEB", "EFFECT", "MECHANISM", "RESIDUE", "SEQUENCE", "TAX_ID", "CELL_DATA", "TISSUE_DATA", "MODULATOR_COMPLEX", "TARGET_COMPLEX", "MODIFICATIONA", "MODASEQ", "MODIFICATIONB", "MODBSEQ", "PMID", "DIRECT", "NOTES", "ANNOTATOR", "SENTENCE", "SIGNOR_ID", "SCORE"]


def parse_signor_tsv(text: str, version: str = SIGNOR_RELEASE) -> list[dict[str, Any]]:
    records = []
    reader = csv.reader(io.StringIO(text), delimiter="\t", quotechar='"')
    seen = set()
    for row in reader:
        if not row or row[0] == "ENTITYA" or len(row) < 27:
            continue
        row = (row + [""] * len(_SIGNOR_FIELDS))[:len(_SIGNOR_FIELDS)]
        data = dict(zip(_SIGNOR_FIELDS, [cell.strip() for cell in row]))
        signor_id = data["SIGNOR_ID"]
        if not signor_id or signor_id in seen:
            continue
        seen.add(signor_id)
        effect = data["EFFECT"].lower()
        relation = "activates" if effect.startswith("up-regulates") else ("inhibits" if effect.startswith("down-regulates") else "modulates")
        normalized = {
            "signor_id": signor_id, "source_entity": {"name": data["ENTITYA"], "type": data["TYPEA"], "identifier": data["IDA"], "database": data["DATABASEA"]},
            "target_entity": {"name": data["ENTITYB"], "type": data["TYPEB"], "identifier": data["IDB"], "database": data["DATABASEB"]},
            "relation": relation, "effect": data["EFFECT"], "mechanism": data["MECHANISM"] or None, "residue": data["RESIDUE"] or None,
            "tax_id": data["TAX_ID"] or None, "cell_data": data["CELL_DATA"] or None, "tissue_data": data["TISSUE_DATA"] or None,
            "pmid": data["PMID"] or None, "direct": data["DIRECT"], "score": float(data["SCORE"]) if data["SCORE"] else None,
            "sentence": data["SENTENCE"] or None, "notes": data["NOTES"] or None,
        }
        literature = ["PMID:" + data["PMID"]] if data["PMID"] else []
        records.append(_record("signor", signor_id, version, "causal_relation", f"{data['ENTITYA']} {data['EFFECT']} {data['ENTITYB']}", {"row": data}, normalized, literature, "Homo sapiens" if data["TAX_ID"] == "9606" else None, "database_curated_causal_relation", SIGNOR_LICENSE[0], SIGNOR_LICENSE[1], f"https://signor.uniroma2.it/relation_result.php?id={signor_id}"))
    return records


def fetch_signor(identifier: str = "P04637", transport: Optional[Transport] = None) -> AuthorityBatch:
    transport = transport or UrllibTransport()
    url = SIGNOR_URL.format(identifier=identifier)
    response = transport.get(url, {}, {})
    if response.status != 200:
        raise RuntimeError(f"SIGNOR returned HTTP {response.status}")
    records = sorted(parse_signor_tsv(response.text, "pending"), key=lambda r: r["id"])
    for row in records:
        row["source_version"] = "content-" + row["payload_hash"][:16]
    version = "content-" + _hash([(r["id"],r["payload_hash"]) for r in records])[:16]
    notes = f"Human causal interactions returned by official getData for UniProt {identifier}; original effect vocabulary retained."
    if len(records) > 1:
        records.append(_record("signor", "subset-" + identifier, version, "causal_subset", f"SIGNOR human causal neighbours of {identifier}", {"identifier": identifier}, {"identifier": identifier, "record_count": len(records)}, [], "Homo sapiens", "database_curated_causal_selection", SIGNOR_LICENSE[0], SIGNOR_LICENSE[1], url))
    return AuthorityBatch("signor", version, [url], *SIGNOR_LICENSE, records=records, notes=notes)


def _evidence_refs(obj: Any) -> list[str]:
    refs: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "reference" and isinstance(value, str) and value:
                refs.append(value if value.startswith("PMID:") else ("PMID:" + value.removeprefix("PMID:")))
            else:
                refs.extend(_evidence_refs(value))
    elif isinstance(obj, list):
        for item in obj:
            refs.extend(_evidence_refs(item))
    return refs


def parse_gocam(payload: dict[str, Any], version: str = GOCAM_VERSION) -> dict[str, Any]:
    raw_id = str(payload.get("id") or "gomodel:unknown")
    model_id = raw_id.removeprefix("gomodel:")
    activities = []
    edges = []
    labels = {obj.get("id"): obj.get("label") for obj in payload.get("objects") or [] if isinstance(obj, dict) and obj.get("id") and obj.get("label")}
    for activity in payload.get("activities") or []:
        enabled = activity.get("enabled_by") or {}
        function = activity.get("molecular_function") or {}
        part = activity.get("part_of") or {}
        occurs = activity.get("occurs_in") or {}
        causes = []
        for causal in activity.get("causal_associations") or []:
            target_activity = next((candidate for candidate in payload.get("activities") or [] if candidate.get("id") == causal.get("downstream_activity")), {})
            target_enabled = target_activity.get("enabled_by") or {}
            target_function = target_activity.get("molecular_function") or {}
            edge = {"source": activity.get("id"), "target": causal.get("downstream_activity"), "predicate": causal.get("predicate"), "source_label": labels.get(enabled.get("term"), enabled.get("term")), "target_label": labels.get(target_enabled.get("term"), target_enabled.get("term")), "target_function_label": labels.get(target_function.get("term"), target_function.get("term")), "evidence_refs": _evidence_refs(causal.get("evidence") or [])}
            causes.append(edge)
            edges.append(edge)
        activities.append({
            "id": activity.get("id"), "enabled_by_term": enabled.get("term"), "enabled_by_members": enabled.get("members") or [],
            "molecular_function": function.get("term"), "part_of": part.get("term"), "occurs_in": occurs.get("term"),
            "enabled_by_label": labels.get(enabled.get("term"), enabled.get("term")),
            "molecular_function_label": labels.get(function.get("term"), function.get("term")),
            "part_of_label": labels.get(part.get("term"), part.get("term")),
            "evidence_refs": _evidence_refs(activity), "causal_associations": causes,
        })
    refs = sorted(set(_evidence_refs(payload)))
    taxon = payload.get("taxon")
    species = {"NCBITaxon:9606": "Homo sapiens", "NCBITaxon:10090": "Mus musculus"}.get(taxon, taxon)
    title = payload.get("title") or model_id
    normalized = {"model_id": model_id, "title": title, "taxon": taxon, "activities": activities, "causal_edges": edges, "evidence_refs": refs}
    return _record("go_cam", model_id, version, "causal_model", title, payload, normalized, refs, species, "database_curated_causal_model", GOCAM_LICENSE[0], GOCAM_LICENSE[1], f"https://api.geneontology.org/api/gocam-model/{model_id}")


def fetch_gocam(model_ids: list[str], transport: Optional[Transport] = None) -> AuthorityBatch:
    transport = transport or UrllibTransport()
    if not model_ids:
        raise ValueError("at least one GO-CAM model id is required")
    records = []
    urls = []
    for raw in model_ids:
        model_id = raw.removeprefix("gomodel:")
        url = f"https://api.geneontology.org/api/gocam-model/{model_id}"
        urls.append(url)
        response = transport.get(url, {}, {})
        if response.status != 200:
            raise RuntimeError(f"GO-CAM {model_id} returned HTTP {response.status}")
        payload = json.loads(response.text)
        records.append(parse_gocam(payload, "content-" + _hash(payload)[:16]))
    version = "content-" + _hash([r["payload_hash"] for r in records])[:16] if len(records) > 1 else records[0]["source_version"]
    if len(records) > 1:
        records.append(_record("go_cam", "subset-" + "-".join(m.removeprefix("gomodel:") for m in model_ids), version, "causal_model_subset", "GO-CAM curated model selection", {"model_ids": model_ids}, {"model_ids": model_ids, "record_count": len(records)}, [], None, "database_curated_gocam_selection", GOCAM_LICENSE[0], GOCAM_LICENSE[1], urls[0]))
    return AuthorityBatch("go_cam", version, urls, *GOCAM_LICENSE, records=records, notes="GO API model serialization; version is a content fingerprint.")


def parse_rhea_text(text: str, version: str = "143") -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    entry: dict[str, list[str]] = {}
    for line in text.splitlines() + ["///"]:
        if line.strip() == "///":
            if entry.get("ENTRY"):
                rid = entry["ENTRY"][0].strip().removeprefix("RHEA:")
                definition = " ".join(entry.get("DEFINITION", []))
                equation = " ".join(entry.get("EQUATION", []))
                enzyme = entry.get("ENZYME", [])
                def parse_side(side: str) -> list[dict[str, Any]]:
                    out = []
                    for part in [x.strip() for x in side.split("+") if x.strip()]:
                        match = re.match(r"^(?:(\d+)\s+)?(CHEBI:\d+)$", part)
                        if match:
                            out.append({"cofactor": int(match.group(1) or 1), "chebi": match.group(2)})
                    return out
                sides = re.split(r"\s*(?:<=>|=>|=)\s*", equation)
                reactants = parse_side(sides[0]) if sides else []
                products = parse_side(sides[1]) if len(sides) > 1 else []
                normalized = {"rhea_id": "RHEA:" + rid, "definition": definition, "equation": equation, "reactants": reactants, "products": products, "ec": enzyme, "direction": "bidirectional" if "<=>" in definition else "directed" if "=>" in definition else "unspecified"}
                payload = {"entry": entry}
                records.append(_record("rhea", rid, version, "reaction", definition, payload, normalized, [], None, "database_curated_reaction", RHEA_LICENSE[0], RHEA_LICENSE[1], f"https://www.rhea-db.org/rhea/{rid}"))
            entry = {}
        elif line.startswith(("ENTRY", "DEFINITION", "EQUATION", "ENZYME")):
            key = line.split(None, 1)[0]
            entry.setdefault(key, []).append(line[len(key):].strip())
    return records


def _default_bytes(url: str, timeout: float = 45.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "BioLib/0.1 authoritative-database-importer"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(64 * 1024 * 1024)


def check_rhea_parents(records: list[dict[str, Any]], fetch_bytes=None) -> int:
    """Compare the archive with master equations, without inferring directional IDs."""
    import subprocess
    url = "https://www.rhea-db.org/rhea?query=&columns=rhea-id,equation,chebi-id,ec&format=tsv&limit=40"
    raw = fetch_bytes(url) if fetch_bytes else subprocess.run(
        ["curl", "-fsSL", "--max-time", "35", url], capture_output=True, check=True, timeout=40,
    ).stdout
    expected = {r["normalized"]["rhea_id"]: r["normalized"] for r in records
                if r["record_type"] == "reaction" and " = " in r["normalized"]["definition"]}
    if not expected:
        raise ValueError("no master reactions")
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t")
    found = set()
    for row in rows:
        key = row["Reaction identifier"]
        if key not in expected:
            continue
        entry = expected[key]
        if (entry["definition"] != row["Equation"]
                or set(re.findall(r"CHEBI:\d+", entry["equation"])) != set(row["ChEBI identifier"].split(";"))):
            raise ValueError("Rhea master changed: " + key)
        found.add(key)
    if found != expected.keys():
        raise ValueError("incomplete Rhea master coverage")
    return len(found)


def fetch_rhea(limit: int = 40, fetch_bytes=_default_bytes) -> AuthorityBatch:
    properties = fetch_bytes(RHEA_RELEASE_URL).decode("utf-8", "replace")
    number = re.search(r"rhea\.release\.number\s*=\s*(\S+)", properties)
    date = re.search(r"rhea\.release\.date\s*=\s*(\S+)", properties)
    version = number.group(1) if number else "unknown"
    raw = gzip.decompress(fetch_bytes(RHEA_TEXT_URL)).decode("utf-8", "replace")
    all_records = parse_rhea_text(raw, version)
    # Deterministic official-record slice; the complete release checksum is kept in notes.
    records = all_records[: max(1, int(limit))]
    if records:
        records.append(_record("rhea", f"slice-limit-{limit}", version, "reaction_slice", f"Rhea release {version} deterministic slice", {"release_date": date.group(1) if date else None}, {"limit": int(limit), "release_date": date.group(1) if date else None, "full_release_record_count": len(all_records), "sha256_full_txt": hashlib.sha256(raw.encode()).hexdigest()}, [], None, "database_curated_reaction_slice", RHEA_LICENSE[0], RHEA_LICENSE[1], RHEA_TEXT_URL))
    return AuthorityBatch("rhea", version, [RHEA_RELEASE_URL, RHEA_TEXT_URL], *RHEA_LICENSE, records=records, notes=f"First {limit} of {len(all_records)} release records; deterministic curated slice, not the whole archive.")

__all__ = ["AuthorityBatch", "fetch_gocam", "fetch_reactome", "fetch_rhea", "fetch_signor", "parse_gocam", "parse_reactome_event", "parse_rhea_text", "parse_signor_tsv"]
