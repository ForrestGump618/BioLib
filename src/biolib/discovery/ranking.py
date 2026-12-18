"""Ranking: eight dimensions, one weighted score, no hidden tie-breaks.

A discovery engine that returns an unordered pile of candidates is not useful, and one
that ranks by a single number it will not explain is worse. Every dimension here is
computed from something recorded on the result — evidence ids, assumption list, bridge
list, proof status, experiment proposal — so a reader can recompute it by hand.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from ..reasoning.status import ReasoningResult

#: The eight ranking dimensions, in the order they are reported.
DIMENSIONS = (
    "evidence_support",
    "formal_strength",
    "novelty",
    "testability",
    "information_gain",
    "assumption_burden",
    "bridge_safety",
    "experiment_feasibility",
)


@dataclass
class RankingWeights:
    """Weights over the eight dimensions. They sum to one."""

    weights: dict[str, float] = field(
        default_factory=lambda: {
            "evidence_support": 0.20,
            "formal_strength": 0.20,
            "novelty": 0.12,
            "testability": 0.13,
            "information_gain": 0.13,
            "assumption_burden": 0.08,
            "bridge_safety": 0.06,
            "experiment_feasibility": 0.08,
        }
    )

    def __post_init__(self) -> None:
        unknown = set(self.weights) - set(DIMENSIONS)
        if unknown:
            raise ValueError(f"unknown ranking dimensions: {sorted(unknown)}")
        missing = set(DIMENSIONS) - set(self.weights)
        if missing:
            raise ValueError(f"missing ranking dimensions: {sorted(missing)}")
        total = sum(self.weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1, got {total}")

    def score(self, scores: dict[str, float]) -> float:
        total = 0.0
        for name in DIMENSIONS:
            total += self.weights[name] * _clamp(scores.get(name, 0.0))
        return total


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class RankedResult:
    """A result with its total score and the breakdown that produced it."""

    result: ReasoningResult
    total: float
    breakdown: dict[str, float]

    def explain(self) -> str:
        parts = ", ".join(f"{name}={self.breakdown.get(name, 0.0):.2f}" for name in DIMENSIONS)
        return f"{self.total:.3f} ({parts})"


def rank(results: Iterable[ReasoningResult], weights: RankingWeights | None = None) -> list[RankedResult]:
    """Rank results by weighted score, highest first.

    The sort is stable and the tie-break is the result id, so the same evidence base always
    produces the same ordering.
    """

    weights = weights or RankingWeights()
    ranked = []
    for result in results:
        breakdown = {name: _clamp(result.scores.get(name, 0.0)) for name in DIMENSIONS}
        ranked.append(
            RankedResult(
                result=result,
                total=weights.score(result.scores),
                breakdown=breakdown,
            )
        )
    ranked.sort(key=lambda item: (-item.total, item.result.conclusion_id))
    return ranked
