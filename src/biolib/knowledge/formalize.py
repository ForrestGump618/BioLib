"""Theorem registry synchronisation and auditable cross-theorem composition.

Each derived theorem below is a *new Lean declaration* produced by combining two or more
existing library theorems. The catalogue entry stores its full generated source, the base
theorem dependencies, the kernel's reported axioms, and a proof-run record. A declaration is
registered as ``kernel_verified`` only after ``LeanRunner.verify`` accepts it with standard
axioms only. These are template-derived mathematical consequences, not claims that a
particular biological model is empirically true.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from .. import ir
from ..evidence import Claim
from ..reasoning.lean import LeanRunner, LeanResult
from .store import KnowledgeStore

_COMPOSITION_HEADER = """import BioLib.Causality.Models
import BioLib.Dynamics.Basic

open BioLib.Causality
open BioLib.Causality.Models
open BioLib.Dynamics"""


def _theorem_source(name: str, statement: str, proof: list[str]) -> str:
    body = "\n".join(f"  {line}" for line in proof)
    return f"{_COMPOSITION_HEADER}\n\ntheorem {name} :\n    {statement} := by\n{body}\n"


@dataclass(frozen=True)
class DerivedTheorem:
    name: str
    statement: str
    source: str
    dependencies: tuple[str, ...]
    assumption: str
    example: str
    failure_condition: str
    interpretation: str


def _derived_specs() -> list[DerivedTheorem]:
    mediation_statement = (
        "∀ (d i a b : ℝ), (medModel d i).totalEffect .x .y a b = "
        "(medModel d i).naturalDirectEffect .x .m .y a b + "
        "(medModel d i).naturalIndirectEffect .x .m .y a b"
    )
    fixed_statement = "∀ (a b c : ℝ), a ≠ 1 → a * c + b = c → c = steadyState a b"
    parallel_statement = (
        "∀ (w₁ w₂ a b : ℝ), "
        "(netModel w₁ w₂).val (clamp (clamp free .x b) .m1 a) .y - "
        "(netModel w₁ w₂).val (clamp (clamp free .x a) .m1 a) .y + "
        "w₁ * (b - a) = (netModel w₁ w₂).totalEffect .x .y a b"
    )
    return [
        DerivedTheorem(
            name="biolib_derived_mediation_decomposition_v1",
            statement=mediation_statement,
            source=_theorem_source(
                "biolib_derived_mediation_decomposition_v1", mediation_statement,
                [
                    "intro d i a b",
                    "rw [medModel_totalEffect, medModel_naturalDirectEffect, medModel_naturalIndirectEffect]",
                    "ring",
                ],
            ),
            dependencies=(
                "BioLib.Causality.Models.medModel_totalEffect",
                "BioLib.Causality.Models.medModel_naturalDirectEffect",
                "BioLib.Causality.Models.medModel_naturalIndirectEffect",
            ),
            assumption="the outcome is the additive mediation family medModel(d, i)",
            example="A total effect can be decomposed into the direct and indirect terms of the encoded mediation model; the identity does not assert that either term is nonzero in a real tissue.",
            failure_condition="an interaction term or non-additive outcome response is outside medModel; an empirical effect that does not follow the family is not refuted by this algebraic identity but is not represented by it.",
            interpretation="Mediation accounting is compositional: three existing closed-form theorems combine to give a reusable decomposition theorem.",
        ),
        DerivedTheorem(
            name="biolib_derived_fixed_point_is_steady_state_v1",
            statement=fixed_statement,
            source=_theorem_source(
                "biolib_derived_fixed_point_is_steady_state_v1", fixed_statement,
                [
                    "intro a b c ha hc",
                    "exact steadyState_unique a b c (steadyState a b) hc (steadyState_fixed a b ha) ha",
                ],
            ),
            dependencies=(
                "BioLib.Dynamics.steadyState_unique",
                "BioLib.Dynamics.steadyState_fixed",
            ),
            assumption="a ≠ 1 and the state c satisfies the affine fixed-point equation",
            example="Any observed fixed point of a scalar affine update with gain other than one equals the closed-form steady state b/(1-a).",
            failure_condition="at a = 1 a translation has no fixed point unless b = 0; a non-affine update is outside the theorem.",
            interpretation="Combining existence of the closed-form steady state with uniqueness identifies every other fixed point with it.",
        ),
        DerivedTheorem(
            name="biolib_derived_parallel_residual_and_total_v1",
            statement=parallel_statement,
            source=_theorem_source(
                "biolib_derived_parallel_residual_and_total_v1", parallel_statement,
                [
                    "intro w₁ w₂ a b",
                    "rw [redundant_pathway_intervention, netModel_totalEffect]",
                    "ring",
                ],
            ),
            dependencies=(
                "BioLib.Causality.Models.redundant_pathway_intervention",
                "BioLib.Causality.Models.netModel_totalEffect",
            ),
            assumption="two additive parallel mediators in netModel(w₁, w₂)",
            example="The residual effect after clamping m₁ plus the m₁ share w₁*(b-a) reconstitutes the total effect of the driver.",
            failure_condition="cross-talk between the two mediators or non-constant weights violates the model; the equation is an accounting identity of the additive family.",
            interpretation="Blocking one arm removes exactly one term, so residual plus blocked-arm share equals the total driver effect.",
        ),
    ]


DERIVED_THEOREMS: tuple[DerivedTheorem, ...] = tuple(_derived_specs())


def _source_theorem_items(project_dir: Path) -> list[dict[str, Any]]:
    """Fallback metadata scanner used only when the curated catalogue is absent."""

    items: list[dict[str, Any]] = []
    pattern = re.compile(r"^\s*(?:@\[simp\]\s+)?theorem\s+([A-Za-z0-9_'.]+)")
    namespace_re = re.compile(r"^\s*namespace\s+([A-Za-z0-9_.]+)")
    for path in sorted((project_dir / "BioLib").rglob("*.lean")):
        namespace = ""
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            ns = namespace_re.match(line)
            if ns:
                namespace = ns.group(1)
            match = pattern.match(line)
            if match:
                short = match.group(1)
                items.append({
                    "lean_name": f"{namespace}.{short}" if namespace and "." not in short else short,
                    "module": ".".join(path.relative_to(project_dir).with_suffix("").parts),
                    "source_path": str(path.relative_to(project_dir)).replace("\\", "/"),
                    "source_line": number,
                    "statement": line.strip(),
                    "biological_interpretation": "Formal library result; see the Lean source for exact scope.",
                    "assumptions": [], "example": "", "failure_condition": "", "tags": ["source"],
                })
    return items


def load_catalog(project_dir: Path, catalog_path: Optional[Path] = None) -> list[dict[str, Any]]:
    path = Path(catalog_path) if catalog_path else Path(project_dir) / "docs" / "theorem_catalog.json"
    if not path.exists():
        return _source_theorem_items(Path(project_dir))
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload if isinstance(payload, list) else payload.get("theorems", [])
    if not isinstance(items, list):
        raise ValueError("theorem catalogue must contain a list under 'theorems'")
    return items


def _normalise_catalog_item(item: dict[str, Any]) -> Optional[dict[str, Any]]:
    name = item.get("lean_name") or item.get("full_name") or item.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    source_file = item.get("source_path") or item.get("source_file") or item.get("file") or ""
    line = item.get("source_line", item.get("line"))
    return {
        "lean_name": name,
        "module": item.get("module") or "",
        "source_path": str(source_file).replace("\\", "/"),
        "source_line": int(line) if isinstance(line, (int, float)) or (isinstance(line, str) and line.isdigit()) else None,
        "statement": item.get("statement") or item.get("mathematical_statement") or "",
        "biological_interpretation": item.get("biological_interpretation") or "",
        "assumptions": item.get("assumptions") or [],
        "example": item.get("example") or item.get("application_example") or "",
        "failure_condition": item.get("failure_condition") or "",
        "tags": item.get("tags") or [],
        "origin": "source",
    }


def sync_source_theorems(
    store: KnowledgeStore,
    project_dir: Path,
    catalog_path: Optional[Path] = None,
    *,
    verified: bool = False,
) -> int:
    """Register catalogue metadata. Kernel verification is a separate explicit act."""

    count = 0
    for raw in load_catalog(project_dir, catalog_path):
        item = _normalise_catalog_item(raw)
        if item is None:
            continue
        source_path = Path(project_dir) / item["source_path"]
        if item["source_path"] and source_path.is_file():
            item["source_hash"] = __import__("hashlib").sha256(source_path.read_bytes()).hexdigest()
        else:
            item["source_hash"] = __import__("hashlib").sha256((item["lean_name"] + "\n" + item["statement"]).encode("utf-8")).hexdigest()
        store.upsert_theorem(item, verified=verified)
        count += 1
    return count


def mark_source_theorems_verified(store: KnowledgeStore, axioms_by_name: dict[str, list[str]]) -> int:
    """Record the result of an actual kernel audit; never inferred from catalogue presence."""

    now = store_meta_now()
    marked = 0
    with store.transaction(immediate=True) as conn:
        for name, axioms in axioms_by_name.items():
            cur = conn.execute(
                "UPDATE theorem_registry SET kernel_verified = 1, axioms_json = ?, verified_at = ?, verified_hash = source_hash, updated_at = ? "
                "WHERE lean_name = ? AND origin = 'source'",
                (json.dumps(sorted(axioms), ensure_ascii=False), now, now, name),
            )
            marked += int(cur.rowcount > 0)
    return marked


def store_meta_now() -> str:
    from .store import utc_now

    return utc_now()


def ensure_derived_theorems(
    store: KnowledgeStore,
    runner: Optional[LeanRunner],
    *,
    now: Optional[str] = None,
) -> dict[str, LeanResult]:
    """Generate, verify and register any missing cross-theorem composition."""

    from .store import utc_now

    results: dict[str, LeanResult] = {}
    if runner is None:
        return results
    for spec in DERIVED_THEOREMS:
        existing = store.get_theorem(spec.name)
        source_hash = __import__("hashlib").sha256(spec.source.encode("utf-8")).hexdigest()
        if existing and existing["kernel_verified"] and existing.get("verified_hash") == source_hash:
            continue
        if existing and existing["kernel_verified"]:
            store.invalidate_dependents(theorem_names=[spec.name], reason="derived theorem source changed; kernel re-verification required")
        outcome = runner.verify(spec.source, spec.name)
        results[spec.name] = outcome
        store.record_proof_run(subject_kind="derived_theorem", subject_id=spec.name, theorem_name=spec.name, result=outcome)
        if not outcome.ok:
            store.log_event("theory.proof_failed", f"derived theorem not accepted: {spec.name}", {"theorem": spec.name, "summary": outcome.summary()[:500]})
            continue
        store.upsert_theorem(
            {
                "lean_name": spec.name,
                "module": "BioLib.Derived",
                "source_path": "generated/composed",
                "statement": spec.statement,
                "biological_interpretation": spec.interpretation,
                "assumptions": [spec.assumption],
                "example": spec.example,
                "failure_condition": spec.failure_condition,
                "tags": ["derived", "composition", "kernel_verified"],
                "origin": "derived",
                "proof_source": spec.source,
                "axioms": list(outcome.axioms),
                "dependencies": list(spec.dependencies),
                "source_hash": source_hash,
            },
            verified=True,
        )
        store.upsert_knowledge_item(
            {
                "id": "AX-THM-" + spec.name,
                "layer": "formal_theorems",
                "name": spec.name,
                "statement": spec.statement,
                "scope": {"model": "template-derived general theorem", "dependencies": list(spec.dependencies)},
                "assumptions": [spec.assumption],
                "evidence": [], "uncertainty": spec.failure_condition,
                "status": "kernel_verified", "origin": "derived", "visibility": "public",
                "details": {"is_lean_axiom": False, "derived": True, "dependencies": list(spec.dependencies), "lean_source": spec.source, "axioms": list(outcome.axioms)},
            }
        )
        store.log_event("theory.kernel_verified", f"derived theorem accepted by Lean: {spec.name}", {"theorem": spec.name, "dependencies": list(spec.dependencies), "axioms": list(outcome.axioms)})
    return results


_THEOREM_LINKS = {
    "biolib_net_effect_sign": [("BioLib.Causality.Models.netModel_totalEffect", "proof_step")],
    "biolib_compartment_balance": [("BioLib.Transport.transfer_conserves_total", "proof_step")],
    "biolib_interaction_not_composing": [("BioLib.Causality.Models.conditional_synthetic_dependency", "proof_step")],
    "biolib_partial_mediation_residual": [
        ("BioLib.Causality.Models.medModel_naturalDirectEffect", "proof_step"),
        ("BioLib.Causality.Models.medModel_naturalIndirectEffect", "proof_step"),
    ],
    "biolib_downstream_substitution": [
        ("biolib_derived_mediation_decomposition_v1", "derived_generalization"),
        ("BioLib.Causality.Models.medModel_val_y", "unfolded_definition"),
    ],
}


def theorem_links_for(pattern_id: str, result: Any) -> list[tuple[str, str]]:
    links = list(_THEOREM_LINKS.get(result.lean_theorem or "", []))
    if pattern_id in ("downstream_substitution", "partial_mediation_residual"):
        derived = ("biolib_derived_mediation_decomposition_v1", "derived_generalization")
        if derived not in links:
            links.append(derived)
    return list(dict.fromkeys(links))


def candidate_payload(candidate: Any, ranked: Any, ir_model: ir.BioModelIR) -> dict[str, Any]:
    result = ranked.result
    artifact = result.lean_source or result.countermodel or ""
    detail = ""
    if result.lean_source:
        detail = f"Lean kernel accepted the generated theorem; axioms: {', '.join(result.lean_axioms) or 'none'}"
    elif result.countermodel:
        detail = "countermodel found by the exact constraint search"
    elif result.proof_status.value == "Undetermined":
        detail = "no kernel proof or countermodel was established"
    return {
        "id": KnowledgeStore.candidate_id(result, candidate.pattern_id),
        "pattern_id": candidate.pattern_id,
        "result_kind": "conditional_pattern_instance",
        "statement": result.statement,
        "formal_statement": result.formal_statement,
        "proof_status": result.proof_status.value,
        "empirical_status": result.empirical_status.value,
        "proof_source": result.lean_source,
        "lean_theorem": result.lean_theorem if result.lean_source else None,
        "lean_axioms": list(result.lean_axioms),
        "evidence": list(result.evidence),
        "bridges": list(result.bridges),
        "assumptions": list(result.assumptions),
        "scores": {**dict(result.scores), "_total": ranked.total, **{f"_weighted_{k}": v for k, v in ranked.breakdown.items()}},
        "ir": json.loads(ir_model.model_dump_json()),
        "artifact": artifact,
        "detail": detail,
        "countermodel": result.countermodel,
        "failure_condition": result.failure_condition,
        "notes": list(result.notes),
    }


__all__ = [
    "DERIVED_THEOREMS", "DerivedTheorem", "candidate_payload", "ensure_derived_theorems",
    "load_catalog", "mark_source_theorems_verified", "sync_source_theorems", "theorem_links_for",
]
