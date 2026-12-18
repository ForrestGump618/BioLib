"""Structured evidence: claims, contexts and explicit context bridges.

Three rules shape this module.

1. Every field the specification requires is a real field. There is no free-text "notes"
   field that can stand in for a missing species, dose or time window.
2. Confidence and proof status are not stored here. This layer records what was observed
   and where; :mod:`biolib.reasoning.status` records what can be derived.
3. Knowledge from different species, tissues, cell states or time windows is not merged.
   Combining it requires an explicit :class:`BridgeAssumption`.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Curated literature claims use CLM-0001-style ids. Statements extracted by the automated
# baseline use a deterministic content hash and can never collide with the curated namespace.
CLAIM_ID_PATTERN = re.compile(r"^(?:CLM-\d{4}|EXT-[0-9a-f]{12})$")
BRIDGE_ID_PATTERN = re.compile(r"^BRG-\d{4}$")
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")
PMID_PATTERN = re.compile(r"^\d{4,9}$")


class EvidenceType(str, Enum):
    """How the knowledge was obtained."""

    experimental = "experimental"
    observational = "observational"
    computational = "computational"
    theoretical = "theoretical"
    review = "review"


class EffectDirection(str, Enum):
    """Direction of the reported effect."""

    increase = "increase"
    decrease = "decrease"
    no_change = "no_change"
    undetermined = "undetermined"


class ReviewStatus(str, Enum):
    """Human review state of a record.

    ``pending_verification`` is the honest status for a record whose source could not be
    checked against the full text. It is deliberately *not* a synonym for "reviewed".
    """

    pending_review = "pending_review"
    reviewed = "reviewed"
    rejected = "rejected"
    pending_verification = "pending_verification"


class Context(BaseModel):
    """The biological context a claim is about.

    Two claims may be combined directly only when their contexts agree on every field that
    is present in both. Anything else needs a bridge.
    """

    model_config = ConfigDict(extra="forbid")

    species: str
    tissue: Optional[str] = None
    cell_type: Optional[str] = None
    cell_state: Optional[str] = None
    disease: Optional[str] = None
    experimental_model: Optional[str] = None
    time_window: Optional[str] = None

    def context_fields(self) -> dict[str, Optional[str]]:
        return {
            "species": self.species,
            "tissue": self.tissue,
            "cell_type": self.cell_type,
            "cell_state": self.cell_state,
            "disease": self.disease,
            "experimental_model": self.experimental_model,
            "time_window": self.time_window,
        }


class Claim(BaseModel):
    """A single traceable piece of knowledge.

    A claim asserts that an intervention on ``subject`` changes ``object`` in a stated
    context, with a stated measurement and direction. It does not assert a mechanism; the
    mechanism is a separate modelling step, and the modelling step is what the Lean layer
    reasons about.
    """

    model_config = ConfigDict(extra="forbid")

    claim_id: str
    subject: str
    relation: str
    object: str
    intervention: str
    comparator: str
    outcome: str

    species: str
    tissue: Optional[str] = None
    cell_type: Optional[str] = None
    cell_state: Optional[str] = None
    disease: Optional[str] = None
    experimental_model: Optional[str] = None
    dose: Optional[str] = None
    time_window: Optional[str] = None

    measurement: str
    effect_direction: EffectDirection
    effect_size: Optional[float] = None
    uncertainty: Optional[str] = None

    evidence_type: EvidenceType
    doi: Optional[str] = None
    pmid: Optional[str] = None
    figure_panel: Optional[str] = None
    source_location: str
    review_status: ReviewStatus

    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    @field_validator("claim_id")
    @classmethod
    def _check_claim_id(cls, value: str) -> str:
        if not CLAIM_ID_PATTERN.match(value):
            raise ValueError(f"claim_id must look like CLM-0001, got {value!r}")
        return value

    @field_validator("doi")
    @classmethod
    def _check_doi(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not DOI_PATTERN.match(value):
            raise ValueError(f"not a DOI: {value!r}")
        return value

    @field_validator("pmid")
    @classmethod
    def _check_pmid(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not PMID_PATTERN.match(value):
            raise ValueError(f"not a PMID: {value!r}")
        return value

    @model_validator(mode="after")
    def _check_consistency(self) -> "Claim":
        if self.subject == self.object:
            raise ValueError("subject and object must differ")
        if self.evidence_type is EvidenceType.experimental and not (self.doi or self.pmid):
            raise ValueError(
                "an experimental claim must carry a DOI or a PMID; "
                "otherwise mark it pending_verification"
            )
        if self.effect_size is not None:
            if self.effect_direction is EffectDirection.increase and self.effect_size <= 0:
                raise ValueError("an increase cannot have a non-positive effect size")
            if self.effect_direction is EffectDirection.decrease and self.effect_size >= 0:
                raise ValueError("a decrease cannot have a non-negative effect size")
            if self.effect_direction is EffectDirection.no_change and self.effect_size != 0:
                raise ValueError("no_change requires a zero effect size")
        if self.review_status is ReviewStatus.pending_verification and not self.limitations:
            raise ValueError(
                "a pending_verification claim must state what could not be verified"
            )
        return self

    def context(self) -> Context:
        return Context(
            species=self.species,
            tissue=self.tissue,
            cell_type=self.cell_type,
            cell_state=self.cell_state,
            disease=self.disease,
            experimental_model=self.experimental_model,
            time_window=self.time_window,
        )

    def triple(self) -> tuple[str, str, str]:
        return (self.subject, self.relation, self.object)


class BridgeAssumption(BaseModel):
    """An explicit, reviewable assumption that allows knowledge to cross contexts.

    A bridge is a *model assumption*, not a fact. It is stored with the evidence that
    motivates it and the limitations that constrain it, and every derivation that uses it
    records the bridge id.
    """

    model_config = ConfigDict(extra="forbid")

    bridge_id: str
    source_context: Context
    target_context: Context
    statement: str
    justification: str
    supporting_claims: list[str] = Field(default_factory=list)
    review_status: ReviewStatus
    limitations: list[str] = Field(default_factory=list)

    @field_validator("bridge_id")
    @classmethod
    def _check_bridge_id(cls, value: str) -> str:
        if not BRIDGE_ID_PATTERN.match(value):
            raise ValueError(f"bridge_id must look like BRG-0001, got {value!r}")
        return value

    @model_validator(mode="after")
    def _check_consistency(self) -> "BridgeAssumption":
        if self.source_context == self.target_context:
            raise ValueError("a bridge between identical contexts is not a bridge")
        if not self.limitations:
            raise ValueError("a bridge must state its limitations")
        return self


class ContextMismatch(BaseModel):
    """A field on which two contexts disagree."""

    field: str
    source: Optional[str]
    target: Optional[str]


def context_mismatches(a: Context, b: Context) -> list[ContextMismatch]:
    """Fields on which two contexts disagree, restricted to fields both contexts state.

    A field that one context leaves open is not a mismatch: the open context simply does
    not constrain that axis. A field that both state and that differ is a mismatch, and
    combining the two claims requires a bridge.
    """

    out: list[ContextMismatch] = []
    fa, fb = a.context_fields(), b.context_fields()
    for key, va in fa.items():
        vb = fb[key]
        if va is not None and vb is not None and va != vb:
            out.append(ContextMismatch(field=key, source=va, target=vb))
    return out


def unresolved_context_fields(a: Context, b: Context) -> list[str]:
    """Fields for which either record leaves a condition unspecified.

    Phase III rule: unknown is not evidence of equality. An unstated tissue, cell state,
    dose window or model is an open risk, never silently treated as matching another record.
    """

    fa, fb = a.context_fields(), b.context_fields()
    return [key for key in fa if fa[key] is None or fb.get(key) is None]


def contexts_compatible(a: Context, b: Context) -> bool:
    """Whether every declared context axis is known and equal on both records."""

    return not context_mismatches(a, b) and not unresolved_context_fields(a, b)
