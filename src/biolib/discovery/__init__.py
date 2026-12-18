"""Discovery layer: candidate generation, verification, ranking and experiment design."""

from .engine import EngineConfig, DiscoveryEngine
from .experiments import ExperimentProposal, propose
from .novelty import already_asserted, novelty_score
from .patterns import (
    PATTERNS,
    Candidate,
    CountermodelSpec,
    FormalGoal,
    gate_countermodel,
    generate_candidates,
)
from .ranking import DIMENSIONS, RankedResult, RankingWeights, rank

__all__ = [
    "DIMENSIONS",
    "PATTERNS",
    "Candidate",
    "CountermodelSpec",
    "DiscoveryEngine",
    "EngineConfig",
    "ExperimentProposal",
    "FormalGoal",
    "RankedResult",
    "RankingWeights",
    "already_asserted",
    "gate_countermodel",
    "generate_candidates",
    "novelty_score",
    "propose",
    "rank",
]
