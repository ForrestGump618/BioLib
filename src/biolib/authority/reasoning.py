"""Deterministic authoritative-record → BioIR/model → real Lean → candidate pipeline.

These are *formal consequences of explicit model encodings*, not claims of new empirical
discovery. Every generated record carries ``result_kind='illustrative_formalization'`` and
is private until a structured scientific + formal review explicitly publishes it.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Optional

from ..knowledge.store import KnowledgeStore
from ..reasoning.lean import LeanRunner

LICENSED_SOURCES = {"signor", "go_cam", "rhea", "reactome"}
_GOCAM_POSITIVE = {"RO:0002629", "RO:0002304"}
_GOCAM_PROCESS = {
    "kinase activity": "激酶活性", "coreceptor activity": "共受体活性",
    "molecular adaptor activity": "分子衔接蛋白活性", "interleukin-1 receptor activity": "白细胞介素-1受体活性",
    "cytokine activity": "细胞因子活性", "cysteine-type endopeptidase activity": "半胱氨酸型内肽酶活性",
}
_MECHANISM_ZH = {"ubiquitination": "泛素化", "phosphorylation": "磷酸化", "binding": "结合", "transcriptional regulation": "转录调控", "chemical activation": "化学激活"}
_RHEA_ZH = {"pentanamide + H2O = pentanoate + NH4(+)": "戊酰胺 + 水 ⇌ 戊酸根 + 铵离子"}


def _clean_gocam_label(value: Any) -> str:
    return re.sub(r"\s+(?:Hsap|Mmus|Rnor)$", "", str(value or "")).strip()


def _activity_zh(value: Any) -> str:
    text = str(value or "").strip()
    return _GOCAM_PROCESS.get(text, text or "相应分子功能")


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
    normalized = record.get("normalized") or {}
    if relation == "activates":
        formal = f"∀ (w b x1 x2 : ℝ), 0 < w → x1 < x2 → BioLib.PhaseIII.affineResponse w b x1 < BioLib.PhaseIII.affineResponse w b x2"
        proof = f"theorem {name} :\n    {formal} := by\n  intro w b x1 x2 hw hx\n  exact BioLib.PhaseIII.positive_edge_increases w b x1 x2 hw hx\n"
        dep = "BioLib.PhaseIII.positive_edge_increases"
        fail = "the encoded edge is inhibitory, non-monotone, saturated in the opposite direction, or acts in a different context; sign encoding is not a measured dose-response."
        assumptions = ("the curated activating relation is encoded as an affine edge with positive slope w > 0", "comparison holds other modelled inputs constant and within the linear regime")
    else:
        formal = f"∀ (w b x1 x2 : ℝ), w < 0 → x1 < x2 → BioLib.PhaseIII.affineResponse w b x2 < BioLib.PhaseIII.affineResponse w b x1"
        proof = f"theorem {name} :\n    {formal} := by\n  intro w b x1 x2 hw hx\n  exact BioLib.PhaseIII.negative_edge_decreases w b x1 x2 hw hx\n"
        dep = "BioLib.PhaseIII.negative_edge_decreases"
        fail = "the encoded edge is activating, non-monotone, saturated, or context-dependent outside the linear model; a negative edge alone does not establish a net organism-level effect."
        assumptions = ("the curated inhibitory relation is encoded as an affine edge with negative slope w < 0", "comparison holds other modelled inputs constant and within the linear regime")
    if record["source"] == "signor":
        effect = str(normalized.get("effect") or "")
        mechanism = str(normalized.get("mechanism") or "")
        lower = effect.lower().startswith("down-regulates")
        if "destabilization" in effect.lower():
            readout = "蛋白稳定性（丰度）"
        elif "expression" in effect.lower() or "repression" in effect.lower():
            readout = "表达水平"
        elif "activity" in effect.lower():
            readout = "生物学活性"
        else:
            readout = "生物学效应"
        action = "降低" if lower else "提高"
        mechanism_zh = _MECHANISM_ZH.get(mechanism, mechanism)
        verb = "通过" + mechanism_zh + "作用" if mechanism else "作用"
        statement = (
            f"在人类细胞中，{subject} {verb}使 {obj} 的{readout}{action}（SIGNOR 记录：{effect}，机制：{mechanism}；PMID {normalized.get('pmid') or '未注明'}）。"
            f"若把这种{'负向' if lower else '正向'}调控近似为单调响应，那么增强 {subject} 的作用时，{obj} 的{readout}应进一步{action}。"
            "原始记录没有给出响应强度；这只是条件性推论，不是新的实验发现。"
        )
    elif record["source"] == "go_cam":
        # Labels come from the curated GO-CAM objects (IL1R1, IL1RAP, ...); IDs remain in provenance.
        edge = next((item for item in normalized.get("causal_edges") or [] if _clean_gocam_label(item.get("source_label")) == _clean_gocam_label(subject) and _clean_gocam_label(item.get("target_label")) == _clean_gocam_label(obj)), {})
        subject, obj = _clean_gocam_label(subject), _clean_gocam_label(obj)
        target_function = _activity_zh(edge.get("target_function_label"))
        predicate_word = "直接正向促进" if edge.get("predicate") == "RO:0002629" else "正向促进"
        statement = (
            f"在人类 IL-1 信号通路中，GO-CAM 模型记录：{subject} {predicate_word} {obj} 的{target_function}。"
            f"若这种正向作用可近似为单调响应，则在其他条件一致时，增强 {subject} 的活性应提高 {obj} 的{target_function}。"
            "这是对已有因果模型的条件性外推；模型本身没有给出该步骤的响应强度或动力学参数。"
        )
    else:
        statement = f"在已记录的生物调控关系中，{subject} 对 {obj} 产生{'正向' if relation == 'activates' else '负向'}作用；在单调响应模型下，增强前者会相应{'提高' if relation == 'activates' else '降低'}后者的响应。"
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
                    if record.get("species") != "Homo sapiens":
                        continue
                    label = f"{subject.get('name')} 通过{_MECHANISM_ZH.get(n.get('mechanism'), n.get('mechanism') or '调控')}影响 {obj.get('name')}（SIGNOR；PMID {n.get('pmid')}）"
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
                src_members = ", ".join(src.get("enabled_by_members") or [_clean_gocam_label(src.get("enabled_by_label") or src.get("enabled_by_term") or "unknown")])
                dst_members = ", ".join(dst.get("enabled_by_members") or [_clean_gocam_label(dst.get("enabled_by_label") or dst.get("enabled_by_term") or "unknown")])
                label = f"{src_members} 正向促进 {dst_members} 的{_activity_zh(edge.get('target_function_label'))}（GO-CAM 人类 IL-1 信号模型）"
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
                equation_zh = _RHEA_ZH.get(n.get("definition") or "", n.get("definition") or "")
                statement = (
                    f"对 Rhea 记录的反应 {rid}（{equation_zh}），按质量作用动力学描述正向反应：当速率常数大于零，且前两种反应物浓度都大于零时，正向反应通量为正。"
                    "这只说明质量作用模型下的方向与正性，Rhea 本身不提供速率常数、浓度或细胞环境，也不代表该反应在体内一定净向前进行。"
                )
                out.append(ModelCandidate("metabolism", record["id"], rid, statement, statement, name, _header() + proof, formal, ("the curated reaction is represented by mass-action flux k*c1*c2", "the first two reactant pools are positive and rate constant is positive", "enzyme saturation, regulation, reverse flux and units are not supplied by Rhea"), "a reactant is depleted/zero, the rate constant is nonpositive, or the actual mechanism is not mass action; positivity of flux does not assert a pathway's net direction in vivo.", "BioLib.PhaseIII.mass_action_positive_two_reactants", n.get("equation", "")))
        if record["source"] == "reactome" and record.get("record_type") == "pathway" and n.get("stable_id") == "R-HSA-1640170" and not any(c.domain == "dynamics" for c in out):
            name = _proof_name(record["id"], "steady_state")
            formal = "∀ (a b1 b2 : ℝ), a < 1 → b1 ≤ b2 → BioLib.Dynamics.steadyState a b1 ≤ BioLib.Dynamics.steadyState a b2"
            proof = f"theorem {name} :\n    {formal} := by\n  intro a b1 b2 ha hb\n  exact BioLib.PhaseIII.steadyState_monotone_in_drive a b1 b2 ha hb\n"
            statement = (
                "在 Reactome 的“细胞周期”过程（R-HSA-1640170）中，如果把周期推进粗略概括为一个可收缩的单变量负反馈——反馈增益小于 1、外界推动量保持恒定——那么提高这个推动量时，模型中的稳态推进水平不会下降。"
                "Reactome 只提供过程身份，没有给出这里的增益或推动量；这只是条件性动力学模板，并非对某个细胞周期实验的定量预测。"
            )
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
        srcmeta = {k: rec.get(k) for k in ("source", "source_record_id", "source_version", "payload_hash", "evidence_type", "license_name", "license_url", "source_url", "original_literature")}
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
