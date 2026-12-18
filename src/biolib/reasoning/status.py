"""Proof status and empirical status, kept apart on purpose.

A Lean proof establishes that a conclusion follows from stated assumptions. It does not
establish that the assumptions hold of any real biological system. Those are two different
claims, and collapsing them is the single easiest way to make a formal library lie.

So every result carries two independent statuses:

``ProofStatus``
    what the formal machinery can say about the conclusion;
``EmpiricalStatus``
    what experiments have actually shown.

A result may be ``Proven`` and ``Untested`` at the same time, and that combination is the
normal one for a new prediction.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProofStatus(str, Enum):
    """What the formal layer can establish about a candidate conclusion."""

    PROVEN = "Proven"
    ROBUST = "Robust"
    CONDITIONAL = "Conditional"
    UNDETERMINED = "Undetermined"
    COUNTEREXAMPLE = "Counterexample"
    INCONSISTENT = "Inconsistent"


class EmpiricalStatus(str, Enum):
    """What experiments have shown, independent of any proof."""

    UNTESTED = "Untested"
    RETROSPECTIVELY_SUPPORTED = "Retrospectively supported"
    EXPERIMENTALLY_SUPPORTED = "Experimentally supported"
    CONTRADICTED = "Contradicted"


class SearchKind(str, Enum):
    """How a numerical or solver-backed claim was obtained.

    An exact proof, a finite search and an approximation are not interchangeable, and a
    result that reports none of them is not a result.
    """

    EXACT_PROOF = "exact_proof"
    FINITE_SEARCH = "finite_search"
    APPROXIMATE = "approximate"
    UNKNOWN = "unknown"


class ReasoningResult(BaseModel):
    """The outcome of pushing one candidate conclusion through the pipeline."""

    model_config = ConfigDict(extra="forbid")

    conclusion_id: str
    statement: str
    formal_statement: Optional[str] = None

    proof_status: ProofStatus
    empirical_status: EmpiricalStatus = EmpiricalStatus.UNTESTED
    search_kind: SearchKind = SearchKind.UNKNOWN

    assumptions: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    bridges: list[str] = Field(default_factory=list)

    lean_theorem: Optional[str] = None
    lean_source: Optional[str] = None
    lean_axioms: list[str] = Field(default_factory=list)
    countermodel: Optional[str] = None
    countermodel_parameters: dict[str, str] = Field(default_factory=dict)

    failure_condition: Optional[str] = None
    notes: list[str] = Field(default_factory=list)
    scores: dict[str, float] = Field(default_factory=dict)

    def is_actionable(self) -> bool:
        """Whether this result says something a scientist can act on."""

        return self.proof_status in (
            ProofStatus.PROVEN,
            ProofStatus.ROBUST,
            ProofStatus.COUNTEREXAMPLE,
        )
