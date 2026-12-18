"""Experiment proposals: what would actually discriminate a candidate.

A proposal states the design, the readout, and — most importantly — what observation would
confirm the candidate and what observation would refute it. A proposal that cannot be
refuted is not an experiment, and the refutation line is what forces the candidate to be
falsifiable rather than merely plausible.

Nothing here predicts an outcome. The proposals describe the measurement that would settle
the question; the outcome is exactly what is unknown.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .patterns import Candidate


@dataclass
class ExperimentProposal:
    """A discriminating experiment for one candidate."""

    proposal_id: str
    candidate_id: str
    design: str
    readout: str
    confirms: str
    refutes: str
    controls: list[str] = field(default_factory=list)
    cost: int = 3  # 1 = routine, 5 = multi-year or multi-centre

    def __post_init__(self) -> None:
        if not 1 <= self.cost <= 5:
            raise ValueError(f"cost must be between 1 and 5, got {self.cost}")
        if not self.refutes.strip():
            raise ValueError("a proposal that cannot be refuted is not an experiment")

    @property
    def feasibility(self) -> float:
        """A 0..1 score derived from the cost alone, so it is checkable."""

        return 1.0 - 0.2 * (self.cost - 1)

    def render(self) -> str:
        lines = [
            f"design:    {self.design}",
            f"readout:   {self.readout}",
            f"confirms:  {self.confirms}",
            f"refutes:   {self.refutes}",
            f"controls:  {'; '.join(self.controls) if self.controls else 'none stated'}",
            f"cost:      {self.cost}/5 (feasibility {self.feasibility:.2f})",
        ]
        return "\n".join(lines)


def _downstream(candidate: Candidate) -> ExperimentProposal:
    driver = candidate.entities.get("driver", "the upstream node")
    mediator = candidate.entities.get("mediator", "the intermediate node")
    outcome = candidate.entities.get("outcome", "the outcome")
    return ExperimentProposal(
        proposal_id=f"EXP-{candidate.candidate_id}",
        candidate_id=candidate.candidate_id,
        design=(
            f"Four arms on the same preparation: control, {driver} perturbed, {mediator} "
            f"clamped to its control value, and both. Compare {outcome} across arms."
        ),
        readout=f"{outcome} measured in the same assay and time window in all four arms.",
        confirms=(
            f"clamping {mediator} abolishes the {driver} effect on {outcome}, and clamping "
            f"{mediator} alone reproduces the control level of {outcome}"
        ),
        refutes=(
            f"clamping {mediator} leaves a {driver} effect on {outcome} that is significantly "
            f"different from control, which means a path bypasses {mediator}"
        ),
        controls=[
            "vehicle control for the clamp",
            "clamp of an unrelated node, to detect the clamp itself acting on the readout",
        ],
        cost=3,
    )


def _partial(candidate: Candidate) -> ExperimentProposal:
    driver = candidate.entities.get("driver", "the upstream node")
    mediator = candidate.entities.get("mediator", "the intermediate node")
    outcome = candidate.entities.get("outcome", "the outcome")
    return ExperimentProposal(
        proposal_id=f"EXP-{candidate.candidate_id}",
        candidate_id=candidate.candidate_id,
        design=(
            f"Dose-response of {driver} on {outcome}, with and without {mediator} clamped, "
            f"in the same preparation and time window."
        ),
        readout=(
            f"{outcome} across the {driver} dose range in both conditions; report the effect "
            f"sizes, not only the significance of the difference."
        ),
        confirms=(
            f"the clamp reduces the {driver} effect on {outcome} to a non-zero plateau that "
            f"does not reach control"
        ),
        refutes=(
            f"the clamp either abolishes the effect entirely or leaves it unchanged, which "
            f"means the two paths are not additive as assumed"
        ),
        controls=[
            "clamp-only arm at the highest dose",
            "matched vehicle for the clamp reagent",
        ],
        cost=4,
    )


def _sign(candidate: Candidate) -> ExperimentProposal:
    outcome = candidate.entities.get("outcome", "the outcome")
    activating = candidate.entities.get("activating", "the activating arm")
    inhibiting = candidate.entities.get("inhibiting", "the inhibiting arm")
    return ExperimentProposal(
        proposal_id=f"EXP-{candidate.candidate_id}",
        candidate_id=candidate.candidate_id,
        design=(
            f"Clamp {activating} alone, {inhibiting} alone, and both, then measure {outcome} "
            f"against an unperturbed control."
        ),
        readout=f"{outcome} in every arm, with the effect size of each arm reported separately.",
        confirms=(
            f"the two arms move {outcome} in opposite directions, so the sign of the net "
            f"effect depends on which arm is dominant"
        ),
        refutes=(
            f"both arms move {outcome} in the same direction, which means the model of two "
            f"opposing arms is wrong"
        ),
        controls=[
            "unperturbed control in the same preparation",
            "clamp of a node on neither arm",
        ],
        cost=3,
    )


def _balance(candidate: Candidate) -> ExperimentProposal:
    molecule = candidate.entities.get("molecule", "the molecule")
    return ExperimentProposal(
        proposal_id=f"EXP-{candidate.candidate_id}",
        candidate_id=candidate.candidate_id,
        design=(
            f"Measure {molecule} in every compartment at the start and end of a closed time "
            f"window, with the total amount also measured directly."
        ),
        readout=f"amount of {molecule} per compartment and in total, at both time points.",
        confirms=(
            "the sum over compartments equals the directly measured total at both time "
            "points, so the compartment model closes"
        ),
        refutes=(
            "the sum over compartments differs from the total, which means synthesis, "
            "degradation or clearance occurs outside the modelled compartments"
        ),
        controls=[
            "a compartment-spike recovery control",
            "a no-transport time point",
        ],
        cost=2,
    )


def _interaction(candidate: Candidate) -> ExperimentProposal:
    first = candidate.entities.get("first", "the first node")
    second = candidate.entities.get("second", "the second node")
    outcome = candidate.entities.get("outcome", "the outcome")
    return ExperimentProposal(
        proposal_id=f"EXP-{candidate.candidate_id}",
        candidate_id=candidate.candidate_id,
        design=(
            f"Factorial design: control, {first} alone, {second} alone, and both, with "
            f"{outcome} measured in every arm."
        ),
        readout=f"{outcome} in all four arms of the factorial design.",
        confirms=(
            f"neither single perturbation moves {outcome}, but the combination does, which is "
            f"an interaction the single-node experiments could not have seen"
        ),
        refutes=(
            f"the combination is as inert as the single perturbations, which means the two "
            f"nodes act on independent, non-interacting arms"
        ),
        controls=[
            "both perturbation reagents at matched dose in the combination arm",
            "a positive control that is known to move the readout",
        ],
        cost=3,
    )


_PROPOSERS = {
    "downstream_substitution": _downstream,
    "partial_mediation_residual": _partial,
    "net_effect_sign": _sign,
    "compartment_mass_balance": _balance,
    "interaction_not_composing": _interaction,
}


def propose(candidate: Candidate) -> Optional[ExperimentProposal]:
    """The discriminating experiment for a candidate, or ``None`` if the pattern has none."""

    proposer = _PROPOSERS.get(candidate.pattern_id)
    if proposer is None:
        return None
    return proposer(candidate)
