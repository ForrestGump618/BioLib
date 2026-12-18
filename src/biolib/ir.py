"""BioModelIR: a typed intermediate representation shared by evidence, Lean and SMT.

The IR is deliberately small enough to audit. It records entities and biological contexts,
observations and interventions, causal relations, reactions, constraints, dynamics and the
assumption/evidence/theorem provenance attached to a model. ``to_lean`` and ``to_computational``
translate the *same* model object into a kernel-checkable proposition and, where the encoded
fragment has one, an exact Z3 constraint problem.

Translation is limited to the named formal templates. An unsupported model raises
``UnsupportedModel`` rather than silently producing an unrelated formula.
"""

from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass, field
from typing import Any, Optional

import z3
from pydantic import BaseModel, ConfigDict, Field

from .evidence import Claim
from .reasoning.smt import (
    MediationFamily,
    ParallelFamily,
    mediation_variables,
    parallel_variables,
)


class IRModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelContext(IRModel):
    species: Optional[str] = None
    tissue: Optional[str] = None
    cell_type: Optional[str] = None
    cell_state: Optional[str] = None
    disease: Optional[str] = None
    experimental_model: Optional[str] = None
    time_window: Optional[str] = None


class Entity(IRModel):
    id: str
    name: str
    entity_type: str = "biological_entity"
    context: ModelContext = Field(default_factory=ModelContext)


class State(IRModel):
    id: str
    entity_id: str
    variable: str
    unit: Optional[str] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None


class Observation(IRModel):
    id: str
    subject: str
    relation: str
    object: str
    direction: str
    context: ModelContext = Field(default_factory=ModelContext)
    evidence_ids: list[str] = Field(default_factory=list)
    uncertainty: str = ""


class Reaction(IRModel):
    id: str
    reactants: dict[str, float] = Field(default_factory=dict)
    products: dict[str, float] = Field(default_factory=dict)
    compartment: Optional[str] = None
    rate_law: Optional[str] = None
    reversible: bool = False


class Intervention(IRModel):
    id: str
    target: str
    action: str
    value: Optional[float] = None
    context: ModelContext = Field(default_factory=ModelContext)
    evidence_ids: list[str] = Field(default_factory=list)


class CausalRelation(IRModel):
    id: str
    source: str
    target: str
    sign: int = 0
    mechanism: Optional[str] = None
    weight_symbol: Optional[str] = None
    context: ModelContext = Field(default_factory=ModelContext)
    evidence_ids: list[str] = Field(default_factory=list)
    bridge_ids: list[str] = Field(default_factory=list)


class Constraint(IRModel):
    id: str
    kind: str = "inequality"
    lhs: str
    operator: str
    rhs: str
    variables: list[str] = Field(default_factory=list)
    description: str = ""


class Dynamics(IRModel):
    id: str
    family: str
    variable: str
    parameters: dict[str, str] = Field(default_factory=dict)
    update_law: Optional[str] = None
    description: str = ""


class Assumption(IRModel):
    id: str
    statement: str
    kind: str = "mechanistic"
    scope: ModelContext = Field(default_factory=ModelContext)
    evidence_ids: list[str] = Field(default_factory=list)
    reviewed: bool = False


class TheoremRef(IRModel):
    id: str
    lean_name: str
    statement: str = ""
    dependency_ids: list[str] = Field(default_factory=list)


class EvidenceRef(IRModel):
    id: str
    source: str = ""
    claim_id: Optional[str] = None
    status: str = "pending_verification"


class BridgeRef(IRModel):
    id: str
    reason: str = ""
    reviewed: bool = False


class BioModelIR(IRModel):
    schema_version: str = "1.0"
    model_id: str
    name: str
    biological_question: str = ""
    context: ModelContext = Field(default_factory=ModelContext)
    entities: list[Entity] = Field(default_factory=list)
    states: list[State] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    reactions: list[Reaction] = Field(default_factory=list)
    interventions: list[Intervention] = Field(default_factory=list)
    causal_relations: list[CausalRelation] = Field(default_factory=list)
    constraints: list[Constraint] = Field(default_factory=list)
    dynamics: list[Dynamics] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    theorems: list[TheoremRef] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    bridges: list[BridgeRef] = Field(default_factory=list)
    # Translation target is explicit; unsupported targets fail closed.
    formal_target: Optional[str] = None
    formal_parameters: dict[str, Any] = Field(default_factory=dict)

    def canonical_json(self) -> str:
        return self.model_dump_json(exclude_none=False, by_alias=True)

    def content_hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class LeanTarget:
    header: str
    statement: str
    theorem: str
    tactic_scripts: tuple[tuple[str, ...], ...]
    target: str
    dependencies: tuple[str, ...] = ()


@dataclass
class ComputationalModel:
    variables: dict[str, z3.ArithRef]
    premises: list[z3.BoolRef]
    hypotheses: list[z3.BoolRef]
    conclusion: z3.BoolRef
    fragment: str
    notes: list[str] = field(default_factory=list)


class UnsupportedModel(ValueError):
    """The model does not match a verified IR translation template."""


_CAUSAL_HEADER = """import BioLib.Causality.Models
import BioLib.Transport.Basic

open BioLib.Causality
open BioLib.Causality.Models
open BioLib.Transport"""

_DYNAMICS_HEADER = """import BioLib.Dynamics.Basic

open BioLib.Dynamics"""

_COMPOSITION_HEADER = """import BioLib.Causality.Models

open BioLib.Causality
open BioLib.Causality.Models"""


def _target(name: str, theorem: str, statement: str, header: str, scripts: list[list[str]], deps: list[str]) -> LeanTarget:
    return LeanTarget(header, statement, theorem, tuple(tuple(s) for s in scripts), name, tuple(deps))


def to_lean(model: BioModelIR) -> LeanTarget:
    """Translate a supported model to a Lean statement plus a bounded proof script."""

    target = model.formal_target
    if target == "fixed_point_persistence":
        return _target(
            target, "biolib_ir_fixed_point_persistence",
            "∀ (a b c : ℝ), a * c + b = c → ∀ n, affineTraj a b c n = c",
            _DYNAMICS_HEADER,
            [["intro a b c hc n", "exact fixedPoint_persists a b c hc n"]],
            ["BioLib.Dynamics.fixedPoint_persists"],
        )
    if target == "feedback_contraction":
        return _target(
            target, "biolib_ir_feedback_contraction",
            "∀ (a b x0 : ℝ), a ≠ 1 → 0 ≤ a → a < 1 → ∀ (n : ℕ), |affineTraj a b x0 (n + 1) - steadyState a b| ≤ |affineTraj a b x0 n - steadyState a b|",
            _DYNAMICS_HEADER,
            [["intro a b x0 ha h0 h1 n", "exact contraction_to_steadyState a b x0 ha h0 h1 n"]],
            ["BioLib.Dynamics.contraction_to_steadyState"],
        )
    if target == "mediation_decomposition":
        return _target(
            target, "biolib_ir_mediation_decomposition",
            "∀ (d i a b : ℝ), (medModel d i).totalEffect .x .y a b = (medModel d i).naturalDirectEffect .x .m .y a b + (medModel d i).naturalIndirectEffect .x .m .y a b",
            _CAUSAL_HEADER,
            [["intro d i a b", "rw [medModel_totalEffect, medModel_naturalDirectEffect, medModel_naturalIndirectEffect]", "ring"]],
            ["BioLib.Causality.Models.medModel_totalEffect", "BioLib.Causality.Models.medModel_naturalDirectEffect", "BioLib.Causality.Models.medModel_naturalIndirectEffect"],
        )
    if target == "full_mediation_zero_direct":
        return _target(
            target, "biolib_ir_full_mediation_zero_direct",
            "∀ (d i a b : ℝ), d = 0 → (medModel d i).naturalDirectEffect .x .m .y a b = 0",
            _CAUSAL_HEADER,
            [["intro d i a b hd", "rw [medModel_naturalDirectEffect, hd]", "ring"]],
            ["BioLib.Causality.Models.medModel_naturalDirectEffect"],
        )
    if target == "parallel_total_sign":
        return _target(
            target, "biolib_ir_parallel_total_sign",
            "∀ (w₁ w₂ a b : ℝ), 0 < w₁ + w₂ → a < b → 0 < (netModel w₁ w₂).totalEffect .x .y a b",
            _CAUSAL_HEADER,
            [["intro w₁ w₂ a b hw hab", "rw [netModel_totalEffect]", "exact mul_pos hw (by linarith)"]],
            ["BioLib.Causality.Models.netModel_totalEffect"],
        )
    if target == "closed_balance":
        return _target(
            target, "biolib_ir_closed_balance",
            "∀ (x y v₁ v₂ : ℝ), v₁ + v₂ = 0 → (x + v₁) + (y + v₂) = x + y",
            _CAUSAL_HEADER,
            [["intro x y v₁ v₂ h", "linarith"]],
            ["BioLib.Conservation.Basic.openBalance_const_of_balanced_flux"],
        )
    raise UnsupportedModel(f"no Lean translation template for {target!r}")


def _compile_expression(expression: str, symbols: dict[str, z3.ArithRef]) -> z3.ArithRef:
    tree = ast.parse(expression, mode="eval")

    def visit(node: ast.AST) -> z3.ArithRef:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Name):
            if node.id not in symbols:
                raise UnsupportedModel(f"constraint mentions undeclared variable {node.id!r}")
            return symbols[node.id]
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return z3.RealVal(str(node.value))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            return left / right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "abs" and len(node.args) == 1 and not node.keywords:
            return z3.Abs(visit(node.args[0]))  # type: ignore[return-value]
        raise UnsupportedModel(f"unsupported constraint expression node: {type(node).__name__}")

    return visit(tree)


def _constraint_assertion(constraint: Constraint, symbols: dict[str, z3.ArithRef]) -> z3.BoolRef:
    left = _compile_expression(constraint.lhs, symbols)
    right = _compile_expression(constraint.rhs, symbols)
    operators = {"==": left == right, "=": left == right, "!=": left != right, "<=": left <= right, ">=": left >= right, "<": left < right, ">": left > right}
    if constraint.operator not in operators:
        raise UnsupportedModel(f"unsupported constraint operator {constraint.operator!r}")
    return operators[constraint.operator]  # type: ignore[return-value]


def to_computational(model: BioModelIR) -> ComputationalModel:
    """Translate a supported IR model to the exact SMT fragment used by BioLib."""

    # Explicit constraint lists take precedence and are compiled through a whitelisted AST.
    if model.constraints:
        names = sorted({name for constraint in model.constraints for name in constraint.variables})
        if not names:
            raise UnsupportedModel("explicit constraints must declare their variables")
        symbols = {name: z3.Real(name) for name in names}
        assertions = [_constraint_assertion(c, symbols) for c in model.constraints]
        if not assertions:
            raise UnsupportedModel("model has no constraints")
        premises = [a for c, a in zip(model.constraints, assertions) if c.kind == "premise"]
        hypotheses = [a for c, a in zip(model.constraints, assertions) if c.kind == "hypothesis"]
        conclusions = [a for c, a in zip(model.constraints, assertions) if c.kind == "conclusion"]
        if not conclusions:
            raise UnsupportedModel("explicit constraint model needs a constraint with kind='conclusion'")
        unknown_kinds = {c.kind for c in model.constraints} - {"premise", "hypothesis", "conclusion"}
        if unknown_kinds:
            raise UnsupportedModel(f"unsupported constraint kinds: {sorted(unknown_kinds)}")
        return ComputationalModel(symbols, premises, hypotheses, conclusions[-1], "explicit_linear_or_nonlinear_real_constraints")

    target = model.formal_target
    if target == "mediation_decomposition":
        v = mediation_variables()
        family = MediationFamily(v["d"], v["i"])
        conclusion = family.total_effect(v["a"], v["b"]) == family.natural_direct_effect(v["a"], v["b"]) + family.natural_indirect_effect(v["a"], v["b"])
        return ComputationalModel(v, [], [], conclusion, "two-variable polynomial mediation family")
    if target == "full_mediation_zero_direct":
        v = mediation_variables()
        family = MediationFamily(v["d"], v["i"])
        return ComputationalModel(v, [], [v["d"] == 0], family.natural_direct_effect(v["a"], v["b"]) == 0, "exact mediation family")
    if target == "parallel_total_sign":
        v = parallel_variables()
        family = ParallelFamily(v["w1"], v["w2"])
        return ComputationalModel(v, [], [v["w1"] + v["w2"] > 0, v["a"] < v["b"]], family.total_effect(v["a"], v["b"]) > 0, "two-arm linear family")
    if target == "closed_balance":
        x, y, v1, v2 = z3.Reals("x y v1 v2")
        return ComputationalModel({"x": x, "y": y, "v1": v1, "v2": v2}, [], [v1 + v2 == 0], (x + v1) + (y + v2) == x + y, "linear real arithmetic")
    raise UnsupportedModel(f"no exact SMT translation template for {target!r}")


def from_claim(claim: Claim) -> Observation:
    return Observation(
        id="OBS-" + claim.claim_id,
        subject=claim.subject,
        relation=claim.relation,
        object=claim.object,
        direction=claim.effect_direction.value,
        context=ModelContext(
            species=claim.species, tissue=claim.tissue, cell_type=claim.cell_type,
            cell_state=claim.cell_state, disease=claim.disease,
            experimental_model=claim.experimental_model, time_window=claim.time_window,
        ),
        evidence_ids=[claim.claim_id],
        uncertainty="; ".join(claim.limitations),
    )


def _target_for_pattern(pattern_id: str) -> Optional[str]:
    return {
        "downstream_substitution": "mediation_decomposition",
        "partial_mediation_residual": "mediation_decomposition",
        "net_effect_sign": "parallel_total_sign",
        "compartment_mass_balance": "closed_balance",
    }.get(pattern_id)


def from_pattern_candidate(candidate: Any, result: Any) -> BioModelIR:
    """Encode a discovery candidate and its proof context as IR (before persistence)."""

    target = _target_for_pattern(candidate.pattern_id)
    observations: list[Observation] = []
    entities: list[Entity] = []
    seen: set[str] = set()
    for label, value in candidate.entities.items():
        if value and value not in seen:
            seen.add(value)
            entities.append(Entity(id=f"entity-{len(entities) + 1}", name=value, entity_type=label))
    driver = candidate.entities.get("driver") or candidate.entities.get("outcome") or "source"
    outcome = candidate.entities.get("outcome") or candidate.entities.get("mediator") or "target"
    for claim_id in candidate.evidence:
        observations.append(
            Observation(
                id=f"obs-{claim_id}",
                subject=driver,
                relation=candidate.pattern_id,
                object=outcome,
                direction="undetermined",
                evidence_ids=[claim_id],
            )
        )
    # Evidence details are filled by the worker from the store; IR itself only needs the
    # candidate-level causal relation shape and explicit assumptions.
    relations: list[CausalRelation] = []
    if candidate.pattern_id in ("downstream_substitution", "partial_mediation_residual"):
        relations.append(CausalRelation(id="rel-driver-mediator", source=candidate.entities.get("driver", "driver"), target=candidate.entities.get("mediator", "mediator"), sign=0, weight_symbol="i", mechanism="mediation path"))
        relations.append(CausalRelation(id="rel-mediator-outcome", source=candidate.entities.get("mediator", "mediator"), target=candidate.entities.get("outcome", "outcome"), sign=0, weight_symbol="i", mechanism="mediated contribution"))
    assumptions = [
        Assumption(id=f"ASM-{i + 1}", statement=text, kind="mechanistic", evidence_ids=list(candidate.evidence), reviewed=False)
        for i, text in enumerate(candidate.assumptions)
    ]
    theorems = [TheoremRef(id=lean_name, lean_name=lean_name) for lean_name in ([result.lean_theorem] if result.lean_theorem else [])]
    return BioModelIR(
        model_id="IR-" + result.conclusion_id,
        name=result.statement,
        biological_question=result.statement,
        entities=entities,
        observations=[item for item in observations if item.subject is not None],
        causal_relations=relations,
        assumptions=assumptions,
        theorems=theorems,
        evidence=[EvidenceRef(id=claim_id, claim_id=claim_id) for claim_id in candidate.evidence],
        bridges=[BridgeRef(id=bridge_id, reviewed=True) for bridge_id in candidate.bridges],
        formal_target=target,
        formal_parameters={"entities": dict(candidate.entities), "pattern_id": candidate.pattern_id},
    )


__all__ = [
    "Assumption", "BioModelIR", "BridgeRef", "CausalRelation", "ComputationalModel", "Constraint",
    "Dynamics", "Entity", "EvidenceRef", "Intervention", "LeanTarget", "ModelContext", "Observation",
    "Reaction", "State", "TheoremRef", "UnsupportedModel", "from_claim", "from_pattern_candidate",
    "to_computational", "to_lean",
]
