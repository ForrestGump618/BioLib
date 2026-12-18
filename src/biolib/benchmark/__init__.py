"""BioProof: a benchmark for formal status reporting.

The benchmark asks one question: does a pipeline report the correct *formal* status for a
statement whose formal status is already known? It is not a measure of biological prediction
accuracy and contains no experimental data.
"""

from .arms import (
    ARMS,
    Arm,
    ArmResult,
    FullArm,
    GraphOnlyArm,
    LeanOnlyArm,
    MaskedTask,
    RandomBaselineArm,
    SolverOnlyArm,
    build_arms,
)
from .metrics import (
    METRIC_NOTES,
    METRICS,
    ArmReport,
    Disagreement,
    compute_metrics,
    find_disagreements,
)
from .runner import DISCLAIMER, BenchmarkReport, run_benchmark
from .tasks import SUBSETS, Spec, Task, load_tasks

__all__ = [
    "ARMS",
    "DISCLAIMER",
    "METRICS",
    "METRIC_NOTES",
    "SUBSETS",
    "Arm",
    "ArmReport",
    "ArmResult",
    "BenchmarkReport",
    "Disagreement",
    "FullArm",
    "GraphOnlyArm",
    "LeanOnlyArm",
    "MaskedTask",
    "RandomBaselineArm",
    "SolverOnlyArm",
    "Spec",
    "Task",
    "build_arms",
    "compute_metrics",
    "find_disagreements",
    "load_tasks",
    "run_benchmark",
]
