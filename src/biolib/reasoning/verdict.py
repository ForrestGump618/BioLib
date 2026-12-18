"""How a kernel verdict and two constraint searches combine into a proof status.

The rule is deliberately asymmetric: the solver can only ever *downgrade* or *characterise*
a result, never upgrade one. A status of ``PROVEN``, ``ROBUST`` or ``CONDITIONAL`` requires
the Lean kernel to have accepted the statement; nothing else can produce those three.

Both the discovery engine and the benchmark call :func:`decide_status`, so the benchmark
measures exactly the semantics the engine ships with rather than a parallel copy of them.
"""

from __future__ import annotations

from typing import Optional

from .smt import SearchOutcome
from .status import ProofStatus

#: The statuses that assert a positive verification. Only the kernel can produce them.
VERIFIED_STATUSES = frozenset(
    {ProofStatus.PROVEN, ProofStatus.ROBUST, ProofStatus.CONDITIONAL}
)


def decide_status(
    lean_ok: bool,
    necessity: Optional[SearchOutcome],
    refutation: Optional[SearchOutcome],
    searched: bool,
) -> ProofStatus:
    """Combine the kernel verdict with the two searches into a single status.

    ``necessity``
        the search for a model that violates the conclusion *without* the statement's own
        hypotheses. A hit means the hypotheses are doing real work.
    ``refutation``
        the same search *with* the hypotheses included. A hit means the statement is false
        even as stated, which outranks everything else.
    ``searched``
        whether a constraint search was run at all. Without one, a kernel verdict can only
        be ``PROVEN``; with one that found nothing, it is ``ROBUST``.
    """

    if refutation is not None and refutation.status == "counterexample":
        return ProofStatus.COUNTEREXAMPLE
    if not lean_ok:
        return ProofStatus.UNDETERMINED
    hypotheses_necessary = necessity is not None and necessity.status == "counterexample"
    if hypotheses_necessary:
        return ProofStatus.CONDITIONAL

    # ``ROBUST`` is a positive claim about the whole encoded model family. It requires
    # both an exact no-counterexample result with the hypotheses present and an exact
    # no-counterexample result for necessity (the hypotheses are not load-bearing). An
    # UNKNOWN result, a timeout, a missing search, or a merely finite search that explored
    # some candidates is not evidence of robustness. In those cases the kernel verdict is
    # still recorded, but only as ``PROVEN``; it is never promoted to ``ROBUST``.
    exact_no_counterexample = (
        refutation is not None
        and refutation.status == "no_counterexample"
        and necessity is not None
        and necessity.status == "no_counterexample"
    )
    if searched and exact_no_counterexample:
        return ProofStatus.ROBUST
    return ProofStatus.PROVEN
