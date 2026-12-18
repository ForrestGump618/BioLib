from __future__ import annotations

import json
import sqlite3
from types import SimpleNamespace

import pytest

from biolib.authority.connectors import parse_gocam, parse_reactome_event, parse_rhea_text, parse_signor_tsv
from biolib.authority.reasoning import model_candidates
from biolib.knowledge.store import KnowledgeStore
from conftest import minimal_claim_dict
from biolib.evidence import Claim

CHECKS = {"proof_source_checked": True, "axioms_checked": True, "evidence_traceable": True, "scope_and_wording_checked": True}


def _candidate(store, evidence=None, pattern="unit"):
    return store.save_candidate({
        "pattern_id": pattern, "statement": "Conditional unit fixture", "formal_statement": "True", "result_kind": "illustrative_formalization",
        "proof_status": "Conditional", "empirical_status": "Untested", "proof_source": "theorem fixture : True := by trivial",
        "lean_theorem": "fixture", "lean_axioms": ["propext"], "evidence": evidence or [], "assumptions": ["fixture only"], "scores": {}, "ir": {}, "notes": [],
    })[0]


def test_source_theorem_change_invalidates_itself_dependants_and_candidates(store):
    base = {"lean_name": "BioLib.derived.A", "module": "fixture", "statement": "A", "proof_source": "v1", "origin": "derived", "dependencies": [], "axioms": ["propext"]}
    store.upsert_theorem(base, verified=True)
    final = {**base, "lean_name": "BioLib.derived.B", "statement": "B", "proof_source": "derived from A", "dependencies": ["BioLib.derived.A"]}
    store.upsert_theorem(final, verified=True)
    cid2, _ = store.save_candidate({
        "pattern_id": "authority_fixture", "statement": "Candidate depending on derived B", "formal_statement": "True",
        "result_kind": "illustrative_formalization", "proof_status": "Conditional", "empirical_status": "Untested",
        "proof_source": "theorem fixture : True := by trivial", "lean_theorem": "fixture", "lean_axioms": ["propext"],
        "evidence": [], "assumptions": ["fixture only"], "scores": {}, "ir": {}, "notes": [],
    }, theorem_dependencies=[("BioLib.derived.B", "proof_step")])
    assert store.review_candidate(cid2, visibility="public", note="fixture review", reviewer="tester", checks=CHECKS)
    store.upsert_knowledge_item({"id": "AX-PRED-" + cid2, "layer": "biological_predictions", "name": "fixture", "statement": "fixture", "status": "approved_candidate"})
    assert store.get_theorem("BioLib.derived.A")["kernel_verified"] and store.get_theorem("BioLib.derived.B")["kernel_verified"]
    store.upsert_theorem({**base, "proof_source": "v2 changed proof"}, verified=False)
    assert not store.get_theorem("BioLib.derived.A")["kernel_verified"]
    assert not store.get_theorem("BioLib.derived.B")["kernel_verified"], "transitive dependent must be invalidated"
    reviewed = store.get_candidate(cid2)
    assert reviewed["visibility"] == "private" and reviewed["review_status"] == "needs_recheck"
    with store.connect() as con:
        assert con.execute("SELECT 1 FROM knowledge_items WHERE id=?", ("AX-PRED-" + cid2,)).fetchone() is None


def test_claim_retraction_and_revision_hide_prediction_and_mark_dependents(store):
    claim = Claim.model_validate(minimal_claim_dict(claim_id="CLM-9101", review_status="reviewed"))
    store.save_claim(claim, visibility="public", origin="curated_public")
    cid = _candidate(store, evidence=["CLM-9101"])
    assert store.review_candidate(cid, visibility="public", note="fixture review", reviewer="tester", checks=CHECKS)
    store.upsert_knowledge_item({"id": "AX-PRED-" + cid, "layer": "biological_predictions", "name": "fixture", "statement": "fixture", "status": "approved_candidate"})
    invalidated = store.retract_claim("CLM-9101", reason="fixture retraction after source audit")
    assert invalidated == [cid]
    assert store.load_claims() == []
    assert store.get_candidate(cid)["visibility"] == "private" and store.get_candidate(cid)["review_status"] == "needs_recheck"
    with store.connect() as con:
        assert con.execute("SELECT 1 FROM knowledge_items WHERE id=?", ("AX-PRED-" + cid,)).fetchone() is None
        assert con.execute("SELECT status FROM claim_lifecycle WHERE claim_id=?", ("CLM-9101",)).fetchone()[0] == "retracted"
    revised = claim.model_copy(update={"measurement": "revised measurement", "limitations": ["abstract only", "revised"]})
    store.revise_claim(revised, reason="fixture correction")
    assert [item.claim_id for item in store.load_claims(public_only=True)] == ["CLM-9101"]
    assert store.get_candidate(cid)["visibility"] == "private"


def test_public_review_fails_closed_without_reviewer_and_all_checks(store):
    cid = _candidate(store)
    with pytest.raises(ValueError, match="reviewer"):
        store.review_candidate(cid, visibility="public")
    with pytest.raises(ValueError, match="mandatory checks"):
        store.review_candidate(cid, visibility="public", note="note", reviewer="curator", checks={**CHECKS, "scope_and_wording_checked": False})
    assert store.get_candidate(cid)["visibility"] == "private"
    assert store.review_candidate(cid, visibility="public", note="specific scope checked", reviewer="curator", checks=CHECKS)
    assert store.get_candidate_review(cid)["reviewer"] == "curator"
    assert store.review_candidate(cid, visibility="private", note="withdrawn after audit")
    assert store.get_candidate(cid)["visibility"] == "private"


def test_authority_batch_idempotent_version_update_and_full_provenance(store):
    record = {"id": "rhea:10000", "source": "rhea", "source_record_id": "10000", "source_version": "143", "record_type": "reaction", "name": "fixture", "species": None, "evidence_type": "database_curated_reaction", "license_name": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/", "source_url": "https://example.invalid/rhea/10000", "original_literature": [], "retrieved_at": "2026-12-18T08:00:00+00:00", "payload_hash": "hash-a", "payload": {"equation": "CHEBI:1 = CHEBI:2"}, "normalized": {"rhea_id": "RHEA:10000", "equation": "CHEBI:1 = CHEBI:2", "definition": "fixture", "reactants": [{"cofactor": 1, "chebi": "CHEBI:1"}], "products": [{"cofactor": 1, "chebi": "CHEBI:2"}]}}
    batch = SimpleNamespace(source="rhea", version="143", records=[record], source_urls=["u"], license_name="CC BY 4.0", license_url="l", retrieved_at="2026-12-18T08:00:00+00:00", notes="fixture")
    first = store.save_authority_batch(batch)
    second = store.save_authority_batch(batch)
    assert first["created"] == 1 and first["status"] == "completed"
    assert second["created"] == 0 and second["unchanged"] == 1 and second["status"] == "unchanged"
    stored = store.get_authority_record("rhea:10000")
    assert stored["source_version"] == "143" and stored["license_name"] == "CC BY 4.0" and stored["source_url"] == record["source_url"]
    changed = {**record, "source_version": "144", "payload_hash": "hash-b", "name": "fixture updated"}
    batch.records = [changed]; batch.version = "144"
    third = store.save_authority_batch(batch)
    assert third["updated"] == 1 and third["created"] == 0 and store.get_authority_record("rhea:10000")["name"] == "fixture updated"
    assert store.authority_counts()["by_source"]["rhea"] == 1
    cid = _candidate(store, evidence=["rhea:10000"])
    assert store.review_candidate(cid, visibility="public", note="fixture review", reviewer="tester", checks=CHECKS)
    store.upsert_knowledge_item({"id": "AX-PRED-" + cid, "layer": "biological_predictions", "name": "fixture", "statement": "fixture", "status": "approved_illustrative_formalization"})
    revised = {**changed, "source_version": "145", "payload_hash": "hash-c", "name": "fixture revised"}
    batch.records = [revised]; batch.version = "145"
    fourth = store.save_authority_batch(batch)
    assert fourth["updated"] == 1
    stale = store.get_candidate(cid)
    assert stale["visibility"] == "private" and stale["review_status"] == "needs_recheck"
    with store.connect() as con:
        assert con.execute("SELECT 1 FROM knowledge_items WHERE id=?", ("AX-PRED-" + cid,)).fetchone() is None


def test_deterministic_parsers_cover_all_four_authoritative_schemas():
    reactome = parse_reactome_event({"stId": "R-HSA-X", "displayName": "Cell <b>cycle</b>", "schemaClass": "Pathway", "speciesName": "Homo sapiens", "summation": [{"text": "As shown (PMID:12345678)."}], "literatureReference": [{"pubMedIdentifier": 87654321}], "hasEvent": [{"stId": "R-HSA-Y", "displayName": "child", "schemaClass": "Reaction"}]}, "98")
    assert reactome["id"] == "reactome:R-HSA-X" and reactome["normalized"]["name"] == "Cell cycle"
    assert set(reactome["original_literature"]) == {"PMID:12345678", "PMID:87654321"}
    header = "\t".join(["ENTITYA","TYPEA","IDA","DATABASEA","ENTITYB","TYPEB","IDB","DATABASEB","EFFECT","MECHANISM","RESIDUE","SEQUENCE","TAX_ID","CELL_DATA","TISSUE_DATA","MODULATOR_COMPLEX","TARGET_COMPLEX","MODIFICATIONA","MODASEQ","MODIFICATIONB","MODBSEQ","PMID","DIRECT","NOTES","ANNOTATOR","SENTENCE","SIGNOR_ID","SCORE"])
    row = ["A","protein","P1","UNIPROT","B","protein","P2","UNIPROT","down-regulates activity","inhibition","","","9606","","","","","","","","","12345678","t","","curator","A inhibits B in human cells.","SIGNOR-1","0.9"]
    signor = parse_signor_tsv(header + "\n" + "\t".join(row), "Oct2026")[0]
    assert signor["normalized"]["relation"] == "inhibits" and signor["original_literature"] == ["PMID:12345678"]
    assert signor["normalized"]["tax_id"] == "9606" and signor["license_name"] == "CC BY 4.0"
    gocam_payload = {"id": "gomodel:test", "title": "fixture", "taxon": "NCBITaxon:9606", "activities": [{"id": "a1", "enabled_by": {"term": "UniProtKB:P1", "members": []}, "molecular_function": {"term": "GO:1"}, "causal_associations": [{"predicate": "RO:0002629", "downstream_activity": "a2", "evidence": [{"reference": "PMID:12345678"}]}]}, {"id": "a2", "enabled_by": {"term": "UniProtKB:P2", "members": []}, "molecular_function": {"term": "GO:2"}}]}
    gc = parse_gocam(gocam_payload, "retrieve-fixture")
    assert gc["normalized"]["causal_edges"][0]["predicate"] == "RO:0002629" and gc["original_literature"] == ["PMID:12345678"]
    rhea = parse_rhea_text("ENTRY       RHEA:10000\nDEFINITION  pentanamide + H2O = pentanoate + NH4(+)\nEQUATION    CHEBI:16459 + CHEBI:15377 = CHEBI:31011 + CHEBI:28938\nENZYME      3.5.1.50\n///\n", "143")[0]
    assert len(rhea["normalized"]["reactants"]) == 2 and rhea["normalized"]["products"][0]["chebi"] == "CHEBI:31011"
    assert rhea["license_name"] == "CC BY 4.0"
    # All three independent reasoning domains can be instantiated from parsed authority records.
    reactome_dyn = parse_reactome_event({"stId": "R-HSA-1640170", "displayName": "Cell Cycle", "schemaClass": "Pathway", "speciesName": "Homo sapiens"}, "98")
    models = model_candidates([rhea, signor, gc, reactome_dyn])
    assert {"signal_transduction", "metabolism", "dynamics"} <= {item.domain for item in models}
    assert all("BioLib.PhaseIII" in item.source for item in models)
    assert all(not item.statement.startswith("Conditional model consequence") for item in models)
    signal = next(item for item in models if item.domain == "signal_transduction" and "SIGNOR" in item.title)
    assert "A" in signal.statement and "B" in signal.statement and ("活性" in signal.statement or "功能" in signal.statement)
