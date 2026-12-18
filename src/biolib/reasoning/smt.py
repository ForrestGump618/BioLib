"""A constraint-solver mirror of the concrete causal model families.

The three families here mirror, symbol for symbol, the Lean definitions in
``BioLib/Causality/Models.lean``:

* :class:`MediationFamily` — ``medFree d i``
* :class:`ParallelFamily` — ``netFree w₁ w₂``
* :class:`GateFamily` — ``gateFree``

The mirror exists so that the engine can ask a second, independent question: *does a model
satisfying the premises and violating the conclusion exist?* Lean answers "every model
satisfies it"; the solver answers "here is one that does not". A conclusion that survives
both is genuinely robust, and one that survives only the first is a statement about a
particular model, not about the mechanism.

Everything here is over the rationals, so a countermodel is an exact object that can be
checked by hand — not a floating-point artefact.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import z3


class CountermodelFound(Exception):
    """Raised internally when a search succeeds; converted to a result by the caller."""


@dataclass(frozen=True)
class CounterModel:
    """A concrete model that satisfies the premises and violates the conclusion."""

    parameters: dict[str, str]
    witness: str
    description: str

    def render(self) -> str:
        params = ", ".join(f"{k} = {v}" for k, v in sorted(self.parameters.items()))
        return f"{self.description} [{params}]; {self.witness}"


@dataclass
class SearchOutcome:
    """What a countermodel search found."""

    status: str  # "counterexample" | "no_counterexample" | "inconsistent" | "unknown"
    model: Optional[CounterModel] = None
    detail: str = ""


def _fmt(value: z3.ExprRef) -> str:
    """Render a Z3 value exactly, as a rational where possible."""

    if z3.is_rational_value(value):
        return str(value)
    return str(value)


def solve(
    variables: dict[str, z3.ArithRef],
    premises: Sequence[z3.BoolRef],
    conclusion: z3.BoolRef,
) -> SearchOutcome:
    """Search for a model that satisfies ``premises`` and violates ``conclusion``.

    The conclusion is treated as something to be *violated*, so a quantified statement
    becomes an existence search over its free variables. That is exactly what a
    counterexample is, and it keeps the solver in a decidable fragment.
    """

    solver = z3.Solver()
    for premise in premises:
        solver.add(premise)

    premises_check = solver.check()
    if premises_check == z3.unsat:
        return SearchOutcome(
            status="inconsistent",
            detail="the premises have no model, so every conclusion would be vacuous",
        )
    if premises_check == z3.unknown:
        return SearchOutcome(
            status="unknown",
            detail="the solver could not decide whether the premises are satisfiable",
        )

    solver.add(z3.Not(conclusion))
    check = solver.check()
    if check == z3.unsat:
        return SearchOutcome(
            status="no_counterexample",
            detail="no model of the premises violates the conclusion in the searched fragment",
        )
    if check == z3.unknown:
        return SearchOutcome(status="unknown", detail="the solver could not decide")
    model = solver.model()
    params = {name: _fmt(model.eval(var, model_completion=True)) for name, var in variables.items()}
    return SearchOutcome(
        status="counterexample",
        model=CounterModel(parameters=params, witness="", description=""),
    )


def find_witness(
    variables: dict[str, z3.ArithRef],
    premises: Sequence[z3.BoolRef],
    conclusion: z3.BoolRef,
) -> SearchOutcome:
    """Search for a model that satisfies both ``premises`` and ``conclusion``.

    This is the mirror image of :func:`solve`: it looks for an existence witness rather than
    a refutation, which is what an existence claim needs.
    """

    solver = z3.Solver()
    for premise in premises:
        solver.add(premise)
    premises_check = solver.check()
    if premises_check == z3.unsat:
        return SearchOutcome(
            status="inconsistent",
            detail="the premises have no model, so no witness exists",
        )
    if premises_check == z3.unknown:
        return SearchOutcome(
            status="unknown",
            detail="the solver could not decide whether the premises are satisfiable",
        )
    solver.add(conclusion)
    check = solver.check()
    if check == z3.unsat:
        return SearchOutcome(
            status="no_witness",
            detail="no model of the premises satisfies the conclusion in the searched fragment",
        )
    if check == z3.unknown:
        return SearchOutcome(status="unknown", detail="the solver could not decide")
    model = solver.model()
    params = {name: _fmt(model.eval(var, model_completion=True)) for name, var in variables.items()}
    return SearchOutcome(
        status="witness",
        model=CounterModel(parameters=params, witness="", description=""),
    )


def check_satisfiable(
    variables: dict[str, z3.ArithRef], premises: Sequence[z3.BoolRef]
) -> SearchOutcome:
    """Check that a set of premises has a model at all.

    Contradictory premises make every conclusion provable and every prediction meaningless.
    This check runs before any proof search for exactly that reason.
    """

    solver = z3.Solver()
    for premise in premises:
        solver.add(premise)
    check = solver.check()
    if check == z3.sat:
        model = solver.model()
        params = {
            name: _fmt(model.eval(var, model_completion=True)) for name, var in variables.items()
        }
        return SearchOutcome(status="satisfiable", detail=str(params))
    if check == z3.unsat:
        return SearchOutcome(
            status="inconsistent",
            detail="the premises are contradictory; any conclusion would follow vacuously",
        )
    return SearchOutcome(status="unknown", detail="the solver could not decide")


class MediationFamily:
    """Symbolic mirror of ``BioLib.Causality.Models.medFree d i``.

    Node ``x`` is the driver, ``m`` follows ``x``, and ``y = d·x + i·m``. ``d`` is the direct
    path, ``i`` the mediated path.
    """

    def __init__(self, d: z3.ArithRef, i: z3.ArithRef):
        self.d = d
        self.i = i

    def m(self, x: z3.ArithRef, m_clamp: Optional[z3.ArithRef] = None) -> z3.ArithRef:
        return x if m_clamp is None else m_clamp

    def y(self, x: z3.ArithRef, m_clamp: Optional[z3.ArithRef] = None) -> z3.ArithRef:
        return self.d * x + self.i * self.m(x, m_clamp)

    def total_effect(self, a: z3.ArithRef, b: z3.ArithRef) -> z3.ArithRef:
        return self.y(b) - self.y(a)

    def natural_direct_effect(self, a: z3.ArithRef, b: z3.ArithRef) -> z3.ArithRef:
        return self.y(b, self.m(a)) - self.y(a)

    def natural_indirect_effect(self, a: z3.ArithRef, b: z3.ArithRef) -> z3.ArithRef:
        return self.y(b) - self.y(b, self.m(a))


class ParallelFamily:
    """Symbolic mirror of ``BioLib.Causality.Models.netFree w₁ w₂``.

    Both mediators follow ``x`` and ``y = w₁·m₁ + w₂·m₂``.
    """

    def __init__(self, w1: z3.ArithRef, w2: z3.ArithRef):
        self.w1 = w1
        self.w2 = w2

    def m1(self, x: z3.ArithRef, m1_clamp: Optional[z3.ArithRef] = None) -> z3.ArithRef:
        return x if m1_clamp is None else m1_clamp

    def m2(self, x: z3.ArithRef, m2_clamp: Optional[z3.ArithRef] = None) -> z3.ArithRef:
        return x if m2_clamp is None else m2_clamp

    def y(
        self,
        x: z3.ArithRef,
        m1_clamp: Optional[z3.ArithRef] = None,
        m2_clamp: Optional[z3.ArithRef] = None,
    ) -> z3.ArithRef:
        return self.w1 * self.m1(x, m1_clamp) + self.w2 * self.m2(x, m2_clamp)

    def total_effect(self, a: z3.ArithRef, b: z3.ArithRef) -> z3.ArithRef:
        return self.y(b) - self.y(a)

    def residual_with_m1_blocked(self, a: z3.ArithRef, b: z3.ArithRef) -> z3.ArithRef:
        """Effect of ``x`` on ``y`` while ``m₁`` is held at its value under ``a``."""

        return self.y(b, m1_clamp=a) - self.y(a, m1_clamp=a)

    def residual_with_m2_blocked(self, a: z3.ArithRef, b: z3.ArithRef) -> z3.ArithRef:
        return self.y(b, m2_clamp=a) - self.y(a, m2_clamp=a)


class GateFamily:
    """Symbolic mirror of ``BioLib.Causality.Models.gateFree``.

    The output is ``1`` exactly when both inputs are at the threshold ``1``.
    """

    def y(self, m1: z3.ArithRef, m2: z3.ArithRef) -> z3.ArithRef:
        both = z3.And(m1 == 1, m2 == 1)
        return z3.If(both, z3.RealVal(1), z3.RealVal(0))


class ThresholdGateFamily:
    """A family of two-input gates, parameterised by a threshold ``t``.

    The output is ``1`` when ``m₁ + m₂ ≥ t``. ``t = 2`` is an AND gate and ``t = 1`` an OR
    gate, so varying ``t`` varies whether a single input alone is enough. The family exists
    to answer a question the fixed gate cannot: *is there a model in which each single-node
    intervention is inert and the pair is not?*
    """

    def __init__(self, t: z3.ArithRef):
        self.t = t

    def y(self, m1: z3.ArithRef, m2: z3.ArithRef) -> z3.ArithRef:
        return z3.If(m1 + m2 >= self.t, z3.RealVal(1), z3.RealVal(0))


def mediation_variables() -> dict[str, z3.ArithRef]:
    """Fresh symbolic parameters for the mediation family, plus the intervention levels."""

    return {
        "d": z3.Real("d"),
        "i": z3.Real("i"),
        "a": z3.Real("a"),
        "b": z3.Real("b"),
    }


def parallel_variables() -> dict[str, z3.ArithRef]:
    return {
        "w1": z3.Real("w1"),
        "w2": z3.Real("w2"),
        "a": z3.Real("a"),
        "b": z3.Real("b"),
    }


def gate_variables() -> dict[str, z3.ArithRef]:
    return {"m1": z3.Real("m1"), "m2": z3.Real("m2")}


def threshold_gate_variables() -> dict[str, z3.ArithRef]:
    return {"t": z3.Real("t")}
