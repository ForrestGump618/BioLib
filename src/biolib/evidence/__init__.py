"""Evidence layer: structured, versioned, traceable biological knowledge."""

from .schema import (
    BridgeAssumption,
    Claim,
    Context,
    ContextMismatch,
    EffectDirection,
    EvidenceType,
    ReviewStatus,
    context_mismatches,
    contexts_compatible,
    unresolved_context_fields,
)
from .store import Combination, EvidenceStore, ValidationIssue, validate_directory

__all__ = [
    "BridgeAssumption",
    "Claim",
    "Combination",
    "Context",
    "ContextMismatch",
    "EffectDirection",
    "EvidenceStore",
    "EvidenceType",
    "ReviewStatus",
    "ValidationIssue",
    "context_mismatches",
    "contexts_compatible",
    "unresolved_context_fields",
    "validate_directory",
]
