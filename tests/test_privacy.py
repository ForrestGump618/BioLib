from __future__ import annotations

import json
import re

from conftest import ROOT


def test_only_allowlisted_public_case_and_claim_files_are_shipped():
    registry = json.loads((ROOT / "evidence" / "cases.json").read_text(encoding="utf-8"))
    assert {item["case_id"] for item in registry["cases"]} == {"p53-mdm2", "p53-mouse", "p53-cross-context"}
    files = sorted(path.name for path in (ROOT / "evidence" / "claims").glob("*.json"))
    assert files == ["p53_human.json", "p53_mouse.json"]
    assert sorted(path.name for path in (ROOT / "evidence" / "bridges").glob("*.json")) == ["p53_context_bridges.json"]


def test_every_shipped_evidence_record_has_traceable_public_source_and_no_review_promotion():
    for path in sorted((ROOT / "evidence" / "claims").glob("*.json")):
        for claim in json.loads(path.read_text(encoding="utf-8")):
            assert claim["review_status"] == "pending_verification"
            assert claim["source_location"] == "PubMed abstract"
            assert claim.get("doi") or claim.get("pmid")
            assert claim["limitations"]
            assert claim["species"] in {"Homo sapiens", "Mus musculus"}


def test_no_private_evidence_paths_or_local_overrides_are_present_in_public_tree():
    excluded = {".git", ".venv", ".lake", "__pycache__", ".pytest_cache"}
    bad = []
    for path in ROOT.rglob("*"):
        if any(part in excluded for part in path.parts):
            continue
        if "local-evidence" in path.parts or path.name.endswith(".local.json") or path.name.endswith(".local.md"):
            bad.append(str(path.relative_to(ROOT)))
    assert bad == []
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    for expected in ("local-evidence/", "*.local.json", ".biolib_private/", ".lake/", ".venv/"):
        assert expected in ignore


def test_case_registry_code_contains_no_embedded_biological_case_payloads():
    source = (ROOT / "src" / "biolib" / "cases.py").read_text(encoding="utf-8")
    assert "load_registry" in source and "cases.json" in source
    assert not re.search(r"CASES\s*:\s*dict", source)
    assert "abstract-level" not in source
    # Evidence content must live in JSON files, not executable module constants.
    assert "claim_file=" not in source.replace("claim_files=", "")
