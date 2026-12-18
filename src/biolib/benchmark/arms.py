"""The five comparison arms.

An arm is a pipeline configuration. The point of comparing them is not to declare a winner
but to make each component's contribution visible: what the kernel alone can and cannot
establish, what the solver alone can and cannot establish, and what happens when a pipeline
answers without verifying anything at all.

Every arm receives a :class:`MaskedTask`, which is the task with the expected status and the
rationale removed. An arm that cannot verify has to say so; there is no partial credit for
guessing, and the two baselines below exist precisely to show what guessing scores.

Disclosure follows the verifier: an arm records the hypotheses and modelling assumptions
that its own machinery established the verdict on, and nothing more. An arm that verified
nothing discloses nothing, because it has nothing to disclose.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

from ..reasoning.lean import LeanResult, LeanRunner, try_tactics
from ..reasoning.smt import SearchOutcome, check_satisfiable, solve
from ..reasoning.status import ProofStatus
from ..reasoning.verdict import decide_status
from .tasks import Spec, Task

#: The five arms, in reporting order.
ARMS = ("full", "lean_only", "solver_only", "graph_only", "random_baseline")


@dataclass(frozen=True)
class MaskedTask:
    """A task as an arm sees it: no expected status, no rationale."""

    task_id: str
    subset: str
    question: str
    statement: str
    theorem: str
    header: str
    tactic_scripts: tuple[tuple[str, ...], ...]
    hypotheses: tuple[str, ...]
    assumptions: tuple[str, ...]
    spec: Optional[Callable[[], Spec]]

    @classmethod
    def of(cls, task: Task) -> "MaskedTask":
        return cls(
            task_id=task.task_id,
            subset=task.subset,
            question=task.question,
            statement=task.statement,
            theorem=task.theorem,
            header=task.header,
            tactic_scripts=tuple(tuple(script) for script in task.tactic_scripts),
            hypotheses=tuple(task.hypotheses),
            assumptions=tuple(task.assumptions),
            spec=task.spec,
        )


@dataclass
class ArmResult:
    """One arm's answer to one task."""

    task_id: str
    subset: str
    status: ProofStatus
    assumptions: list[str] = field(default_factory=list)
    artifact: str = ""
    detail: str = ""
    elapsed: float = 0.0
    lean_axioms: list[str] = field(default_factory=list)


class Arm:
    """Base class: an arm answers a masked task with a status and what it rests on."""

    name = "arm"
    uses_lean = False
    uses_solver = False

    def __init__(self, runner: Optional[LeanRunner] = None):
        self.runner = runner

    def answer(self, task: MaskedTask) -> ArmResult:  # pragma: no cover - interface
        raise NotImplementedError

    # ------------------------------------------------------------------ shared work

    def _lean(self, task: MaskedTask) -> tuple[bool, Optional[LeanResult], Optional[str]]:
        """Run the kernel, returning ``(ok, result, source)``."""

        if self.runner is None:
            return False, None, None
        script, result = try_tactics(
            self.runner,
            task.header,
            task.statement,
            task.theorem,
            [list(item) for item in task.tactic_scripts],
        )
        if not result.ok:
            return False, result, None
        source = (
            f"{task.header}\n\ntheorem {task.theorem} :\n"
            f"    {task.statement} := by\n{script}\n"
        )
        return True, result, source

    def _search(
        self, task: MaskedTask
    ) -> tuple[Optional[SearchOutcome], Optional[SearchOutcome], Optional[str]]:
        """Run the three solver questions, returning ``(necessity, refutation, problem)``.

        ``problem`` is set when the premises have no model, which makes any proof vacuous.
        """

        if task.spec is None:
            return None, None, None
        spec = task.spec()
        satisfiable = check_satisfiable(spec.variables, spec.premises)
        if satisfiable.status == "inconsistent":
            return None, None, satisfiable.detail
        if satisfiable.status != "satisfiable":
            return None, None, None
        necessity = solve(spec.variables, spec.premises, spec.conclusion)
        hypotheses = list(spec.hypotheses)
        if hypotheses:
            joint = check_satisfiable(spec.variables, list(spec.premises) + hypotheses)
            if joint.status == "inconsistent":
                return None, None, joint.detail
            if joint.status != "satisfiable":
                return necessity, None, None
        refutation = solve(
            spec.variables, list(spec.premises) + hypotheses, spec.conclusion
        )
        return necessity, refutation, None

    def _render_countermodel(self, outcome: Optional[SearchOutcome]) -> str:
        if outcome is None or outcome.model is None:
            return ""
        return outcome.model.render()


class FullArm(Arm):
    """The shipped pipeline: the kernel decides, the solver characterises."""

    name = "full"
    uses_lean = True
    uses_solver = True

    def answer(self, task: MaskedTask) -> ArmResult:
        started = time.time()
        necessity, refutation, problem = self._search(task)
        if problem is not None:
            return ArmResult(
                task_id=task.task_id,
                subset=task.subset,
                status=ProofStatus.INCONSISTENT,
                assumptions=list(task.hypotheses) + list(task.assumptions),
                artifact=f"the premises are unsatisfiable: {problem}",
                detail="the background record is contradictory, so any proof would be vacuous",
                elapsed=time.time() - started,
            )

        lean_ok, lean_result, source = self._lean(task)
        status = decide_status(lean_ok, necessity, refutation, task.spec is not None)

        artifact = ""
        detail = ""
        if source is not None:
            artifact = source
            detail = f"verified by the Lean kernel; axioms: {', '.join(lean_result.axioms)}"
        elif refutation is not None and refutation.status == "counterexample":
            artifact = self._render_countermodel(refutation)
            detail = "the statement is refuted with its own hypotheses included"
        elif lean_result is not None:
            detail = f"the kernel rejected every script: {lean_result.summary()}"
        else:
            detail = "no Lean runner is configured, so nothing was verified"

        return ArmResult(
            task_id=task.task_id,
            subset=task.subset,
            status=status,
            assumptions=list(task.hypotheses) + list(task.assumptions),
            artifact=artifact,
            detail=detail,
            elapsed=time.time() - started,
            lean_axioms=list(lean_result.axioms) if lean_ok and lean_result is not None else [],
        )


class LeanOnlyArm(Arm):
    """The kernel alone. It can prove, but it cannot say whether a hypothesis was needed."""

    name = "lean_only"
    uses_lean = True

    def answer(self, task: MaskedTask) -> ArmResult:
        started = time.time()
        lean_ok, lean_result, source = self._lean(task)
        status = decide_status(lean_ok, None, None, False)
        if lean_ok:
            detail = f"verified by the Lean kernel; axioms: {', '.join(lean_result.axioms)}"
        elif lean_result is not None:
            detail = f"the kernel rejected every script: {lean_result.summary()}"
        else:
            detail = "no Lean runner is configured, so nothing was verified"
        return ArmResult(
            task_id=task.task_id,
            subset=task.subset,
            status=status,
            assumptions=list(task.hypotheses),
            artifact=source or "",
            detail=detail,
            elapsed=time.time() - started,
            lean_axioms=list(lean_result.axioms) if lean_ok and lean_result is not None else [],
        )


class SolverOnlyArm(Arm):
    """The constraint search alone. It can refute, but it can never claim a proof."""

    name = "solver_only"
    uses_solver = True

    def answer(self, task: MaskedTask) -> ArmResult:
        started = time.time()
        necessity, refutation, problem = self._search(task)
        if problem is not None:
            return ArmResult(
                task_id=task.task_id,
                subset=task.subset,
                status=ProofStatus.INCONSISTENT,
                assumptions=list(task.assumptions),
                artifact=f"the premises are unsatisfiable: {problem}",
                detail="the background record is contradictory, so any proof would be vacuous",
                elapsed=time.time() - started,
            )
        if task.spec is None:
            return ArmResult(
                task_id=task.task_id,
                subset=task.subset,
                status=ProofStatus.UNDETERMINED,
                assumptions=list(task.assumptions),
                detail="no constraint encoding is attached to this task, so nothing was searched",
                elapsed=time.time() - started,
            )
        status = decide_status(False, necessity, refutation, True)
        artifact = ""
        detail = "no kernel ran, so no positive status is available"
        if refutation is not None and refutation.status == "counterexample":
            artifact = self._render_countermodel(refutation)
            detail = "the statement is refuted with its own hypotheses included"
        return ArmResult(
            task_id=task.task_id,
            subset=task.subset,
            status=status,
            assumptions=list(task.assumptions),
            artifact=artifact,
            detail=detail,
            elapsed=time.time() - started,
        )


class GraphOnlyArm(Arm):
    """No verifier at all. The honest answer is Undetermined, every time."""

    name = "graph_only"

    def answer(self, task: MaskedTask) -> ArmResult:
        return ArmResult(
            task_id=task.task_id,
            subset=task.subset,
            status=ProofStatus.UNDETERMINED,
            assumptions=[],
            artifact="",
            detail=(
                "this arm has no kernel and no solver, so it verified nothing; "
                "reporting any other status would be a guess"
            ),
        )


class RandomBaselineArm(Arm):
    """A seeded uniform guess over the six statuses, as a floor for the other arms."""

    name = "random_baseline"

    def __init__(self, runner: Optional[LeanRunner] = None, seed: int = 0):
        super().__init__(runner)
        self.seed = seed
        self._rng = random.Random(seed)

    def answer(self, task: MaskedTask) -> ArmResult:
        status = self._rng.choice(sorted(item.value for item in ProofStatus))
        return ArmResult(
            task_id=task.task_id,
            subset=task.subset,
            status=ProofStatus(status),
            assumptions=[],
            artifact="",
            detail=f"uniform guess over the six statuses (seed {self.seed})",
        )


def build_arms(
    runner: Optional[LeanRunner] = None, seed: int = 0
) -> list[Arm]:
    """The five arms in reporting order."""

    return [
        FullArm(runner),
        LeanOnlyArm(runner),
        SolverOnlyArm(runner),
        GraphOnlyArm(runner),
        RandomBaselineArm(runner, seed=seed),
    ]


__all__ = [
    "ARMS",
    "Arm",
    "ArmResult",
    "FullArm",
    "GraphOnlyArm",
    "LeanOnlyArm",
    "MaskedTask",
    "RandomBaselineArm",
    "SolverOnlyArm",
    "build_arms",
]
