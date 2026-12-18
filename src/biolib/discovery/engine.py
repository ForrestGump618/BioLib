"""The discovery engine: patterns → verification → status → ranking.

The pipeline is deliberately linear and auditable:

1. patterns turn the evidence base into candidate conclusions;
2. the constraint solver checks that the candidate's premises have a model at all, so that
   no proof is produced from contradictory assumptions;
3. the solver searches for a model that violates the conclusion, which is the failure
   condition;
4. the Lean kernel decides whether the conditional statement is a theorem;
5. the two outcomes together determine a :class:`ProofStatus`;
6. the result is scored on eight dimensions and ranked.

The engine never promotes a result on its own. Lean is the only component that can say
"proved", and it says it by compiling.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..evidence import Claim, EvidenceStore, ReviewStatus
from ..reasoning.lean import LeanResult, LeanRunner, try_tactics
from ..reasoning.smt import SearchOutcome, check_satisfiable, solve
from ..reasoning.status import (
    EmpiricalStatus,
    ProofStatus,
    ReasoningResult,
    SearchKind,
)
from ..reasoning.verdict import decide_status
from .experiments import ExperimentProposal, propose
from .novelty import already_asserted, novelty_score
from .patterns import Candidate, generate_candidates
from .ranking import RankedResult, RankingWeights, rank

#: How much each proof status is worth in the ranking. A result that failed to verify is
#: not zero — it may still be the most interesting thing in the list — but it is not
#: ranked as if it had been proved.
FORMAL_STRENGTH = {
    ProofStatus.PROVEN: 1.0,
    ProofStatus.ROBUST: 1.0,
    ProofStatus.CONDITIONAL: 0.75,
    ProofStatus.UNDETERMINED: 0.25,
    ProofStatus.COUNTEREXAMPLE: 0.10,
    ProofStatus.INCONSISTENT: 0.0,
}

_STATUS_WEIGHT = {
    ReviewStatus.reviewed: 1.0,
    ReviewStatus.pending_review: 0.5,
    ReviewStatus.pending_verification: 0.3,
    ReviewStatus.rejected: 0.0,
}

_TYPE_WEIGHT = {
    "experimental": 1.0,
    "observational": 0.8,
    "computational": 0.6,
    "theoretical": 0.5,
    "review": 0.5,
}


@dataclass
class EngineConfig:
    """Which verifiers the engine is allowed to use."""

    use_lean: bool = True
    use_solver: bool = True


class DiscoveryEngine:
    """Runs the full pipeline over one evidence base."""

    def __init__(
        self,
        store: EvidenceStore,
        runner: Optional[LeanRunner] = None,
        weights: Optional[RankingWeights] = None,
        config: Optional[EngineConfig] = None,
    ):
        self.store = store
        self.runner = runner
        self.weights = weights or RankingWeights()
        self.config = config or EngineConfig()

    # ------------------------------------------------------------------ public

    def discover(self) -> list[RankedResult]:
        """Generate, verify and rank every candidate the patterns produce."""

        results = [self.evaluate(candidate) for candidate in generate_candidates(self.store)]
        return rank(results, self.weights)

    def evaluate(self, candidate: Candidate) -> ReasoningResult:
        """Push one candidate through satisfiability, counterexample search and Lean.

        Three separate questions are asked of the constraint solver, and they must not be
        confused with each other:

        * do the background premises have a model at all? (an inconsistent premise set makes
          every proof vacuous);
        * with the statement's own hypotheses included, is the statement refutable?
        * with those hypotheses dropped, is the statement still refutable? If yes, the
          hypotheses are doing real work, and the result is conditional rather than robust.
        """

        notes = list(candidate.notes)
        necessity: Optional[SearchOutcome] = None
        refutation: Optional[SearchOutcome] = None

        if candidate.countermodel is not None and self.config.use_solver:
            variables, premises, conclusion = candidate.countermodel.build()
            sat = check_satisfiable(variables, premises)
            if sat.status == "inconsistent":
                return self._build(
                    candidate,
                    ProofStatus.INCONSISTENT,
                    notes=notes
                    + [
                        "the premises have no model, so any proof would be vacuous; "
                        f"{sat.detail}"
                    ],
                )
            if sat.status != "satisfiable":
                notes.append(
                    "the constraint solver could not decide whether the premises are "
                    "satisfiable, so no robustness or countermodel claim is made from search"
                )
            else:
                necessity = solve(variables, premises, conclusion)
                hypotheses = (
                    candidate.countermodel.hypotheses()
                    if candidate.countermodel.hypotheses is not None
                    else []
                )
                joint_ok = True
                if hypotheses:
                    joint = check_satisfiable(variables, list(premises) + hypotheses)
                    if joint.status == "inconsistent":
                        return self._build(
                            candidate,
                            ProofStatus.INCONSISTENT,
                            notes=notes
                            + [
                                "the premises together with the statement's hypotheses have no "
                                "model, so the conditional statement would be vacuous"
                            ],
                        )
                    if joint.status != "satisfiable":
                        joint_ok = False
                        notes.append(
                            "the constraint solver could not decide whether the premises plus "
                            "hypotheses are satisfiable, so no robustness claim is made"
                        )
                if joint_ok:
                    refutation = solve(
                        variables, list(premises) + hypotheses, conclusion
                    )
                if necessity.status == "unknown" or (
                    refutation is not None and refutation.status == "unknown"
                ):
                    notes.append("the constraint solver could not decide one of the searches")

        lean_ok = False
        lean_result: Optional[LeanResult] = None
        lean_source: Optional[str] = None
        lean_script: Optional[str] = None

        if candidate.formal is not None and self.runner is not None and self.config.use_lean:
            goal = candidate.formal
            lean_script, lean_result = try_tactics(
                self.runner,
                goal.header,
                goal.statement,
                goal.theorem,
                goal.tactic_scripts,
            )
            lean_ok = lean_result.ok
            if lean_ok:
                lean_source = (
                    f"{goal.header}\n\ntheorem {goal.theorem} :\n"
                    f"    {goal.statement} := by\n{lean_script}\n"
                )
            else:
                notes.append(f"the kernel rejected every tactic script: {lean_result.summary()}")
        elif candidate.formal is not None:
            notes.append(
                "no Lean runner is configured, so the formal statement was not checked; "
                "this result must not be reported as proved"
            )

        status = decide_status(
            lean_ok, necessity, refutation, candidate.countermodel is not None
        )
        return self._build(
            candidate,
            status,
            notes=notes,
            necessity=necessity,
            refutation=refutation,
            lean_ok=lean_ok,
            lean_result=lean_result,
            lean_source=lean_source,
        )

    # ------------------------------------------------------------------ internals

    def _build(
        self,
        candidate: Candidate,
        status: ProofStatus,
        notes: Optional[list[str]] = None,
        necessity: Optional[SearchOutcome] = None,
        refutation: Optional[SearchOutcome] = None,
        lean_ok: bool = False,
        lean_result: Optional[LeanResult] = None,
        lean_source: Optional[str] = None,
    ) -> ReasoningResult:
        notes = list(notes or [])
        if already_asserted(candidate, self.store):
            notes.append(
                "the driver and the outcome are already connected in the evidence base; "
                "check whether the recorded direction matches this candidate before "
                "treating it as new"
            )

        countermodel_text = None
        countermodel_params: dict[str, str] = {}
        spec = candidate.countermodel
        if refutation is not None and refutation.status == "counterexample" and spec is not None:
            model = refutation.model
            countermodel_text = (
                f"the statement is refuted even with its hypotheses: {spec.description}"
            )
            if model is not None:
                countermodel_text += f" [{model.render()}]"
                countermodel_params = dict(model.parameters)
        elif (
            necessity is not None
            and necessity.status == "counterexample"
            and necessity.model is not None
            and spec is not None
        ):
            countermodel_text = (
                f"{spec.description} (witness: {spec.witness_label}); "
                f"{necessity.model.render()}"
            )
            countermodel_params = dict(necessity.model.parameters)
            if status is ProofStatus.CONDITIONAL:
                notes.append(
                    "the kernel verified the statement, and the solver found a model that "
                    "violates it once the hypotheses are dropped: the hypotheses are doing "
                    "real work, and the result is conditional on them"
                )
            elif status is ProofStatus.UNDETERMINED:
                notes.append(
                    "the solver found a model that violates the statement once its hypotheses "
                    "are dropped, so the hypotheses are not decorative; whether the "
                    "conditional statement itself holds was not established"
                )

        proposal = propose(candidate)
        if proposal is not None:
            notes.append(f"discriminating experiment: {proposal.proposal_id}")

        scores = self._scores(candidate, status, proposal)

        return ReasoningResult(
            conclusion_id=candidate.candidate_id,
            statement=candidate.statement,
            formal_statement=(
                candidate.formal.statement if candidate.formal is not None else None
            ),
            proof_status=status,
            empirical_status=EmpiricalStatus.UNTESTED,
            search_kind=(
                SearchKind.EXACT_PROOF
                if lean_ok
                else (
                    SearchKind.FINITE_SEARCH
                    if necessity is not None or refutation is not None
                    else SearchKind.UNKNOWN
                )
            ),
            assumptions=list(candidate.assumptions),
            evidence=list(candidate.evidence),
            bridges=list(candidate.bridges),
            lean_theorem=(
                candidate.formal.theorem if candidate.formal is not None else None
            ),
            lean_source=lean_source,
            lean_axioms=list(lean_result.axioms) if lean_ok and lean_result is not None else [],
            countermodel=countermodel_text,
            countermodel_parameters=countermodel_params,
            failure_condition=candidate.failure_condition or None,
            notes=notes,
            scores=scores,
        )

    def _scores(
        self,
        candidate: Candidate,
        status: ProofStatus,
        proposal: Optional[ExperimentProposal],
    ) -> dict[str, float]:
        return {
            "evidence_support": self._evidence_support(candidate.evidence),
            "formal_strength": FORMAL_STRENGTH[status],
            "novelty": novelty_score(candidate, self.store),
            "testability": candidate.testability,
            "information_gain": candidate.information_gain,
            "assumption_burden": 1.0 - min(1.0, len(candidate.assumptions) / 5.0),
            "bridge_safety": max(0.0, 1.0 - 0.4 * len(candidate.bridges)),
            "experiment_feasibility": proposal.feasibility if proposal is not None else 0.0,
        }

    def _evidence_support(self, evidence_ids: list[str]) -> float:
        if not evidence_ids:
            return 0.0
        total = 0.0
        for claim_id in evidence_ids:
            claim: Claim = self.store.claim(claim_id)
            total += _STATUS_WEIGHT[claim.review_status] * _TYPE_WEIGHT[claim.evidence_type.value]
        mean = total / len(evidence_ids)
        saturation = min(1.0, 0.5 + 0.5 * len(evidence_ids) / 3.0)
        return mean * saturation
