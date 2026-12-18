"""Novelty: how much of a candidate the evidence base does not already say.

Novelty is not a measure of how interesting a claim sounds. It is a measure of how much of
it is *not already recorded*, computed against the same store the candidate was derived
from. A candidate that merely restates an existing claim scores low no matter how it is
phrased, and one that introduces a pair of entities the base has never connected scores
high.

The function is deliberately crude and inspectable. It is a filter for a human, not a
scientific judgement.
"""

from __future__ import annotations

from ..evidence import EvidenceStore
from .patterns import REL_ACTIVATES, REL_INHIBITS, Candidate


def _connects(store: EvidenceStore, a: str, b: str) -> bool:
    return bool(store.find(subject=a, object=b) or store.find(subject=b, object=a))


def novelty_score(candidate: Candidate, store: EvidenceStore) -> float:
    """A 0..1 novelty estimate for one candidate.

    * the driver/outcome pair is already connected by a claim → 0.15
    * otherwise, one mediator path explains it → 0.85
    * otherwise, every additional mediator path lowers it by 0.15, floored at 0.40
    * a candidate without a driver/outcome pair → 0.50, because it cannot be judged
    """

    driver = candidate.entities.get("driver")
    outcome = candidate.entities.get("outcome")
    if driver is None or outcome is None:
        return 0.5

    if _connects(store, driver, outcome):
        return 0.15

    mediators = {
        claim.object
        for claim in store.find(subject=driver)
        if claim.relation in (REL_ACTIVATES, REL_INHIBITS) and claim.object != outcome
    }
    paths = [m for m in mediators if _connects(store, m, outcome)]
    if len(paths) <= 1:
        return 0.85
    return max(0.40, 0.85 - 0.15 * (len(paths) - 1))


def already_asserted(candidate: Candidate, store: EvidenceStore) -> bool:
    """Whether the candidate's conclusion pair is already connected in the base."""

    driver = candidate.entities.get("driver")
    outcome = candidate.entities.get("outcome")
    if driver is None or outcome is None:
        return False
    return _connects(store, driver, outcome)
