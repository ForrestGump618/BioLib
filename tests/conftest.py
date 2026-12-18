from __future__ import annotations

from pathlib import Path

import pytest

from biolib.knowledge.store import KnowledgeStore
from biolib.reasoning.lean import LeanResult


ROOT = Path(__file__).resolve().parents[1]


class FakeLeanRunner:
    """Deterministic kernel stand-in for unit/integration tests, never used for claims of proof."""

    host = None

    def __init__(self, ok: bool = True, axioms: list[str] | None = None):
        self.ok = ok
        self.axioms = axioms if axioms is not None else ["propext", "Classical.choice", "Quot.sound"]
        self.calls: list[tuple[str, str]] = []

    def verify(self, source: str, theorem: str) -> LeanResult:
        self.calls.append((theorem, source))
        if self.ok:
            return LeanResult(ok=True, axioms=list(self.axioms), elapsed=0.01, stdout=f"'{theorem}' depends on axioms: [{', '.join(self.axioms)}]")
        return LeanResult(ok=False, errors=["synthetic test rejection"], detail="synthetic test rejection", elapsed=0.01)

    def available(self) -> bool:
        return self.ok


@pytest.fixture
def store(tmp_path: Path) -> KnowledgeStore:
    return KnowledgeStore(tmp_path / "workspace.sqlite3")


@pytest.fixture
def fake_runner() -> FakeLeanRunner:
    return FakeLeanRunner()


def minimal_claim_dict(**overrides):
    data = {
        "claim_id": "CLM-9001",
        "subject": "A",
        "relation": "activates",
        "object": "B",
        "intervention": "test intervention",
        "comparator": "test comparator",
        "outcome": "test outcome",
        "species": "Homo sapiens",
        "experimental_model": "cell culture",
        "measurement": "A activates B in the assay.",
        "effect_direction": "increase",
        "evidence_type": "experimental",
        "pmid": "12345678",
        "source_location": "PubMed abstract",
        "review_status": "pending_verification",
        "limitations": ["abstract only"],
    }
    data.update(overrides)
    return data
