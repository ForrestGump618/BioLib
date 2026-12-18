"""Data-driven discovery cases.

A case names a public question and the evidence files that may be used to study it. Case
metadata lives in ``evidence/cases.json`` and biological content lives only in public claim
files. No project-specific case names, questions, or claims are embedded in Python source.

The registry is deliberately strict: an unknown field, an invalid identifier, a path-like
claim filename, or a duplicate identifier is an error rather than something silently ignored.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from .evidence import BridgeAssumption, Claim, EvidenceStore

CASE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*\.json$")
_REQUIRED_FIELDS = {"case_id", "title", "question", "claim_files", "source"}
_ALLOWED_FIELDS = _REQUIRED_FIELDS | {"focus"}


@dataclass(frozen=True)
class Case:
    """A named slice of the public evidence base and the question asked about it."""

    case_id: str
    title: str
    question: str
    claim_files: tuple[str, ...]
    source: str
    focus: tuple[str, ...] = ()

    @property
    def claim_file(self) -> str:
        """The first claim file, retained as a convenient label for single-file cases."""

        return self.claim_files[0]


def _require_text(item: dict[str, Any], field: str, where: str) -> str:
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: {field} must be a non-empty string")
    return value.strip()


def _parse_case(item: Any, index: int) -> Case:
    where = f"cases[{index}]"
    if not isinstance(item, dict):
        raise ValueError(f"{where} must be an object")
    unknown = sorted(set(item) - _ALLOWED_FIELDS)
    missing = sorted(_REQUIRED_FIELDS - set(item))
    if unknown:
        raise ValueError(f"{where}: unknown field(s): {', '.join(unknown)}")
    if missing:
        raise ValueError(f"{where}: missing field(s): {', '.join(missing)}")

    case_id = _require_text(item, "case_id", where)
    if not CASE_ID_PATTERN.fullmatch(case_id):
        raise ValueError(f"{where}: invalid case_id {case_id!r}")

    raw_files = item["claim_files"]
    if not isinstance(raw_files, list) or not raw_files:
        raise ValueError(f"{where}: claim_files must be a non-empty list")
    claim_files: list[str] = []
    for filename in raw_files:
        if (
            not isinstance(filename, str)
            or Path(filename).name != filename
            or not _FILENAME_PATTERN.fullmatch(filename)
        ):
            raise ValueError(f"{where}: invalid claim filename {filename!r}")
        if filename in claim_files:
            raise ValueError(f"{where}: duplicate claim filename {filename!r}")
        claim_files.append(filename)

    focus = item.get("focus", [])
    if not isinstance(focus, list) or any(
        not isinstance(word, str) or not word.strip() for word in focus
    ):
        raise ValueError(f"{where}: focus must be a list of non-empty strings")

    return Case(
        case_id=case_id,
        title=_require_text(item, "title", where),
        question=_require_text(item, "question", where),
        claim_files=tuple(claim_files),
        source=_require_text(item, "source", where),
        focus=tuple(word.strip() for word in focus),
    )


def load_registry(root: Path) -> dict[str, Case]:
    """Load and validate the public case registry from ``root/cases.json``."""

    path = Path(root) / "cases.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"case registry not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid case registry JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("case registry must be a JSON object")
    if set(payload) != {"schema_version", "cases"}:
        raise ValueError("case registry must contain exactly schema_version and cases")
    if payload["schema_version"] != 1:
        raise ValueError("unsupported case registry schema_version")
    raw_cases = payload["cases"]
    if not isinstance(raw_cases, list):
        raise ValueError("cases must be a list")
    cases: dict[str, Case] = {}
    for index, item in enumerate(raw_cases):
        case = _parse_case(item, index)
        if case.case_id in cases:
            raise ValueError(f"duplicate case_id {case.case_id!r}")
        cases[case.case_id] = case
    return cases


def case_ids(root: Optional[Path] = None) -> tuple[str, ...]:
    """Every public case id, in a stable order."""

    return tuple(sorted(load_registry(Path(root or "evidence"))))


def load_case(case_id: str, root: Path) -> tuple[Case, EvidenceStore]:
    """Load one registered case as its own evidence store.

    Only the case's declared claim files are read, and only the bridges whose supporting
    claims are all present in those files are kept. A bridge that points at claims outside
    the case is not usable inside it, and keeping it would only produce dangling references.
    """

    registry = load_registry(root)
    if case_id not in registry:
        raise KeyError(f"unknown case {case_id!r}; known cases: {', '.join(sorted(registry))}")
    case = registry[case_id]
    root = Path(root)

    claims: list[Claim] = []
    for filename in case.claim_files:
        path = root / "claims" / filename
        payload = json.loads(path.read_text(encoding="utf-8"))
        items = payload if isinstance(payload, list) else [payload]
        claims.extend(Claim.model_validate(item) for item in items)
    present = {claim.claim_id for claim in claims}

    bridges: list[BridgeAssumption] = []
    bridges_dir = root / "bridges"
    if bridges_dir.is_dir():
        for bridge_path in sorted(bridges_dir.glob("*.json")):
            bridge_payload = json.loads(bridge_path.read_text(encoding="utf-8"))
            bridge_items = (
                bridge_payload if isinstance(bridge_payload, list) else [bridge_payload]
            )
            for item in bridge_items:
                bridge = BridgeAssumption.model_validate(item)
                if set(bridge.supporting_claims) <= present:
                    bridges.append(bridge)

    return case, EvidenceStore(claims, bridges)


def resolve_case(case_id: Optional[str], root: Optional[Path] = None) -> Optional[Case]:
    """Look up a case by id, or return ``None`` when no case was requested."""

    if case_id is None:
        return None
    registry = load_registry(Path(root or "evidence"))
    if case_id not in registry:
        raise KeyError(f"unknown case {case_id!r}; known cases: {', '.join(sorted(registry))}")
    return registry[case_id]
