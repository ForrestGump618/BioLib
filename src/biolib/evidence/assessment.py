"""Directional evidence audit. No changes to publication/review status."""
from collections import defaultdict
from itertools import combinations

AXES = ("species", "tissue", "cell_type", "cell_state", "disease", "experimental_model", "dose", "time_window")
SIGNS = {"activates": 1, "inhibits": -1}
DIRECTIONS = {"increase": 1, "decrease": -1, "no_change": 0}


def compare(a, b):
    for key in ("subject", "object", "intervention", "comparator", "outcome"):
        if not a.get(key) or a[key] != b.get(key):
            return "different_endpoint"
    if any(a.get(k) and b.get(k) and a[k] != b[k] for k in AXES):
        return "different_context"
    if any(not a.get(k) or not b.get(k) for k in AXES):
        return "unknown_context"
    x, y = (DIRECTIONS.get(r.get("effect_direction")) for r in (a, b))
    if None in (x, y):
        return "unknown_direction"
    return "consistent" if x == y else "null_difference" if 0 in (x, y) else "conflict"


def sign(row):
    direction = SIGNS.get(row["relation"])
    if direction and direction == DIRECTIONS.get(row.get("effect_direction")) and row.get("evidence_type") == "experimental":
        return direction


def audit(rows):
    """Keep possible paths separate from admissible ones. Require independent sources."""
    by_subject, pairs, paths = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in rows:
        by_subject[row["subject"]].append(row)
        pairs[row["subject"], row["object"]].append(row)
    conflicts = []
    for group in pairs.values():
        for a, b in combinations(group, 2):
            result = compare(a, b)
            if result in ("conflict", "null_difference"):
                conflicts.append([a["claim_id"], b["claim_id"], result])
    blocked = []
    for a in rows:
        if not sign(a):
            continue
        for b in by_subject.get(a["object"], ()):
            if not sign(b) or b["object"] == a["subject"]:
                continue
            ids = [a["claim_id"], b["claim_id"]]
            missing = [k for k in AXES if not a.get(k) or not b.get(k)]
            mismatch = [k for k in AXES if a.get(k) and b.get(k) and a[k] != b[k]]
            if missing or mismatch or not a.get("pmid") or not b.get("pmid") or a["pmid"] == b["pmid"] or (
                    a.get("doi") and a["doi"].lower() == (b.get("doi") or "").lower()):
                blocked.append(dict(ids=ids, missing=missing, mismatch=mismatch))
                continue
            # Same spelling alone does not establish equality of measured variables.
            if a["outcome"] != b["subject"] or any(r["review_status"] != "reviewed" for r in (a, b)):
                blocked.append(dict(ids=ids, reason="semantic_review"))
                continue
            key = (a["subject"], b["object"], b["outcome"], a["intervention"], a["comparator"],
                   *(a[k] for k in AXES))
            paths[key].append((ids, sign(a) * sign(b)))
    composed = []
    for key, group in paths.items():
        signs = {s for _, s in group}
        # Even unanimous observed paths do not identify the net effect.
        composed.append(dict(subject=key[0], target=key[1], paths=group, net=None,
                             path_sign=next(iter(signs)) if len(signs) == 1 else None,
                             opposing=len(signs) > 1, direct_record=bool(pairs.get(key[:2]))))
    return dict(blocked=blocked, conflicts=conflicts, composed=composed)


def historical_model(rows):
    """Fixed two-paper benchmark. The dosing and transfer assumptions are external."""
    expected = {"CLM-0004": ("14704432", "MDM2 antagonist", "p53"),
                "CLM-0001": ("8242752", "p53", "CDKN1A")}
    facts = {r["claim_id"]: r for r in rows if r["claim_id"] in expected}
    if set(facts) != set(expected):
        return None
    for key, triple in expected.items():
        row = facts[key]
        if (row["pmid"], row["subject"], row["object"]) != triple or row["species"] != "Homo sapiens" or not sign(row):
            return None
    return {"wt": sign(facts["CLM-0004"]) * sign(facts["CLM-0001"]), "pko": None,
            "ids": list(expected), "cutoff": 2004, "automatic_transfer": False}


def evaluate(model, observed):
    if not model:
        return "withdrawn"
    x = observed["wt"]
    if x["padj"] >= .05 or x["log2FC"] * x["log2TPM"] <= 0:
        return "inconclusive"
    return "supported" if x["log2FC"] * model["wt"] > 0 else "contradicted"
