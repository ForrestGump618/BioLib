#!/usr/bin/env python3
"""Fail a release on local-only files or on an operator-supplied private term list.

The private term list is never stored in this repository. Supply it through
``--patterns-file`` (one literal or regex per line) or ``BIOLIB_PRIVACY_DENYLIST``.
The scanner never echoes a matched secret/term; reports contain only hashed identifiers.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {".git", ".venv", ".venv-server", ".lake", "__pycache__", ".pytest_cache", ".biolib_probe", "state"}
TEXT_SUFFIXES = {".py", ".md", ".json", ".jsonl", ".toml", ".lean", ".html", ".css", ".js", ".yml", ".yaml", ".txt", ".cff", ".sh", ""}
MAX_BYTES = 5_000_000


def candidate_files(root: Path) -> list[Path]:
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in EXCLUDED_DIRS or part.endswith(".egg-info") for part in rel.parts):
            continue
        if (root / "web" / ".qa") in path.parents:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if path.stat().st_size > MAX_BYTES:
            continue
        files.append(path)
    return files


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--patterns-file", type=Path, default=None)
    args = parser.parse_args()
    root = args.root.resolve()
    patterns_path = args.patterns_file
    if patterns_path is None and os.environ.get("BIOLIB_PRIVACY_DENYLIST"):
        patterns_path = Path(os.environ["BIOLIB_PRIVACY_DENYLIST"])
    patterns: list[tuple[str, re.Pattern[str]]] = []
    if patterns_path is not None:
        for number, line in enumerate(patterns_path.read_text(encoding="utf-8").splitlines(), start=1):
            value = line.strip()
            if not value or value.startswith("#"):
                continue
            patterns.append((hashlib.sha256(value.encode()).hexdigest()[:10], re.compile(value, re.IGNORECASE)))
    failures: list[str] = []
    files = candidate_files(root)
    for path in files:
        rel = path.relative_to(root)
        if "local-evidence" in rel.parts or path.name.endswith((".local.json", ".local.md")) or path.name.endswith(".sqlite3"):
            failures.append(f"local-only path present: {rel}")
        if not path.suffix and path.name not in (".gitignore", "LICENSE"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for digest, pattern in patterns:
            if pattern.search(text):
                failures.append(f"denylisted pattern {digest} matched in {rel}")
    print(f"privacy scan: {len(files)} public-tree text candidates, {len(patterns)} optional pattern(s), {len(failures)} finding(s)")
    for failure in failures:
        print("  " + failure)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
