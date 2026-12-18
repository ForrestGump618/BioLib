"""Deterministic authoritative-record → BioIR/model → real Lean → candidate pipeline.

These are *formal consequences of explicit model encodings*, not claims of new empirical
discovery. Every generated record carries ``result_kind='illustrative_formalization'`` and
is private until a structured scientific + formal review explicitly publishes it.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Optional

from ..knowledge.store import KnowledgeStore
from ..reasoning.lean import LeanRunner

LICENSED_SOURCES = {"signor", "go_cam", "rhea", "reactome"}
_GOCAM_POSITIVE = {"RO:0002629", "RO:0002304"}


@dataclass(frozen=True)
class ModelCandidate:
    domain: str
    record_id: str
    source_record_id: str
    title: str
    statement: str
    theorem: str
    source: str
    formal_statement: str
    assumptions: tuple[str, ...]
    failure_condition: str
    dependency: str
    source_quote: str


def _header() -> str:
    return "import BioLib.PhaseIII.Basic\nimport BioLib.Dynamics.Basic\n"


def _proof_name(record_id: str, template: str) -> str:
    return "biolib_authority_" + template + "_" + hashlib.sha256(record_id.encode()).hexdigest()[:12]


def _sign_candidate(record: dict[str, Any], *, domain: str, relation: str, subject: str, obj: str) -> Optional[ModelCandidate]:
    # Multiple curated edges can come from one causal model, so the record id alone is not
    # a unique declaration seed. The edge's stable participant labels are part of the name.
    name = _proof_name(record["id"] + "|" + subject + "|" + obj, "positive_edge" if relation == "activates" else "negative_edge")
    if relation == "activates":
        formal = f"∀ (w b x1 x2 : ℝ), 0 < w → x1 < x2 → BioLib.PhaseIII.affineResponse w b x1 < BioLib.PhaseIII.affineResponse w b x2"
        proof = f"theorem {name} :\n    {formal} := by\n  intro w b x1 x2 hw hx\n  exact BioLib.PhaseIII.positive_edge_increases w b x1 x2 hw hx\n"
        dep = "BioLib.PhaseIII.positive_edge_increases"
        fail = "the encoded edge is inhibitory, non-monotone, saturated in the opposite direction, or acts in a different context; sign encoding is not a measured dose-response."
        statement = f"Conditional model consequence for {subject} → {obj}: if this curated activating edge is encoded as a positive linear response with positive weight, increasing {subject} increases the modeled {obj} response."
        assumptions = ("the curated activating relation is encoded as an affine edge with positive slope w > 0", "comparison holds other modelled inputs constant and within the linear regime")
    else:
        formal = f"∀ (w b x1 x2 : ℝ), w < 0 → x1 < x2 → BioLib.PhaseIII.affineResponse w b x2 < BioLib.PhaseIII.affineResponse w b x1"
        proof = f"theorem {name} :\n    {formal} := by\n  intro w b x1 x2 hw hx\n  exact BioLib.PhaseIII.negative_edge_decreases w b x1 x2 hw hx\n"
        dep = "BioLib.PhaseIII.negative_edge_decreases"
        fail = "the encoded edge is activating, non-monotone, saturated, or context-dependent outside the linear model; a negative edge alone does not establish a net organism-level effect."
        statement = f"Conditional model consequence for {subject} → {obj}: if this curated inhibitory edge is encoded as a negative linear response with negative weight, increasing {subject} lowers the modeled {obj} response."
        assumptions = ("the curated inhibitory relation is encoded as an affine edge with negative slope w < 0", "comparison holds other modelled inputs constant and within the linear regime")
    normalized = record.get("normalized") or {}
    quote = str(normalized.get("sentence") or normalized.get("effect") or normalized.get("title") or record.get("name") or "")[:600]
    return ModelCandidate(domain, record["id"], record["source_record_id"], statement, statement, name, _header() + proof, formal, assumptions, fail, dep, quote)


def model_candidates(records: list[dict[str, Any]], *, max_signor: int = 2, max_gocam: int = 2) -> list[ModelCandidate]:
    out: list[ModelCandidate] = []
    signor_seen = gocam_seen = 0
    for record in sorted(records, key=lambda r: r["id"]):
        n = record.get("normalized") or {}
        if record["source"] == "signor" and signor_seen < max_signor:
            if record["source_record_id"] == "SIGNOR-196116" or signor_seen == 0:
                rel = n.get("relation")
                if rel in ("activates", "inhibits") and n.get("source_entity", {}).get("identifier") and n.get("target_entity", {}).get("identifier"):
                    subject, obj = n["source_entity"], n["target_entity"]
                    label = f"{subject.get('name')} ({subject.get('identifier')}) → {obj.get('name')} ({obj.get('identifier')}); SIGNOR effect '{n.get('effect')}', mechanism '{n.get('mechanism')}', PMID {n.get('pmid')}"
                    cand = _sign_candidate(record, domain="signal_transduction", relation=rel, subject=subject.get("name"), obj=obj.get("name"))
                    if cand:
                        out.append(ModelCandidate(**{**cand.__dict__, "title": label}))
                        signor_seen += 1
        if record["source"] == "go_cam" and gocam_seen < max_gocam and record.get("record_type") == "causal_model":
            activities = {a["id"]: a for a in n.get("activities") or []}
            for edge in n.get("causal_edges") or []:
                if gocam_seen >= max_gocam:
                    break
                if edge.get("predicate") not in _GOCAM_POSITIVE:
                    continue
                src, dst = activities.get(edge.get("source")), activities.get(edge.get("target"))
                if not src or not dst:
                    continue
                src_members = ", ".join(src.get("enabled_by_members") or [src.get("enabled_by_term") or "unknown"])
                dst_members = ", ".join(dst.get("enabled_by_members") or [dst.get("enabled_by_term") or "unknown"])
                label = f"{src_members} → {dst_members} via GO-CAM {n.get('model_id')} predicate {edge.get('predicate')}"
                cand = _sign_candidate(record, domain="signal_transduction", relation="activates", subject=src_members, obj=dst_members)
                if cand:
                    out.append(ModelCandidate(**{**cand.__dict__, "title": label}))
                    gocam_seen += 1
        if record["source"] == "rhea" and record.get("record_type") == "reaction" and len(n.get("reactants") or []) >= 2:
            if not any(c.domain == "metabolism" for c in out):
                rid = n.get("rhea_id", record["source_record_id"])
                name = _proof_name(record["id"], "mass_action")
                formal = "∀ (k c1 c2 : ℝ), 0 < k → 0 < c1 → 0 < c2 → 0 < BioLib.PhaseIII.massActionFlux k (c1 * c2)"
                proof = f"theorem {name} :\n    {formal} := by\n  intro k c1 c2 hk hc1 hc2\n  exact BioLib.PhaseIII.mass_action_positive_two_reactants k c1 c2 hk hc1 hc2\n"
                statement = f"Conditional kinetic consequence for curated {rid} ({n.get('definition')}): under mass-action kinetics with positive rate constant and positive abundances of its first two curated reactants, forward flux is positive."
                out.append(ModelCandidate("metabolism", record["id"], rid, statement, statement, name, _header() + proof, formal, ("the curated reaction is represented by mass-action flux k*c1*c2", "the first two reactant pools are positive and rate constant is positive", "enzyme saturation, regulation, reverse flux and units are not supplied by Rhea"), "a reactant is depleted/zero, the rate constant is nonpositive, or the actual mechanism is not mass action; positivity of flux does not assert a pathway's net direction in vivo.", "BioLib.PhaseIII.mass_action_positive_two_reactants", n.get("equation", "")))
        if record["source"] == "reactome" and record.get("record_type") == "pathway" and n.get("stable_id") == "R-HSA-1640170" and not any(c.domain == "dynamics" for c in out):
            name = _proof_name(record["id"], "steady_state")
            formal = "∀ (a b1 b2 : ℝ), a < 1 → b1 ≤ b2 → BioLib.Dynamics.steadyState a b1 ≤ BioLib.Dynamics.steadyState a b2"
            proof = f"theorem {name} :\n    {formal} := by\n  intro a b1 b2 ha hb\n  exact BioLib.PhaseIII.steadyState_monotone_in_drive a b1 b2 ha hb\n"
            statement = "Conditional dynamics consequence anchored to curated Reactome Cell Cycle: if a process is represented by a contractive scalar affine feedback model with a<1 and constant drive is raised, the modeled steady state does not decrease. Reactome supplies the process identity, not the gain or drive parameters."
            out.append(ModelCandidate("dynamics", record["id"], n.get("stable_id"), statement, statement, name, _header() + proof, formal, ("the biological process is hypothetically represented by scalar affine feedback with gain a < 1 and constant drive b", "the model parameters are not imported from Reactome and require independent measurement"), "the affine one-dimensional model, constant drive, or gain below one does not match the biological process; oscillatory, multi-dimensional or time-varying mechanisms are outside this template.", "BioLib.PhaseIII.steadyState_monotone_in_drive", (n.get("summation") or "")[:500]))
    return out


def formalize_authority_candidates(store: KnowledgeStore, runner: Optional[LeanRunner], *, records: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    if records is None:
        records = []
        # Two representatives per source suffice for the MVP; SQLite remains the source of truth.
        for source, limit in (("signor", 120), ("go_cam", 5), ("rhea", 40), ("reactome", 10)):
            records.extend(store.list_authority_records(source=source, limit=limit))
    models = model_candidates(records)
    if runner is None:
        return {"generated": len(models), "verified": 0, "candidate_ids": [], "deferred": "no Lean runner"}
    verified = created_ids = 0
    statuses: dict[str, int] = {}
    for model in models:
        result = runner.verify(model.source, model.theorem)
        store.record_proof_run(subject_kind="authority_model", subject_id=model.record_id, theorem_name=model.theorem, result=result)
        if not result.ok:
            store.log_event("authority.proof_failed", f"authority template not verified for {model.source_record_id}", {"theorem": model.theorem, "record": model.record_id, "detail": result.summary()[:300]})
            continue
        verified += 1
        rec = next((r for r in records if r["id"] == model.record_id), {}) or {}
        srcmeta = {k: rec.get(k) for k in ("source", "source_record_id", "source_version", "evidence_type", "license_name", "license_url", "source_url", "original_literature")}
        candidate = {
            "pattern_id": "authority_" + model.domain + "_model_consequence", "result_kind": "illustrative_formalization", "statement": model.statement,
            "formal_statement": model.formal_statement, "proof_status": "Conditional", "empirical_status": "Untested", "proof_source": model.source,
            "lean_theorem": model.theorem, "lean_axioms": list(result.axioms), "evidence": [model.record_id],
            "assumptions": list(model.assumptions), "scores": {"evidence_support": 0.5, "formal_strength": 0.75, "testability": 0.6}, "ir": {"domain": model.domain, "source_record": srcmeta, "template": model.dependency, "title": model.title, "source_quote": model.source_quote}, "notes": ["Formal model consequence; not a new empirical discovery.", "Original database evidence vocabulary and provenance are preserved; no abstract-level LLM extraction was used."],
            "failure_condition": model.failure_condition, "detail": "generated from a curated authoritative record and accepted by Lean with standard axioms",
        }
        cid, created = store.save_candidate(candidate, theorem_dependencies=[(model.dependency, "proof_step")])
        created_ids += int(created)
        statuses[model.domain] = statuses.get(model.domain, 0) + 1
    summary = {"generated": len(models), "verified": verified, "new_candidates": created_ids, "domains": statuses, "candidate_ids": []}
    store.log_event("authority.formalized", f"authoritative-record templates: {verified} kernel-verified, {created_ids} new private candidate(s)", {"verified": verified, "new_candidates": created_ids, "domains": statuses})
    return summary
