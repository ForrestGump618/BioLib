"""Inference patterns: the bridge between a mechanism graph and a formal statement.

Each pattern is a *shape of argument* that the Lean library already justifies. A pattern
does not contain biological knowledge; it contains the form of an inference and the
hypotheses that form requires. The knowledge comes from the evidence base, and the
hypotheses become the assumptions recorded on the result.

Every pattern produces two artefacts:

``FormalGoal``
    a Lean statement with its hypotheses written out, plus candidate tactic scripts. The
    kernel decides whether any of them is a proof.
``CountermodelSpec``
    a constraint problem asking whether a model satisfying the background premises and
    violating the conclusion exists. The same spec also carries the statement's own
    hypotheses, so the engine can ask a second question: whether the *conditional* statement
    itself is refutable.

The two are deliberately independent. A pattern can be provable in its conditional form and
refutable once the hypotheses are dropped, and that combination is the interesting one.

No pattern ever combines two claims from incompatible contexts without a reviewed bridge.
Every grouping below goes through :func:`_cluster` or :meth:`EvidenceStore.combine`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import z3

from ..evidence import Claim, EvidenceStore
from ..reasoning.smt import (
    MediationFamily,
    ParallelFamily,
    ThresholdGateFamily,
    mediation_variables,
    parallel_variables,
    threshold_gate_variables,
)

#: Relation vocabulary the patterns look for. Claims may use other relations; these are the
#: ones the engine knows how to reason about.
REL_ACTIVATES = "activates"
REL_INHIBITS = "inhibits"
REL_MEDIATES = "mediates"
REL_TRANSPORTS = "transports"
REL_NO_EFFECT = "no_effect_on"
REL_ASSOCIATED = "associated_with"

LEAN_HEADER = """import BioLib.Causality.Models
import BioLib.Transport.Basic

open BioLib.Causality
open BioLib.Causality.Models
open BioLib.Transport"""


@dataclass
class FormalGoal:
    """A Lean statement to be checked, with candidate tactic scripts."""

    statement: str
    theorem: str
    tactic_scripts: list[list[str]]
    header: str = LEAN_HEADER
    comment: str = ""

    def render(self, script: Sequence[str]) -> str:
        body = "\n".join(f"  {line}" for line in script)
        comment = f"-- {self.comment}\n" if self.comment else ""
        return (
            f"{self.header}\n\n{comment}theorem {self.theorem} :\n"
            f"    {self.statement} := by\n{body}\n"
        )


@dataclass
class CountermodelSpec:
    """A constraint problem: background premises, hypotheses, and a conclusion.

    ``build`` returns the variables, the *background* premises (the experimental contrast,
    not the statement's hypotheses) and the conclusion. ``hypotheses`` returns the
    hypotheses the formal statement itself carries. Dropping them asks whether the
    hypotheses are necessary; keeping them asks whether the statement is refutable at all.
    """

    description: str
    witness_label: str
    build: Callable[[], tuple[dict[str, z3.ArithRef], list[z3.BoolRef], z3.BoolRef]]
    hypotheses: Optional[Callable[[], list[z3.BoolRef]]] = None


@dataclass
class Candidate:
    """A candidate conclusion produced by a pattern."""

    candidate_id: str
    pattern_id: str
    statement: str
    entities: dict[str, str] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)
    bridges: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    failure_condition: str = ""
    interpretation: str = ""
    formal: Optional[FormalGoal] = None
    countermodel: Optional[CountermodelSpec] = None
    notes: list[str] = field(default_factory=list)
    testability: float = 0.0
    information_gain: float = 0.0


# ---------------------------------------------------------------------- graph helpers


def _slug(name: str) -> str:
    return name.replace(" ", "_").replace("-", "_")


def _edges(store: EvidenceStore) -> list[Claim]:
    return [c for c in store.claims if c.relation in (REL_ACTIVATES, REL_INHIBITS)]


@dataclass
class _Cluster:
    """A group of claims that may all be used together, with the bridges that license it."""

    claims: list[Claim] = field(default_factory=list)
    bridges: set[str] = field(default_factory=set)

    def evidence_ids(self) -> list[str]:
        return [c.claim_id for c in self.claims]


def _cluster(store: EvidenceStore, claims: Sequence[Claim]) -> list[_Cluster]:
    """Greedily group claims so that every member may be combined with every other.

    Two claims from different contexts never end up in the same cluster unless a reviewed
    bridge covers exactly the mismatches between them.
    """

    clusters: list[_Cluster] = []
    for claim in claims:
        for cluster in clusters:
            combinations = [store.combine(member, claim) for member in cluster.claims]
            if all(combination.allowed for combination in combinations):
                for combination in combinations:
                    cluster.bridges.update(combination.bridges)
                cluster.claims.append(claim)
                break
        else:
            clusters.append(_Cluster(claims=[claim]))
    return clusters


def _paths(store: EvidenceStore) -> list[tuple[Claim, Claim, list[Claim], list[str]]]:
    """Two-step paths ``a → b → c`` in a single context, with any direct ``a → c`` claims."""

    out: list[tuple[Claim, Claim, list[Claim], list[str]]] = []
    for first in _edges(store):
        for second in store.find(subject=first.object):
            if second.relation not in (REL_ACTIVATES, REL_INHIBITS):
                continue
            if second.object == first.subject:
                continue
            step = store.combine(first, second)
            if not step.allowed:
                continue
            direct = []
            for claim in store.find(subject=first.subject, object=second.object):
                if claim.relation not in (REL_ACTIVATES, REL_INHIBITS):
                    continue
                to_first = store.combine(first, claim)
                to_second = store.combine(second, claim)
                if to_first.allowed and to_second.allowed:
                    direct.append(claim)
            out.append((first, second, direct, sorted(set(step.bridges))))
    return out


# ---------------------------------------------------------------------- patterns


def _downstream_substitution(store: EvidenceStore) -> list[Candidate]:
    """``a → b → c`` with no direct ``a → c`` claim: ``b`` is a candidate substitute for ``a``."""

    out: list[Candidate] = []
    for first, second, direct, bridges in _paths(store):
        if direct:
            continue
        out.append(
            Candidate(
                candidate_id=(
                    f"CAND-downstream-{_slug(first.subject)}-"
                    f"{_slug(first.object)}-{_slug(second.object)}"
                ),
                pattern_id="downstream_substitution",
                statement=(
                    f"Intervening on {first.object} is a candidate substitute for "
                    f"intervening on {first.subject}, provided the effect of "
                    f"{first.subject} on {second.object} is fully carried by {first.object}."
                ),
                entities={
                    "driver": first.subject,
                    "mediator": first.object,
                    "outcome": second.object,
                },
                evidence=[first.claim_id, second.claim_id],
                bridges=bridges,
                assumptions=[
                    "the encoded mediation family is linear and additive",
                    f"the effect of {first.subject} on {second.object} has no path that "
                    f"bypasses {first.object} (full mediation)",
                    "the mediator can be clamped to its control value",
                ],
                failure_condition=(
                    f"if {first.subject} also reaches {second.object} directly, clamping "
                    f"{first.object} leaves a residual effect"
                ),
                interpretation=(
                    "a downstream node is a drug target only to the extent that the upstream "
                    "effect is fully mediated by it"
                ),
                formal=FormalGoal(
                    statement=(
                        "∀ (d i : ℝ), d = 0 → "
                        "(medModel d i).val (clamp (clamp free .x 1) .m 0) .y "
                        "= (medModel d i).val free .y"
                    ),
                    theorem="biolib_downstream_substitution",
                    tactic_scripts=[
                        [
                            "intro d i hd",
                            "subst hd",
                            "simp [medModel_val_y, clamp, free]",
                        ],
                        [
                            "intro d i hd",
                            "rw [hd]",
                            "simp [medModel_val_y, clamp, free]",
                        ],
                        [
                            "intro d i hd",
                            "subst hd",
                            "rw [medModel_val_y, medModel_val_y]",
                            "simp [clamp, free]",
                        ],
                    ],
                    comment=(
                        "downstream substitution under full mediation: clamping the mediator "
                        "to its control value reproduces the control outcome"
                    ),
                ),
                countermodel=CountermodelSpec(
                    description=(
                        "a mediation model with a direct path, in which clamping the mediator "
                        "does not reproduce the control outcome"
                    ),
                    witness_label="direct path present",
                    build=_cm_downstream_substitution,
                    hypotheses=_hyp_no_direct_path,
                ),
                testability=0.8,
                information_gain=0.7,
            )
        )
    return out


def _cm_downstream_substitution():
    v = mediation_variables()
    family = MediationFamily(v["d"], v["i"])
    conclusion = family.y(v["b"], family.m(v["a"])) == family.y(v["a"])
    premises = [v["b"] > v["a"]]
    return v, premises, conclusion


def _hyp_no_direct_path():
    v = mediation_variables()
    return [v["d"] == 0]


def _partial_mediation_residual(store: EvidenceStore) -> list[Candidate]:
    """``a → b → c`` together with a direct ``a → c`` claim: the mediator is only partial."""

    out: list[Candidate] = []
    for first, second, direct, bridges in _paths(store):
        if not direct:
            continue
        direct_claim = direct[0]
        extra = set(bridges)
        for claim in (first, second):
            extra.update(store.combine(claim, direct_claim).bridges)
        out.append(
            Candidate(
                candidate_id=(
                    f"CAND-residual-{_slug(first.subject)}-"
                    f"{_slug(first.object)}-{_slug(second.object)}"
                ),
                pattern_id="partial_mediation_residual",
                statement=(
                    f"Because {first.subject} reaches {second.object} both through "
                    f"{first.object} and directly, blocking {first.object} should leave a "
                    f"smaller but non-zero effect on {second.object}."
                ),
                entities={
                    "driver": first.subject,
                    "mediator": first.object,
                    "outcome": second.object,
                },
                evidence=[first.claim_id, second.claim_id, direct_claim.claim_id],
                bridges=sorted(extra),
                assumptions=[
                    "the direct path is not abolished by blocking the mediator",
                    "the two paths are additive in the outcome",
                    "the encoded mediation family is linear and additive",
                ],
                failure_condition=(
                    "if the direct path is an artefact of the measurement, blocking the "
                    "mediator abolishes the effect entirely"
                ),
                interpretation=(
                    "a partial mediator predicts a partial blockade, which is a quantitative "
                    "prediction rather than a direction"
                ),
                formal=FormalGoal(
                    statement=(
                        "∀ (d i : ℝ), d ≠ 0 → i ≠ 0 → "
                        "(medModel d i).naturalDirectEffect .x .m .y 0 1 ≠ 0 ∧ "
                        "(medModel d i).naturalIndirectEffect .x .m .y 0 1 ≠ 0"
                    ),
                    theorem="biolib_partial_mediation_residual",
                    tactic_scripts=[
                        [
                            "intro d i hd hi",
                            "rw [medModel_naturalDirectEffect, medModel_naturalIndirectEffect]",
                            "refine ⟨?_, ?_⟩",
                            "· norm_num; exact hd",
                            "· norm_num; exact hi",
                        ],
                        [
                            "intro d i hd hi",
                            "rw [medModel_naturalDirectEffect, medModel_naturalIndirectEffect]",
                            "refine ⟨?_, ?_⟩",
                            "· intro h",
                            "  simp at h",
                            "  exact hd h",
                            "· intro h",
                            "  simp at h",
                            "  exact hi h",
                        ],
                        [
                            "intro d i hd hi",
                            "rw [medModel_naturalDirectEffect, medModel_naturalIndirectEffect]",
                            "constructor",
                            "· intro h",
                            "  have h2 : d = 0 := by simpa using h",
                            "  exact hd h2",
                            "· intro h",
                            "  have h2 : i = 0 := by simpa using h",
                            "  exact hi h2",
                        ],
                    ],
                    comment="partial mediation leaves a non-zero residual on both paths",
                ),
                countermodel=CountermodelSpec(
                    description=(
                        "a model with no direct path, in which blocking the mediator abolishes "
                        "the effect entirely"
                    ),
                    witness_label="direct path absent",
                    build=_cm_partial_mediation,
                    hypotheses=_hyp_both_paths,
                ),
                testability=0.9,
                information_gain=0.6,
            )
        )
    return out


def _cm_partial_mediation():
    v = mediation_variables()
    family = MediationFamily(v["d"], v["i"])
    conclusion = family.natural_direct_effect(v["a"], v["b"]) != 0
    premises = [v["b"] > v["a"], v["i"] != 0]
    return v, premises, conclusion


def _hyp_both_paths():
    v = mediation_variables()
    return [v["d"] != 0, v["i"] != 0]


def _net_effect_sign(store: EvidenceStore) -> list[Candidate]:
    """Two arms with opposite directions feeding one outcome, within one compatible cluster."""

    out: list[Candidate] = []
    for outcome in sorted({c.object for c in _edges(store)}):
        incoming = [
            c
            for c in store.find(object=outcome)
            if c.relation in (REL_ACTIVATES, REL_INHIBITS)
        ]
        for index, cluster in enumerate(_cluster(store, incoming)):
            positive = [c for c in cluster.claims if c.relation == REL_ACTIVATES]
            negative = [c for c in cluster.claims if c.relation == REL_INHIBITS]
            if not positive or not negative:
                continue
            out.append(
                Candidate(
                    candidate_id=(
                        f"CAND-sign-{_slug(outcome)}-{index}"
                        if index
                        else f"CAND-sign-{_slug(outcome)}"
                    ),
                    pattern_id="net_effect_sign",
                    statement=(
                        f"Conditional model prediction: if the activating arm "
                        f"({', '.join(sorted({c.subject for c in positive}))}) outweighs the "
                        f"inhibiting arm ({', '.join(sorted({c.subject for c in negative}))}) "
                        f"in the additive model and the driver increases, the net modeled "
                        f"effect on {outcome} is positive. The recorded evidence does not "
                        f"measure these weights, so the net sign is not established empirically."
                    ),
                    entities={
                        "outcome": outcome,
                        "activating": ", ".join(sorted({c.subject for c in positive})),
                        "inhibiting": ", ".join(sorted({c.subject for c in negative})),
                    },
                    evidence=[c.claim_id for c in positive + negative],
                    bridges=sorted(cluster.bridges),
                    assumptions=[
                        "the two arms act on the same outcome node",
                        "the arms are additive in the outcome",
                        "the activating arm dominates: w₁ + w₂ > 0",
                    ],
                    failure_condition=(
                        "if the inhibiting arm equals or outweighs the activating arm "
                        "(w₁ + w₂ ≤ 0), the predicted positive net effect fails; the weights "
                        "require measurement in the stated context"
                    ),
                    interpretation=(
                        "a signed prediction is conditional on measured relative weights; "
                        "the graph topology alone establishes neither sign nor dominance"
                    ),
                    formal=FormalGoal(
                        statement=(
                            "∀ (w₁ w₂ a b : ℝ), 0 < w₁ + w₂ → a < b → "
                            "0 < (netModel w₁ w₂).totalEffect .x .y a b"
                        ),
                        theorem="biolib_net_effect_sign",
                        tactic_scripts=[
                            [
                                "intro w₁ w₂ a b hw hab",
                                "rw [netModel_totalEffect]",
                                "exact mul_pos hw (by linarith)",
                            ],
                            [
                                "intro w₁ w₂ a b hw hab",
                                "rw [netModel_totalEffect]",
                                "nlinarith",
                            ],
                        ],
                        comment=(
                            "the sign of the net effect is determined once the weights are "
                            "given"
                        ),
                    ),
                    countermodel=CountermodelSpec(
                        description=(
                            "a two-pathway model with the same wiring whose total effect has "
                            "the opposite sign"
                        ),
                        witness_label="inhibiting arm dominates",
                        build=_cm_net_effect_sign,
                        hypotheses=_hyp_activating_arm_dominates,
                    ),
                    testability=0.7,
                    information_gain=0.9,
                )
            )
    return out


def _cm_net_effect_sign():
    v = parallel_variables()
    family = ParallelFamily(v["w1"], v["w2"])
    conclusion = family.total_effect(v["a"], v["b"]) > 0
    premises = [v["b"] > v["a"], v["w1"] > 0, v["w2"] < 0]
    return v, premises, conclusion


def _hyp_activating_arm_dominates():
    v = parallel_variables()
    return [v["w1"] + v["w2"] > 0]


def _compartment_mass_balance(store: EvidenceStore) -> list[Candidate]:
    """A molecule observed in more than one compartment, with a transport relation."""

    out: list[Candidate] = []
    transports = store.find(relation=REL_TRANSPORTS)
    by_molecule: dict[str, list[Claim]] = {}
    for claim in transports:
        by_molecule.setdefault(claim.subject, []).append(claim)
    for molecule, claims in by_molecule.items():
        for index, cluster in enumerate(_cluster(store, claims)):
            if len(cluster.claims) < 2:
                continue
            out.append(
                Candidate(
                    candidate_id=(
                        f"CAND-balance-{_slug(molecule)}-{index}"
                        if index
                        else f"CAND-balance-{_slug(molecule)}"
                    ),
                    pattern_id="compartment_mass_balance",
                    statement=(
                        f"If {molecule} moves between compartments without being synthesised "
                        f"or degraded in transit, a decrease in one compartment is matched by "
                        f"an equal increase in the other."
                    ),
                    entities={"molecule": molecule},
                    evidence=cluster.evidence_ids(),
                    bridges=sorted(cluster.bridges),
                    assumptions=[
                        "the two-compartment system is closed over the observed time window",
                        "no synthesis, degradation or clearance occurs in transit",
                    ],
                    failure_condition=(
                        "if the molecule is degraded, cleared or newly synthesised, the "
                        "compartment amounts are not conserved"
                    ),
                    interpretation=(
                        "mass balance converts a local measurement into a constraint on the "
                        "unobserved compartment"
                    ),
                    formal=FormalGoal(
                        statement=(
                            "∀ (x : Fin 2 → ℝ) (δ : ℝ), "
                            "(∑ k, transfer x 0 1 δ k) = ∑ k, x k"
                        ),
                        theorem="biolib_compartment_balance",
                        tactic_scripts=[
                            [
                                "intro x δ",
                                "exact transfer_conserves_total x 0 1 (by decide) δ",
                            ],
                            [
                                "intro x δ",
                                "simpa using transfer_conserves_total x 0 1 (by decide) δ",
                            ],
                        ],
                        comment=(
                            "transport between two compartments conserves the system total"
                        ),
                    ),
                    countermodel=None,
                    notes=[
                        "this is a conservation identity, not a measurement: it constrains "
                        "what the unobserved compartment must show if the system is closed"
                    ],
                    testability=0.5,
                    information_gain=0.4,
                )
            )
    return out


def _interaction_not_composing(store: EvidenceStore) -> list[Candidate]:
    """Two interventions each reported as inert on the same outcome."""

    out: list[Candidate] = []
    inert = store.find(relation=REL_NO_EFFECT)
    by_outcome: dict[str, list[Claim]] = {}
    for claim in inert:
        by_outcome.setdefault(claim.object, []).append(claim)
    for outcome, claims in by_outcome.items():
        for index, cluster in enumerate(_cluster(store, claims)):
            if len(cluster.claims) < 2:
                continue
            first, second = cluster.claims[0], cluster.claims[1]
            out.append(
                Candidate(
                    candidate_id=(
                        f"CAND-interaction-{_slug(outcome)}-{index}"
                        if index
                        else f"CAND-interaction-{_slug(outcome)}"
                    ),
                    pattern_id="interaction_not_composing",
                    statement=(
                        f"{first.subject} and {second.subject} are each reported to have no "
                        f"effect on {outcome}. That does not imply that blocking both is "
                        f"inert: an interaction can make the pair effective."
                    ),
                    entities={
                        "first": first.subject,
                        "second": second.subject,
                        "outcome": outcome,
                    },
                    evidence=[first.claim_id, second.claim_id],
                    bridges=sorted(cluster.bridges),
                    assumptions=[
                        "the two single-node results were obtained in compatible contexts",
                        "no interaction was tested",
                    ],
                    failure_condition=(
                        "if the two nodes act on disjoint, non-interacting arms, the pair is "
                        "also inert and the prediction fails"
                    ),
                    interpretation=(
                        "single-node irrelevance does not compose; combination experiments "
                        "are not redundant with single-node experiments"
                    ),
                    formal=FormalGoal(
                        statement=(
                            "∃ (M : CausalModel GateNode), "
                            "M.val (clamp free .m1 1) .y = M.val free .y ∧ "
                            "M.val (clamp free .m2 1) .y = M.val free .y ∧ "
                            "M.val (clamp (clamp free .m1 1) .m2 1) .y ≠ M.val free .y"
                        ),
                        theorem="biolib_interaction_not_composing",
                        tactic_scripts=[["exact conditional_synthetic_dependency"]],
                        comment=(
                            "two irrelevant single-node interventions can be decisive together"
                        ),
                    ),
                    countermodel=None,
                    notes=[
                        "the formal statement is an existence claim: it exhibits a model, it "
                        "does not assert that the biological system is that model",
                        "no countermodel search is run, because the statement is an existence "
                        "claim rather than a universal one",
                    ],
                    testability=0.85,
                    information_gain=0.75,
                )
            )
    return out


PATTERNS: list[Callable[[EvidenceStore], list[Candidate]]] = [
    _downstream_substitution,
    _partial_mediation_residual,
    _net_effect_sign,
    _compartment_mass_balance,
    _interaction_not_composing,
]


def generate_candidates(store: EvidenceStore) -> list[Candidate]:
    """Run every pattern over the evidence base."""

    out: list[Candidate] = []
    seen: set[str] = set()
    for pattern in PATTERNS:
        for candidate in pattern(store):
            if candidate.candidate_id in seen:
                continue
            seen.add(candidate.candidate_id)
            out.append(candidate)
    return out


def gate_witness() -> tuple[dict[str, z3.ArithRef], list[z3.BoolRef], z3.BoolRef]:
    """A search for a two-input gate in which both singles are inert and the pair is not.

    The premises say each single-node intervention leaves the output at its baseline; the
    conclusion says the pair changes it. A witness is a threshold ``t`` for which this
    happens, which is the concrete content of "single-node irrelevance does not compose".
    Use it with :func:`biolib.reasoning.smt.find_witness`.
    """

    v = threshold_gate_variables()
    family = ThresholdGateFamily(v["t"])
    zero, one = z3.RealVal(0), z3.RealVal(1)
    baseline = family.y(zero, zero)
    premises = [family.y(one, zero) == baseline, family.y(zero, one) == baseline]
    conclusion = family.y(one, one) != baseline
    return v, premises, conclusion


def gate_countermodel() -> CountermodelSpec:
    """The gate interaction as a witness search, used by tests and the benchmark."""

    return CountermodelSpec(
        description="a threshold gate in which both singles are inert but the pair is not",
        witness_label="interaction present",
        build=gate_witness,
        hypotheses=None,
    )


__all__ = [
    "Candidate",
    "CountermodelSpec",
    "FormalGoal",
    "LEAN_HEADER",
    "PATTERNS",
    "REL_ACTIVATES",
    "REL_ASSOCIATED",
    "REL_INHIBITS",
    "REL_MEDIATES",
    "REL_NO_EFFECT",
    "REL_TRANSPORTS",
    "gate_countermodel",
    "gate_witness",
    "generate_candidates",
]
