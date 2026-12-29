"""Loading, validating and querying the evidence base."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from pydantic import ValidationError

from .schema import (
    BridgeAssumption,
    Claim,
    Context,
    ContextMismatch,
    ReviewStatus,
    context_mismatches,
    contexts_compatible,
    unresolved_context_fields,
)


@dataclass
class ValidationIssue:
    """A problem found while validating an evidence directory."""

    path: str
    message: str
    severity: str = "error"


@dataclass
class Combination:
    """The verdict on combining two claims."""

    allowed: bool
    mismatches: list[ContextMismatch] = field(default_factory=list)
    bridges: list[str] = field(default_factory=list)
    reason: str = ""


class EvidenceStore:
    """An in-memory evidence base with the indexes the discovery engine needs."""

    def __init__(self, claims: Iterable[Claim], bridges: Iterable[BridgeAssumption]):
        self._claims: dict[str, Claim] = {}
        for claim in claims:
            if claim.claim_id in self._claims:
                raise ValueError(f"duplicate claim_id {claim.claim_id}")
            self._claims[claim.claim_id] = claim
        self._bridges: dict[str, BridgeAssumption] = {}
        for bridge in bridges:
            if bridge.bridge_id in self._bridges:
                raise ValueError(f"duplicate bridge_id {bridge.bridge_id}")
            self._bridges[bridge.bridge_id] = bridge

    # ------------------------------------------------------------------ loading

    @classmethod
    def from_dir(cls, root: Path) -> "EvidenceStore":
        """Load ``claims/`` and ``bridges/`` from an evidence directory."""

        root = Path(root)
        claims: list[Claim] = []
        bridges: list[BridgeAssumption] = []
        claims_dir = root / "claims"
        bridges_dir = root / "bridges"
        if claims_dir.is_dir():
            for path in sorted(claims_dir.glob("*.json")):
                payload = json.loads(path.read_text(encoding="utf-8"))
                items = payload if isinstance(payload, list) else [payload]
                claims.extend(Claim.model_validate(item) for item in items)
        if bridges_dir.is_dir():
            for path in sorted(bridges_dir.glob("*.json")):
                payload = json.loads(path.read_text(encoding="utf-8"))
                items = payload if isinstance(payload, list) else [payload]
                bridges.extend(BridgeAssumption.model_validate(item) for item in items)
        return cls(claims, bridges)

    # ------------------------------------------------------------------ queries

    @property
    def claims(self) -> list[Claim]:
        return list(self._claims.values())

    @property
    def bridges(self) -> list[BridgeAssumption]:
        return list(self._bridges.values())

    def claim(self, claim_id: str) -> Claim:
        return self._claims[claim_id]

    def entities(self) -> set[str]:
        out: set[str] = set()
        for claim in self._claims.values():
            out.add(claim.subject)
            out.add(claim.object)
        return out

    def by_entity(self, entity: str) -> list[Claim]:
        return [
            c for c in self._claims.values() if c.subject == entity or c.object == entity
        ]

    def find(
        self,
        subject: Optional[str] = None,
        relation: Optional[str] = None,
        object: Optional[str] = None,
    ) -> list[Claim]:
        out = []
        for claim in self._claims.values():
            if subject is not None and claim.subject != subject:
                continue
            if relation is not None and claim.relation != relation:
                continue
            if object is not None and claim.object != object:
                continue
            out.append(claim)
        return out

    def reviewed_claims(self) -> list[Claim]:
        return [c for c in self._claims.values() if c.review_status is ReviewStatus.reviewed]

    # ------------------------------------------------------------------ contexts

    def _bridge_covers(self, bridge: BridgeAssumption, a: Context, b: Context) -> bool:
        """Whether a bridge licenses exactly the mismatches between two contexts.

        The bridge's own contexts declare which fields it spans and between which values.
        A pair of claims is covered only when its mismatch set is exactly the set the bridge
        declares, so a bridge never silently licenses a difference it does not mention.
        """
        actual = context_mismatches(a, b)
        if not actual:
            return False
        declared = {
            (m.field, m.source, m.target)
            for m in context_mismatches(bridge.source_context, bridge.target_context)
        }
        actual_set = {(m.field, m.source, m.target) for m in actual}
        reversed_declared = {(field, target, source) for field, source, target in declared}
        return actual_set == declared or actual_set == reversed_declared

    def _bridges_covering(self, a: Context, b: Context) -> list[BridgeAssumption]:
        """Reviewed bridges that span exactly the mismatches between two contexts."""

        out = []
        for bridge in self._bridges.values():
            if bridge.review_status is not ReviewStatus.reviewed:
                continue
            if not set(bridge.supporting_claims) <= self._claims.keys():
                continue
            if self._bridge_covers(bridge, a, b):
                out.append(bridge)
        return out

    def combine(self, a: Claim, b: Claim) -> Combination:
        """Decide whether two claims may be used together in one derivation.

        Compatible contexts combine directly. Incompatible contexts combine only through a
        reviewed bridge that links exactly these two contexts. Anything else is refused,
        and the refusal names the field that blocks it.
        """

        if a.dose != b.dose:
            return Combination(allowed=False, reason="dose mismatch or missing comparator dose")
        unresolved = unresolved_context_fields(a.context(), b.context())
        if unresolved:
            return Combination(
                allowed=False,
                reason=(
                    "refused: unknown context is not evidence of equality; "
                    f"unspecified field(s): {', '.join(unresolved)}"
                ),
            )
        mismatches = context_mismatches(a.context(), b.context())
        if not mismatches:
            return Combination(allowed=True, reason="contexts agree on every shared field")
        bridges = self._bridges_covering(a.context(), b.context())
        if bridges:
            return Combination(
                allowed=True,
                mismatches=mismatches,
                bridges=[br.bridge_id for br in bridges],
                reason=(
                    "contexts differ, but a reviewed bridge links exactly these two contexts"
                ),
            )
        fields = ", ".join(
            f"{m.field} ({m.source!r} vs {m.target!r})" for m in mismatches
        )
        return Combination(
            allowed=False,
            mismatches=mismatches,
            reason=f"refused: no reviewed bridge covers the mismatch on {fields}",
        )

    # ------------------------------------------------------------------ validation

    def validate(self) -> list[ValidationIssue]:
        """Structural checks that the schema alone cannot express."""

        issues: list[ValidationIssue] = []
        for bridge in self._bridges.values():
            for cid in bridge.supporting_claims:
                if cid not in self._claims:
                    issues.append(
                        ValidationIssue(
                            path=f"bridges/{bridge.bridge_id}",
                            message=f"supporting claim {cid} does not exist",
                        )
                    )
            if not contexts_compatible(bridge.source_context, bridge.target_context):
                continue
            issues.append(
                ValidationIssue(
                    path=f"bridges/{bridge.bridge_id}",
                    message="bridge links two compatible contexts, which needs no bridge",
                    severity="warning",
                )
            )
        for claim in self._claims.values():
            if claim.review_status is ReviewStatus.reviewed and not (claim.doi or claim.pmid):
                issues.append(
                    ValidationIssue(
                        path=f"claims/{claim.claim_id}",
                        message="a reviewed claim must carry a DOI or a PMID",
                    )
                )
        return issues


def validate_directory(root: Path) -> list[ValidationIssue]:
    """Validate every JSON file in an evidence directory.

    Schema violations are reported per file rather than raised, so that one malformed
    record does not hide the rest of the base.
    """

    root = Path(root)
    issues: list[ValidationIssue] = []
    for subdir, model in (("claims", Claim), ("bridges", BridgeAssumption)):
        directory = root / subdir
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                issues.append(ValidationIssue(path=str(path), message=f"invalid JSON: {exc}"))
                continue
            items = payload if isinstance(payload, list) else [payload]
            for index, item in enumerate(items):
                try:
                    model.model_validate(item)
                except ValidationError as exc:
                    issues.append(
                        ValidationIssue(
                            path=f"{path}[{index}]",
                            message="; ".join(
                                f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                                for err in exc.errors()
                            ),
                        )
                    )
    try:
        store = EvidenceStore.from_dir(root)
    except (ValidationError, ValueError) as exc:
        issues.append(ValidationIssue(path=str(root), message=str(exc)))
        return issues
    issues.extend(store.validate())
    return issues
