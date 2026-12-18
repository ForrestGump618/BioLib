"""BioLib — a formal foundation for biological discovery.

The package is organised in layers that mirror the Lean library:

``biolib.evidence``
    Structured, versioned, traceable claims, contexts and explicit context bridges.
``biolib.reasoning``
    The two interfaces to the outside world that can actually settle a question: the Lean
    kernel (proof) and a constraint solver (satisfiability and countermodels).
``biolib.discovery``
    The engine that proposes candidate conclusions rather than waiting to be asked.
``biolib.cases``
    Retrospective case studies, each built only from verified literature facts.
``biolib.benchmark``
    A scientific-reasoning benchmark with experimental-level information masking.

A proof in this package means "this conclusion follows from these assumptions". It never
means "this is true of a real cell". The two are tracked separately, in
``biolib.reasoning.status``.
"""

__version__ = "0.2.0"
