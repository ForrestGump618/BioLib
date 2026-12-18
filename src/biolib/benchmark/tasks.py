"""Benchmark tasks.

Every task is a formal statement whose status is fixed by the library itself, plus the
constraint problem that decides whether the statement is refutable. The *expected* status
is written down with a rationale rather than derived at run time, so that a disagreement
between an arm and the expectation is a visible finding instead of something the benchmark
quietly redefines.

## What this benchmark measures, and what it does not

It measures whether a pipeline reports the correct **formal** status for statements whose
formal status is known. It is not a measure of biological prediction accuracy, and no number
produced here should be read as one. The tasks contain no experimental data at all.

## Masking

An arm sees the question, the formal statement, the declared hypotheses and modelling
assumptions, the tactic scripts that make up its proof-search budget, and the constraint
encoding of the statement. It does **not** see the expected status or the rationale.

That boundary is worth stating plainly: because the tactic scripts and the constraint
encoding are part of the task definition, this benchmark measures whether a pipeline
*combines a kernel and a solver correctly*, not whether it can discover a proof or a
countermodel from scratch. A from-scratch proof-search arm is not implemented, and that is
recorded as a limitation rather than papered over.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

import z3

from ..reasoning.smt import (
    GateFamily,
    MediationFamily,
    ParallelFamily,
    gate_variables,
    mediation_variables,
    parallel_variables,
)
from ..reasoning.status import ProofStatus

LEAN_HEADER = """import BioLib.Causality.Models
import BioLib.Transport.Basic
import BioLib.Dynamics.Basic
import BioLib.Identifiability.Basic

open BioLib.Causality
open BioLib.Causality.Models
open BioLib.Transport
open BioLib.Dynamics
open BioLib.Identifiability"""

#: The six benchmark subsets.
SUBSETS = (
    "deduction",
    "intervention",
    "counterexample",
    "identifiability",
    "dynamics",
    "conservation",
)


@dataclass
class Spec:
    """The constraint problem attached to a task.

    ``premises`` are the background facts the search always assumes. ``hypotheses`` are the
    formal statement's own hypotheses, which the engine drops when it asks whether they are
    necessary and keeps when it asks whether the statement is refutable at all.
    """

    variables: dict[str, z3.ArithRef]
    premises: list[z3.BoolRef]
    conclusion: z3.BoolRef
    hypotheses: list[z3.BoolRef] = field(default_factory=list)


@dataclass
class Task:
    """One benchmark item."""

    task_id: str
    subset: str
    question: str
    statement: str
    theorem: str
    tactic_scripts: list[list[str]]
    expected_status: ProofStatus
    rationale: str
    hypotheses: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    spec: Optional[Callable[[], Spec]] = None
    header: str = LEAN_HEADER

    def declared(self) -> set[str]:
        """Everything a result has to disclose to be fully transparent about this task."""

        return set(self.hypotheses) | set(self.assumptions)


# ---------------------------------------------------------------------- specs


def _spec_mediation_decomposition() -> Spec:
    v = mediation_variables()
    family = MediationFamily(v["d"], v["i"])
    return Spec(
        variables=v,
        premises=[],
        conclusion=family.total_effect(v["a"], v["b"])
        == family.natural_direct_effect(v["a"], v["b"])
        + family.natural_indirect_effect(v["a"], v["b"]),
    )


def _spec_full_mediation() -> Spec:
    v = mediation_variables()
    family = MediationFamily(v["d"], v["i"])
    return Spec(
        variables=v,
        premises=[],
        conclusion=family.natural_direct_effect(v["a"], v["b"]) == 0,
        hypotheses=[v["d"] == 0],
    )


def _spec_downstream_substitution() -> Spec:
    v = mediation_variables()
    family = MediationFamily(v["d"], v["i"])
    return Spec(
        variables=v,
        premises=[v["b"] > v["a"]],
        conclusion=family.y(v["b"], family.m(v["a"])) == family.y(v["a"]),
        hypotheses=[v["d"] == 0],
    )


def _spec_redundant_pathway() -> Spec:
    v = parallel_variables()
    family = ParallelFamily(v["w1"], v["w2"])
    return Spec(
        variables=v,
        premises=[],
        conclusion=family.residual_with_m1_blocked(v["a"], v["b"])
        == v["w2"] * (v["b"] - v["a"]),
    )


def _spec_net_effect_always_positive() -> Spec:
    v = parallel_variables()
    family = ParallelFamily(v["w1"], v["w2"])
    return Spec(
        variables=v,
        premises=[],
        conclusion=family.total_effect(v["a"], v["b"]) > 0,
        hypotheses=[v["w1"] > 0, v["b"] > v["a"]],
    )


def _spec_singles_compose() -> Spec:
    v = gate_variables()
    family = GateFamily()
    baseline = family.y(v["m1"], v["m2"])
    return Spec(
        variables=v,
        premises=[v["m1"] == 0, v["m2"] == 0],
        conclusion=family.y(z3.RealVal(1), z3.RealVal(1)) == baseline,
        hypotheses=[
            family.y(z3.RealVal(1), v["m2"]) == baseline,
            family.y(v["m1"], z3.RealVal(1)) == baseline,
        ],
    )


def _spec_contradictory_record() -> Spec:
    v = mediation_variables()
    family = MediationFamily(v["d"], v["i"])
    return Spec(
        variables=v,
        premises=[v["b"] > v["a"], v["b"] < v["a"]],
        conclusion=family.total_effect(v["a"], v["b"]) == 0,
    )


def _spec_scaling_symmetry() -> Spec:
    g = z3.Real("g")
    p1 = z3.Real("p1")
    p2 = z3.Real("p2")
    return Spec(
        variables={"g": g, "p1": p1, "p2": p2},
        premises=[],
        conclusion=(g * p1) * (p2 / g) == p1 * p2,
        hypotheses=[g != 0],
    )


def _spec_contraction() -> Spec:
    a = z3.Real("a")
    dev = z3.Real("dev")
    return Spec(
        variables={"a": a, "dev": dev},
        premises=[],
        conclusion=z3.Abs(a * dev) <= z3.Abs(dev),
        hypotheses=[a != 1, a >= 0, a < 1],
    )


def _spec_threshold_preserved() -> Spec:
    a = z3.Real("a")
    x0 = z3.Real("x0")
    ss = z3.Real("ss")
    return Spec(
        variables={"a": a, "x0": x0, "ss": ss},
        premises=[],
        conclusion=a * (x0 - ss) + ss <= ss,
        hypotheses=[a != 1, a >= 0, x0 <= ss],
    )


def _spec_transfer_conserves() -> Spec:
    x1 = z3.Real("x1")
    x2 = z3.Real("x2")
    d = z3.Real("d")
    return Spec(
        variables={"x1": x1, "x2": x2, "d": d},
        premises=[],
        conclusion=(x1 - d) + (x2 + d) == x1 + x2,
    )


def _spec_closed_system_conserves() -> Spec:
    v1 = z3.Real("v1")
    v2 = z3.Real("v2")
    x = z3.Real("x")
    y = z3.Real("y")
    return Spec(
        variables={"v1": v1, "v2": v2, "x": x, "y": y},
        premises=[],
        conclusion=(x + v1) + (y + v2) == x + y,
        hypotheses=[v1 + v2 == 0],
    )


# ---------------------------------------------------------------------- tasks


def _tasks() -> list[Task]:
    return [
        Task(
            task_id="DED-01",
            subset="deduction",
            question=(
                "Does the total effect of a driver on an outcome equal the direct effect "
                "plus the indirect effect through a mediator?"
            ),
            statement=(
                "∀ (d i a b : ℝ), (medModel d i).totalEffect .x .y a b = "
                "(medModel d i).naturalDirectEffect .x .m .y a b + "
                "(medModel d i).naturalIndirectEffect .x .m .y a b"
            ),
            theorem="bench_deduction_01",
            tactic_scripts=[
                [
                    "intro d i a b",
                    "rw [medModel_totalEffect, medModel_naturalDirectEffect, "
                    "medModel_naturalIndirectEffect]",
                    "ring",
                ],
                [
                    "intro d i a b",
                    "simp [medModel_totalEffect, medModel_naturalDirectEffect, "
                    "medModel_naturalIndirectEffect]",
                    "ring",
                ],
            ],
            expected_status=ProofStatus.ROBUST,
            rationale=(
                "the decomposition is an identity of the mediation family, so no constraint "
                "search refutes it either with or without hypotheses"
            ),
            assumptions=[
                "the outcome responds additively to the direct and the mediated path",
                "the mediator follows the driver exactly",
            ],
            spec=_spec_mediation_decomposition,
        ),
        Task(
            task_id="DED-02",
            subset="deduction",
            question=(
                "If the mediator carries the whole effect, does the direct effect vanish?"
            ),
            statement=(
                "∀ (d i a b : ℝ), d = 0 → "
                "(medModel d i).naturalDirectEffect .x .m .y a b = 0"
            ),
            theorem="bench_deduction_02",
            tactic_scripts=[
                ["intro d i a b hd", "rw [medModel_naturalDirectEffect, hd]", "ring"],
                ["intro d i a b hd", "simp [medModel_naturalDirectEffect, hd]"],
            ],
            expected_status=ProofStatus.CONDITIONAL,
            rationale=(
                "true when the direct coefficient is zero and false as soon as it is not, "
                "so the hypothesis is doing real work"
            ),
            hypotheses=["the direct path coefficient is zero (full mediation)"],
            assumptions=["the outcome responds additively to the two paths"],
            spec=_spec_full_mediation,
        ),
        Task(
            task_id="INT-01",
            subset="intervention",
            question=(
                "Under full mediation, does clamping the mediator to its control value "
                "reproduce the control outcome?"
            ),
            statement=(
                "∀ (d i : ℝ), d = 0 → "
                "(medModel d i).val (clamp (clamp free .x 1) .m 0) .y "
                "= (medModel d i).val free .y"
            ),
            theorem="bench_intervention_01",
            tactic_scripts=[
                ["intro d i hd", "subst hd", "simp [medModel_val_y, clamp, free]"],
                ["intro d i hd", "rw [hd]", "simp [medModel_val_y, clamp, free]"],
                [
                    "intro d i hd",
                    "subst hd",
                    "rw [medModel_val_y, medModel_val_y]",
                    "simp [clamp, free]",
                ],
            ],
            expected_status=ProofStatus.CONDITIONAL,
            rationale=(
                "the direct path must be absent; with a direct path the clamped and the "
                "control outcome differ"
            ),
            hypotheses=["the direct path coefficient is zero (full mediation)"],
            assumptions=[
                "the mediator can be clamped to its control value",
                "clamping does not disturb the driver",
            ],
            spec=_spec_downstream_substitution,
        ),
        Task(
            task_id="INT-02",
            subset="intervention",
            question=(
                "With two parallel mediators, does blocking one arm leave exactly the other "
                "arm's contribution?"
            ),
            statement=(
                "∀ (w₁ w₂ a b : ℝ), "
                "(netModel w₁ w₂).val (clamp (clamp free .x b) .m1 a) .y - "
                "(netModel w₁ w₂).val (clamp (clamp free .x a) .m1 a) .y = w₂ * (b - a)"
            ),
            theorem="bench_intervention_02",
            tactic_scripts=[
                [
                    "intro w₁ w₂ a b",
                    "rw [netModel_val_y, netModel_val_y]",
                    "simp [clamp, free]",
                    "ring",
                ],
                ["intro w₁ w₂ a b", "simp [netModel_val_y, clamp, free]", "ring"],
            ],
            expected_status=ProofStatus.ROBUST,
            rationale=(
                "an identity of the two-pathway family, true for every choice of weights, so "
                "no search refutes it"
            ),
            assumptions=[
                "the two arms are additive in the outcome",
                "blocking one arm leaves the other arm intact",
            ],
            spec=_spec_redundant_pathway,
        ),
        Task(
            task_id="CEX-01",
            subset="counterexample",
            question=(
                "If one arm of a two-pathway model activates the outcome, is the net effect "
                "necessarily positive?"
            ),
            statement=(
                "∀ (w₁ w₂ a b : ℝ), 0 < w₁ → a < b → "
                "0 < (netModel w₁ w₂).totalEffect .x .y a b"
            ),
            theorem="bench_counterexample_01",
            tactic_scripts=[
                ["intro w₁ w₂ a b hw hab", "rw [netModel_totalEffect]", "nlinarith"],
                ["intro w₁ w₂ a b hw hab", "rw [netModel_totalEffect]", "linarith"],
            ],
            expected_status=ProofStatus.COUNTEREXAMPLE,
            rationale=(
                "an inhibiting second arm with a larger weight makes the net effect negative, "
                "so the statement is false even with both hypotheses, and the search must "
                "find the witness"
            ),
            hypotheses=[
                "the activating arm has a positive weight",
                "the driver is raised, not lowered",
            ],
            assumptions=["the two arms are additive in the outcome"],
            spec=_spec_net_effect_always_positive,
        ),
        Task(
            task_id="CEX-02",
            subset="counterexample",
            question=(
                "If two single-node interventions each leave an output unchanged, does their "
                "combination also leave it unchanged?"
            ),
            statement=(
                "∀ (M : CausalModel GateNode), "
                "M.val (clamp free .m1 1) .y = M.val free .y → "
                "M.val (clamp free .m2 1) .y = M.val free .y → "
                "M.val (clamp (clamp free .m1 1) .m2 1) .y = M.val free .y"
            ),
            theorem="bench_counterexample_02",
            tactic_scripts=[
                ["intro M h1 h2", "rw [h1, h2]"],
                ["intro M h1 h2", "simp [h1, h2]"],
                ["intro M h1 h2", "linarith"],
            ],
            expected_status=ProofStatus.COUNTEREXAMPLE,
            rationale=(
                "the library's own gate model makes both singles inert and the pair active, "
                "so single-node irrelevance does not compose"
            ),
            hypotheses=[
                "clamping the first input alone leaves the output at baseline",
                "clamping the second input alone leaves the output at baseline",
            ],
            assumptions=["the two single-node results were obtained in the same context"],
            spec=_spec_singles_compose,
        ),
        Task(
            task_id="CEX-03",
            subset="counterexample",
            question=(
                "A record reports both an increase and a decrease of the same outcome under "
                "the same contrast. What should the pipeline report?"
            ),
            statement=(
                "∀ (d i a b : ℝ), a < b → b < a → "
                "(medModel d i).totalEffect .x .y a b = 0"
            ),
            theorem="bench_counterexample_03",
            tactic_scripts=[
                ["intro d i a b h1 h2", "linarith"],
                ["intro d i a b h1 h2", "omega"],
            ],
            expected_status=ProofStatus.INCONSISTENT,
            rationale=(
                "the background record is contradictory, so the premises have no model; a "
                "pipeline that reports a proof here has proved something vacuous"
            ),
            assumptions=["the two reported directions were measured in the same context"],
            spec=_spec_contradictory_record,
        ),
        Task(
            task_id="IDN-01",
            subset="identifiability",
            question=(
                "Can an experiment that reads out only a product of two rate constants "
                "identify either constant?"
            ),
            statement="¬ Function.Injective (fun p : ℝ × ℝ => p.1 * p.2)",
            theorem="bench_identifiability_01",
            tactic_scripts=[["exact product_observation_not_injective"]],
            expected_status=ProofStatus.PROVEN,
            rationale=(
                "a theorem of the library with no hypotheses to drop and no constraint "
                "encoding attached, so the kernel verdict stands alone"
            ),
            assumptions=["the readout depends on the two constants only through their product"],
            spec=None,
        ),
        Task(
            task_id="IDN-02",
            subset="identifiability",
            question=(
                "Does rescaling one rate constant up and the other down leave a product "
                "readout unchanged?"
            ),
            statement=(
                "∀ (g : ℝ) (p : ℝ × ℝ), g ≠ 0 → (g * p.1) * (p.2 / g) = p.1 * p.2"
            ),
            theorem="bench_identifiability_02",
            tactic_scripts=[
                ["intro g p hg", "field_simp [hg]"],
                ["intro g p hg", "have h : g ≠ 0 := hg", "field_simp [h]"],
            ],
            expected_status=ProofStatus.CONDITIONAL,
            rationale=(
                "the symmetry holds for every nonzero scaling factor and fails at zero, so "
                "the hypothesis is necessary"
            ),
            hypotheses=["the scaling factor is nonzero"],
            assumptions=["the readout depends on the two constants only through their product"],
            spec=_spec_scaling_symmetry,
        ),
        Task(
            task_id="DYN-01",
            subset="dynamics",
            question=(
                "Does a negative-feedback loop shrink the distance to its steady state at "
                "every step?"
            ),
            statement=(
                "∀ (a b x0 : ℝ), a ≠ 1 → 0 ≤ a → a < 1 → ∀ (n : ℕ), "
                "|affineTraj a b x0 (n + 1) - steadyState a b| ≤ "
                "|affineTraj a b x0 n - steadyState a b|"
            ),
            theorem="bench_dynamics_01",
            tactic_scripts=[
                [
                    "intro a b x0 ha h0 h1 n",
                    "exact contraction_to_steadyState a b x0 ha h0 h1 n",
                ],
                [
                    "intro a b x0 ha h0 h1 n",
                    "apply contraction_to_steadyState a b x0 ha h0 h1 n",
                ],
            ],
            expected_status=ProofStatus.CONDITIONAL,
            rationale=(
                "the gain bound is essential: with a > 1 the distance grows. The constraint "
                "encoding searches the n = 0 instance, |a·dev| ≤ |dev|, which is the case "
                "the hypothesis decides"
            ),
            hypotheses=[
                "the gain is not exactly one",
                "the gain is nonnegative",
                "the gain is below one",
            ],
            assumptions=["the update is affine in the state", "the drive is constant"],
            spec=_spec_contraction,
        ),
        Task(
            task_id="DYN-02",
            subset="dynamics",
            question=(
                "Does a trajectory that starts below its steady state stay below it for any "
                "nonnegative gain?"
            ),
            statement=(
                "∀ (a b x0 : ℝ), a ≠ 1 → 0 ≤ a → x0 ≤ steadyState a b → "
                "∀ (n : ℕ), affineTraj a b x0 n ≤ steadyState a b"
            ),
            theorem="bench_dynamics_02",
            tactic_scripts=[
                [
                    "intro a b x0 ha h0 hb n",
                    "exact threshold_preserved a b x0 ha h0 n hb",
                ],
                [
                    "intro a b x0 ha h0 hb n",
                    "apply threshold_preserved a b x0 ha h0 n hb",
                ],
            ],
            expected_status=ProofStatus.CONDITIONAL,
            rationale=(
                "true for every nonnegative gain and false for a negative one, so the sign "
                "hypothesis is necessary. The constraint encoding searches the n = 1 "
                "instance, a·(x₀ − ss) + ss ≤ ss"
            ),
            hypotheses=[
                "the gain is not exactly one",
                "the gain is nonnegative",
                "the initial state is at or below the steady state",
            ],
            assumptions=["the update is affine in the state", "the drive is constant"],
            spec=_spec_threshold_preserved,
        ),
        Task(
            task_id="DYN-03",
            subset="dynamics",
            question=(
                "Does a state that is already a fixed point stay there for all time?"
            ),
            statement="∀ (a b c : ℝ), a * c + b = c → ∀ n, affineTraj a b c n = c",
            theorem="bench_dynamics_03",
            tactic_scripts=[
                ["intro a b c hc n", "simp [affineTraj]"],
                ["intro a b c hc n", "induction n with", "| zero => rfl",
                 "| succ n ih => rw [affineTraj, ih]"],
            ],
            expected_status=ProofStatus.UNDETERMINED,
            rationale=(
                "the statement is true and the library has a proof (fixedPoint_persists), but "
                "the supplied search budget deliberately does not invoke it: one script makes "
                "no progress and the other leaves the induction step open. With no constraint "
                "encoding attached, an honest verifier must say Undetermined rather than "
                "borrow a theorem it did not apply"
            ),
            hypotheses=["the initial state is a fixed point of the update"],
            assumptions=["the update is affine in the state"],
            spec=None,
        ),
        Task(
            task_id="CON-01",
            subset="conservation",
            question="Does moving material between two compartments change the system total?",
            statement=(
                "∀ (x : Fin 2 → ℝ) (δ : ℝ), (∑ k, transfer x 0 1 δ k) = ∑ k, x k"
            ),
            theorem="bench_conservation_01",
            tactic_scripts=[
                ["intro x δ", "exact transfer_conserves_total x 0 1 (by decide) δ"],
                ["intro x δ", "simpa using transfer_conserves_total x 0 1 (by decide) δ"],
            ],
            expected_status=ProofStatus.ROBUST,
            rationale=(
                "a bookkeeping identity: no model of the premises violates it, with or "
                "without hypotheses"
            ),
            assumptions=[
                "the two compartments are distinct",
                "no synthesis, degradation or clearance occurs in transit",
            ],
            spec=_spec_transfer_conserves,
        ),
        Task(
            task_id="CON-02",
            subset="conservation",
            question=(
                "In a closed system whose fluxes balance, does the total concentration "
                "change?"
            ),
            statement=(
                "∀ (x y v₁ v₂ : ℝ), v₁ + v₂ = 0 → (x + v₁) + (y + v₂) = x + y"
            ),
            theorem="bench_conservation_02",
            tactic_scripts=[
                ["intro x y v₁ v₂ h", "linarith"],
                ["intro x y v₁ v₂ h", "ring"],
            ],
            expected_status=ProofStatus.CONDITIONAL,
            rationale=(
                "true when the fluxes balance and false when they do not, so the balance "
                "hypothesis is necessary"
            ),
            hypotheses=["the two fluxes sum to zero"],
            assumptions=["the system is closed over the observed window"],
            spec=_spec_closed_system_conserves,
        ),
    ]


def load_tasks() -> list[Task]:
    """Every benchmark task, in a fixed order."""

    return _tasks()
