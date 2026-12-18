from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from biolib.cases import case_ids, load_case, load_registry
from biolib.evidence import BridgeAssumption, Claim, Context, EvidenceStore, context_mismatches, contexts_compatible
from conftest import ROOT, minimal_claim_dict


def test_pending_verification_requires_explicit_limitations():
    with pytest.raises(ValidationError):
        Claim.model_validate(minimal_claim_dict(limitations=[]))


def test_experimental_claim_requires_identifier():
    with pytest.raises(ValidationError):
        Claim.model_validate(minimal_claim_dict(pmid=None, doi=None))


def test_claim_id_namespaces_and_identifier_validation():
    claim = Claim.model_validate(minimal_claim_dict(claim_id="EXT-0123456789ab"))
    assert claim.claim_id.startswith("EXT-")
    with pytest.raises(ValidationError):
        Claim.model_validate(minimal_claim_dict(claim_id="BAD-1"))
    with pytest.raises(ValidationError):
        Claim.model_validate(minimal_claim_dict(doi="not-a-doi"))


def test_context_mismatch_requires_both_sides_to_state_a_value():
    human = Context(species="Homo sapiens", tissue="liver")
    human_open = Context(species="Homo sapiens")
    mouse = Context(species="Mus musculus", tissue="liver")
    assert context_mismatches(human, human_open) == []
    assert not contexts_compatible(human, human_open)
    assert [m.field for m in context_mismatches(human, mouse)] == ["species"]


CONTEXT = {"tissue": "liver", "cell_type": "hepatocyte", "cell_state": "basal", "disease": "none", "experimental_model": "cell culture", "time_window": "24h"}


def test_exact_pending_bridge_is_not_used_and_reviewed_bridge_is():
    first = Claim.model_validate(minimal_claim_dict(claim_id="CLM-9001", species="Homo sapiens", **CONTEXT))
    second = Claim.model_validate(minimal_claim_dict(claim_id="CLM-9002", species="Mus musculus", pmid="22345678", **CONTEXT))
    payload = {
        "bridge_id": "BRG-9001",
        "source_context": {"species": "Homo sapiens", **CONTEXT},
        "target_context": {"species": "Mus musculus", **CONTEXT},
        "statement": "test-only translation assumption",
        "justification": "unit-test fixture",
        "supporting_claims": ["CLM-9001", "CLM-9002"],
        "review_status": "pending_review",
        "limitations": ["test fixture only"],
    }
    pending = EvidenceStore([first, second], [BridgeAssumption.model_validate(payload)])
    assert not pending.combine(first, second).allowed
    payload["review_status"] = "reviewed"
    reviewed = EvidenceStore([first, second], [BridgeAssumption.model_validate(payload)])
    combo = reviewed.combine(second, first)
    assert combo.allowed and combo.bridges == ["BRG-9001"]
    payload["review_status"] = "pending_review"


def test_bridge_does_not_cover_unmentioned_tissue_mismatch():
    first = Claim.model_validate(minimal_claim_dict(claim_id="CLM-9001", species="Homo sapiens", **CONTEXT))
    second = Claim.model_validate(minimal_claim_dict(claim_id="CLM-9002", species="Mus musculus", pmid="22345678", **{**CONTEXT, "tissue": "brain"}))
    bridge = BridgeAssumption.model_validate({
        "bridge_id": "BRG-9001", "source_context": {"species": "Homo sapiens", **CONTEXT},
        "target_context": {"species": "Mus musculus", **CONTEXT}, "statement": "species only",
        "justification": "fixture", "supporting_claims": ["CLM-9001", "CLM-9002"],
        "review_status": "reviewed", "limitations": ["does not license tissue substitution"],
    })
    store = EvidenceStore([first, second], [bridge])
    assert not store.combine(first, second).allowed
    assert {m.field for m in store.combine(first, second).mismatches} == {"species", "tissue"}


def test_duplicate_claim_and_bridge_ids_are_rejected():
    claim = Claim.model_validate(minimal_claim_dict())
    with pytest.raises(ValueError, match="duplicate claim_id"):
        EvidenceStore([claim, claim], [])


def test_public_evidence_loads_without_errors_and_keeps_all_claims_pending():
    store = EvidenceStore.from_dir(ROOT / "evidence")
    assert len(store.claims) == 19
    assert len(store.bridges) == 4
    assert not [i for i in store.validate() if i.severity == "error"]
    assert all(claim.review_status.value == "pending_verification" for claim in store.claims)
    assert all(claim.limitations for claim in store.claims)
    assert all(claim.doi or claim.pmid for claim in store.claims)
    assert sum(claim.review_status.value == "reviewed" for claim in store.claims) == 0
    assert sum(bridge.review_status.value == "reviewed" for bridge in store.bridges) == 3
    pending = [bridge for bridge in store.bridges if bridge.review_status.value == "pending_review"]
    assert len(pending) == 1 and len(pending[0].limitations) >= 1


def test_cases_are_data_driven_and_pending_species_bridge_blocks_real_pair():
    registry = load_registry(ROOT / "evidence")
    assert set(registry) == {"p53-mdm2", "p53-mouse", "p53-cross-context"}
    human_case, human_store = load_case("p53-mdm2", ROOT / "evidence")
    assert human_case.claim_files == ("p53_human.json",)
    assert len(human_store.claims) == 10
    mouse_case, mouse_store = load_case("p53-mouse", ROOT / "evidence")
    assert len(mouse_store.claims) == 9
    cross_case, cross_store = load_case("p53-cross-context", ROOT / "evidence")
    assert len(cross_store.claims) == 19 and len(cross_store.bridges) == 4
    human = cross_store.claim("CLM-0008")
    mouse = cross_store.claim("CLM-0014")
    combo = cross_store.combine(human, mouse)
    assert not combo.allowed and combo.bridges == []
    assert mouse.species == "Mus musculus" and human.species == "Homo sapiens"
    assert "p53-cross-context" in case_ids(ROOT / "evidence")


def test_unknown_case_is_clear_key_error():
    with pytest.raises(KeyError, match="unknown case"):
        load_case("does-not-exist", ROOT / "evidence")


@pytest.mark.parametrize("filename", ["../escape.json", "/absolute.json", "a/b.json"])
def test_registry_rejects_path_like_claim_file(tmp_path: Path, filename: str):
    payload = {"schema_version": 1, "cases": [{
        "case_id": "x", "title": "x", "question": "x", "claim_files": [filename], "source": "x",
    }]}
    (tmp_path / "cases.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid claim filename"):
        load_registry(tmp_path)


def test_registry_rejects_duplicate_and_unknown_fields(tmp_path: Path):
    base = {"case_id": "x", "title": "x", "question": "x", "claim_files": ["a.json"], "source": "x"}
    (tmp_path / "cases.json").write_text(json.dumps({"schema_version": 1, "cases": [base, base]}), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate case_id"):
        load_registry(tmp_path)
    (tmp_path / "cases.json").write_text(json.dumps({"schema_version": 1, "cases": [{**base, "secret": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown field"):
        load_registry(tmp_path)
