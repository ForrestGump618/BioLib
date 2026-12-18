"""Reasoning layer: Lean verification, constraint search, and the two independent statuses."""

from .lean import STANDARD_AXIOMS, LeanResult, LeanRunner, parse_axiom_report, try_tactics
from .smt import (
    CounterModel,
    GateFamily,
    MediationFamily,
    ParallelFamily,
    SearchOutcome,
    ThresholdGateFamily,
    check_satisfiable,
    find_witness,
    gate_variables,
    mediation_variables,
    parallel_variables,
    solve,
    threshold_gate_variables,
)
from .status import EmpiricalStatus, ProofStatus, ReasoningResult, SearchKind
from .verdict import VERIFIED_STATUSES, decide_status

__all__ = [
    "STANDARD_AXIOMS",
    "VERIFIED_STATUSES",
    "CounterModel",
    "EmpiricalStatus",
    "GateFamily",
    "LeanResult",
    "LeanRunner",
    "MediationFamily",
    "ParallelFamily",
    "ProofStatus",
    "ReasoningResult",
    "SearchKind",
    "SearchOutcome",
    "ThresholdGateFamily",
    "check_satisfiable",
    "decide_status",
    "find_witness",
    "gate_variables",
    "mediation_variables",
    "parallel_variables",
    "parse_axiom_report",
    "solve",
    "threshold_gate_variables",
    "try_tactics",
]
