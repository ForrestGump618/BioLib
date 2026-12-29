"""Reconcile the cropped 2026-12-18 paper listing using public BioLib history only.

Run from a full clone. This one-time repair refuses different snapshots, missing or
conflicting versions and duplicate identifiers. It never reads a workspace DB.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from biolib.knowledge.store import KnowledgeStore  # noqa: E402

FILE = "web/data/snapshot.json"
REVISIONS = (
    "67726ce602c0015694819d7b505464a5bb19146a",
    "78d63d07b5a21a5d3c964181d342bcac1cd1356e",
    "90fd839067958b40d3ca5cd25dfb39f85f958935",
)


def validate_listing(papers: dict, versions: int) -> None:
    rows = papers["items"]
    if len(rows) != papers["total"] or sum(row["version"] - 1 for row in rows) != versions:
        raise ValueError("incomplete paper listing or inconsistent revision count")
    for key in ("id", "pmid", "doi", "content_hash"):
        values = [str(row[key]).casefold() for row in rows if row.get(key)]
        if len(set(values)) != len(rows):
            raise ValueError("missing or duplicate " + key)
    for row in rows:
        if row["source"] not in ("pubmed", "europepmc") or KnowledgeStore._paper_hash(row) != row["content_hash"]:
            raise ValueError(f"unexpected source or invalid paper hash at ID {row['id']}")


def reconcile() -> dict:
    data = json.loads((ROOT / FILE).read_text(encoding="utf-8"))
    current = data["papers"]
    selected = {}
    groups = []
    for revision in REVISIONS:
        old = json.loads(subprocess.check_output(["git", "show", f"{revision}:{FILE}"], cwd=ROOT))
        if old["source_api"] != data["source_api"] or old["fetched_at"] > data["fetched_at"]:
            raise ValueError("unexpected snapshot provenance")
        if not groups and (old["fetched_at"] != data["fetched_at"] or old["papers"]["total"] != current["total"]):
            raise ValueError("this repair applies only to the December 18 snapshot")
        ids = []
        for row in old["papers"]["items"]:
            key = row["id"]
            if key in selected:
                latest = selected[key]
                if (row["version"] > latest["version"] or row["pmid"] != latest["pmid"] or
                        row["version"] == latest["version"] and row["content_hash"] != latest["content_hash"]):
                    raise ValueError(f"ambiguous history for paper {key}")
                continue
            selected[key] = row
            ids.append(key)
        groups.append({"commit": revision, "captured_at": old["fetched_at"], "ids": ids})
    if any(selected.get(row["id"]) != row for row in current["items"]):
        raise ValueError("existing records changed, refusing to overwrite")
    papers = {"total": current["total"], "items": list(selected.values()), "public_exports": groups}
    validate_listing(papers, data["overview"]["counts"]["paper_versions"])
    return papers


if __name__ == "__main__":
    snapshot = ROOT / FILE
    content = json.loads(snapshot.read_text(encoding="utf-8"))
    content["papers"] = reconcile()
    snapshot.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\r\n")
    print("Reconciled", len(content["papers"]["items"]), "papers from three public exports.")
