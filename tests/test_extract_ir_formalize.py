from __future__ import annotations

import json
import re

import pytest
import z3

from biolib import ir
from biolib.axioms import AXIOM_LAYER_ORDER, AxiomLayer, seed_axioms, seed_axioms_into_store
from biolib.discovery.patterns import generate_candidates
from biolib.evidence import Claim, EvidenceStore
from biolib.knowledge.extract import extract_claims
from biolib.knowledge.formalize import DERIVED_THEOREMS, load_catalog
from biolib.reasoning.smt import solve
from conftest import ROOT, minimal_claim_dict


def paper(abstract: str, **overrides):
    value = {"source": "pubmed", "source_id": "12345678", "pmid": "12345678", "doi": None, "title": "Synthetic test record", "abstract": abstract}
    value.update(overrides)
    return value


def test_rule_extraction_records_direction_species_source_and_uncertainty():
    outcome = extract_claims(paper("In human cancer cells, MDM2 inhibits p53. In mice, p53 induces MDM2 expression in the liver."))
    assert len(outcome.claims) == 2 and outcome.sentences_scanned == 2
    first, second = outcome.claims
    assert (first.subject, first.relation, first.object) == ("MDM2", "inhibits", "p53")
    assert first.species == "Homo sapiens" and first.experimental_model.startswith("cell culture")
    assert first.review_status.value == "pending_verification"
    assert first.source_location == "PubMed abstract" and first.pmid == "12345678"
    assert "MDM2 inhibits p53" in first.measurement
    assert first.effect_size is None and first.figure_panel is None
    assert any("only the returned abstract" in item for item in first.limitations)
    assert (second.subject, second.relation, second.object, second.species) == ("p53", "activates", "MDM2", "Mus musculus")
    assert second.claim_id.startswith("EXT-") and first.claim_id != second.claim_id
    assert first.claim_id == extract_claims(paper("In human cancer cells, MDM2 inhibits p53. In mice, p53 induces MDM2 expression in the liver.")).claims[0].claim_id


def test_extraction_skips_ambiguous_context_negation_and_non_symbol_words():
    assert extract_claims(paper("In human cells and mice, MDM2 inhibits p53.")).claims == []
    outcome = extract_claims(paper("In human cells and mice, MDM2 inhibits p53."))
    assert outcome.skipped_ambiguous_context == 1
    assert extract_claims(paper("These cells activate a pathway.")).claims == []
    assert extract_claims(paper("In human cells, MDM2 did not inhibit p53 in the assay.")).claims == []
    assert extract_claims(paper("")).reason == "no abstract available"
    assert "neither PMID nor DOI" in extract_claims(paper("In human cells, MDM2 inhibits p53.", pmid=None)).reason


def test_extraction_handles_no_effect_and_alias_canonicalisation():
    outcome = extract_claims(paper("In human tumour cells, p53 did not affect MDM2 expression."))
    assert len(outcome.claims) == 1
    claim = outcome.claims[0]
    assert claim.relation == "no_effect_on" and claim.effect_direction.value == "no_change"
    aliased = extract_claims(paper("In human cancer cells, WAF1 suppresses CDK2 activity.")).claims[0]
    assert (aliased.subject, aliased.object) == ("CDKN1A", "CDK2")


def test_extractor_rejects_object_of_inhibition_and_accepts_clear_active_subject():
    bad = "Pharmacologic inhibition of the p53 negative regulator MDM2 increased p53 protein levels in human T cells."
    assert extract_claims(paper(bad)).claims == []
    good = "Our data show that MDM2 inhibits p53 in human cancer cells."
    claims = extract_claims(paper(good)).claims
    assert len(claims) == 1 and (claims[0].subject, claims[0].relation, claims[0].object) == ("MDM2", "inhibits", "p53")


def test_axioms_have_all_layers_without_creating_lean_axioms(store):
    assert len(AXIOM_LAYER_ORDER) == 7
    assert {item["layer"] for item in seed_axioms()} == {
        "definitions", "physical_laws", "biological_principles", "mechanistic_assumptions",
    }
    assert all(item["details"]["is_lean_axiom"] is False for item in seed_axioms())
    claims = EvidenceStore.from_dir(ROOT / "evidence").claims
    inserted = seed_axioms_into_store(store, claims)
    assert inserted == len(seed_axioms()) + len(claims)
    counts = store.count_knowledge_layers()
    assert counts["empirical_observations"] == 19
    assert counts["definitions"] == 4 and counts["physical_laws"] == 2
    assert all(not item["details"]["is_lean_axiom"] for item in store.list_knowledge_items())


def test_catalog_has_98_real_declarations_and_reconciles_84_plus_14():
    payload = json.loads((ROOT / "docs" / "theorem_catalog.json").read_text(encoding="utf-8"))
    theorems = payload["theorems"]
    assert len(theorems) == 98
    assert len({item["lean_name"] for item in theorems}) == 98
    assert sum("simp" in item["tags"] for item in theorems) == 14
    assert sum("substantive" in item["tags"] for item in theorems) == 52
    required = ("lean_name", "module", "source_file", "source_line", "statement", "biological_interpretation", "assumptions", "example", "failure_condition", "tags")
    assert all(all(item.get(key) not in (None, "", []) for key in required) for item in theorems)
    # Reconcile against live source with both declaration patterns.
    all_count = unadorned = 0
    for path in sorted((ROOT / "BioLib").rglob("*.lean")):
        lines = path.read_text(encoding="utf-8").splitlines()
        all_count += sum(bool(re.match(r"^\s*(?:@\[simp\]\s+)?theorem\s+", line)) for line in lines)
        unadorned += sum(bool(re.match(r"^\s*theorem\s+", line)) for line in lines)
    assert all_count == 98 and unadorned == 84 and 98 - unadorned == 14
    assert len(load_catalog(ROOT)) == 98


def test_derived_theorems_are_cross_theorem_compositions_with_kernel_whitelist_sources():
    assert len(DERIVED_THEOREMS) == 3 and len({item.name for item in DERIVED_THEOREMS}) == 3
    for spec in DERIVED_THEOREMS:
        assert len(spec.dependencies) >= 2
        assert f"theorem {spec.name}" in spec.source
        assert "sorry" not in spec.source and "admit" not in spec.source and "axiom " not in spec.source
        assert spec.statement in spec.source
        assert spec.assumption and spec.failure_condition and spec.example


@pytest.mark.parametrize("target", ["fixed_point_persistence", "feedback_contraction", "mediation_decomposition", "full_mediation_zero_direct", "parallel_total_sign", "closed_balance"])
def test_ir_lean_translation_targets_fail_closed_and_have_dependencies(target):
    model = ir.BioModelIR(model_id="M-" + target, name=target, formal_target=target)
    goal = ir.to_lean(model)
    assert goal.theorem.startswith("biolib_ir_") and goal.tactic_scripts and goal.dependencies
    assert goal.statement.strip()
    bad = ir.BioModelIR(model_id="M-bad", name="bad", formal_target="arbitrary_user_code")
    with pytest.raises(ir.UnsupportedModel):
        ir.to_lean(bad)


def test_same_ir_model_translates_to_both_kernel_statement_and_exact_smt():
    model = ir.BioModelIR(model_id="M-1", name="Additive mediation identity", formal_target="mediation_decomposition")
    lean = ir.to_lean(model)
    computational = ir.to_computational(model)
    assert "medModel" in lean.statement and len(lean.tactic_scripts[0]) == 3
    assert solve(computational.variables, computational.premises + computational.hypotheses, computational.conclusion).status == "no_counterexample"
    conditional = ir.BioModelIR(model_id="M-2", name="Full mediation", formal_target="full_mediation_zero_direct")
    comp = ir.to_computational(conditional)
    assert solve(comp.variables, comp.premises, comp.conclusion).status == "counterexample"
    assert solve(comp.variables, comp.premises + comp.hypotheses, comp.conclusion).status == "no_counterexample"
    assert model.canonical_json() == model.model_dump_json()
    assert ir.BioModelIR.model_validate_json(model.model_dump_json()).content_hash() == model.content_hash()


def test_explicit_ir_constraints_compile_through_whitelisted_ast_and_roundtrip_claim():
    model = ir.BioModelIR(
        model_id="M-explicit", name="Balance constraint",
        constraints=[
            ir.Constraint(id="p", kind="hypothesis", lhs="v1 + v2", operator="==", rhs="0", variables=["v1", "v2"], description="balance"),
            ir.Constraint(id="c", kind="conclusion", lhs="(x + v1) + (y + v2)", operator="==", rhs="x + y", variables=["v1", "v2", "x", "y"], description="total"),
        ],
    )
    computational = ir.to_computational(model)
    assert solve(computational.variables, computational.premises, computational.conclusion).status == "counterexample"
    assert solve(computational.variables, computational.premises + computational.hypotheses, computational.conclusion).status == "no_counterexample"
    bad = ir.BioModelIR(model_id="M-bad-constraint", name="bad", constraints=[ir.Constraint(id="c", kind="conclusion", lhs="__import__('os').system('echo x')", operator="==", rhs="0", variables=["x"])])
    with pytest.raises(ir.UnsupportedModel):
        ir.to_computational(bad)
    claim = EvidenceStore.from_dir(ROOT / "evidence").claim("CLM-0001")
    observation = ir.from_claim(claim)
    assert observation.subject == claim.subject and observation.context.species == claim.species
    assert observation.uncertainty


def test_pattern_candidates_encode_ir_with_evidence_and_assumptions():
    common = dict(species="Homo sapiens", tissue="liver", cell_type="hepatocyte", cell_state="basal", disease="none", experimental_model="cell culture", time_window="24h")
    store = EvidenceStore([
        Claim.model_validate(minimal_claim_dict(claim_id="CLM-9001", subject="A", object="B", **common)),
        Claim.model_validate(minimal_claim_dict(claim_id="CLM-9002", subject="B", object="C", **common)),
    ], [])
    candidate = next(item for item in generate_candidates(store) if item.pattern_id == "downstream_substitution")
    class Result:
        conclusion_id = "CAND-test"
        statement = candidate.statement
        lean_theorem = "biolib_downstream_substitution"
    model = ir.from_pattern_candidate(candidate, Result())
    assert model.formal_target == "mediation_decomposition"
    assert model.evidence and all(ref.claim_id for ref in model.evidence)
    assert model.assumptions and model.causal_relations
    assert ir.to_lean(model).statement
    assert ir.to_computational(model).conclusion is not None
