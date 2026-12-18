#!/usr/bin/env python3
"""Validate that the static explorer contains a real, public-only API snapshot."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", type=Path, default=ROOT / "web")
    args = parser.parse_args()
    site = args.site
    for name in ("index.html", "assets/app.js", "assets/style.css", "assets/logo.svg", "data/snapshot.json"):
        path = site / name
        if not path.is_file() or path.stat().st_size == 0:
            raise SystemExit(f"missing/empty site asset: {name}")
    snap = json.loads((site / "data/snapshot.json").read_text(encoding="utf-8"))
    assert snap["snapshot_format"] == 1
    assert snap["source_api"].startswith("http")
    assert snap["fetched_at"] and snap["overview"]["generated_at"]
    assert snap["overview"]["status"] == "ok"
    assert snap["overview"]["counts"]["papers"] > 0, "real backend snapshot must contain crawled papers"
    assert snap["overview"]["counts"]["theorems_verified"] >= 93
    assert snap["overview"]["worker"]["alive"] is True or snap["overview"]["jobs"]["running"] == 0
    theorems = snap["theorems"]["items"]
    assert len(theorems) >= 93 and all(item["kernel_verified"] for item in theorems)
    assert all(item["origin"] in ("source", "derived") for item in theorems)
    candidates = snap["candidates"]["items"]
    public_evidence = {item["claim_id"] for item in snap["claims"]["items"]}
    assert snap["candidates"]["returned"] == len(candidates)
    for item in candidates:
        assert item["review_status"] == "reviewed" and item["visibility"] == "public"
        assert set(item["evidence"]) <= public_evidence, "public candidate references non-public evidence"
        assert item["proof_source"] and "sorryAx" not in item["lean_axioms"]
    axioms = snap["axioms"]
    assert set(axioms["layers"]) == set(axioms["counts"]) and len(axioms["layers"]) == 7
    assert snap["graph"]["edges"] and snap["graph"]["nodes"]
    html = (site / "index.html").read_text(encoding="utf-8")
    for url in (
        "https://forrestgump618.github.io/",
        "https://forrestgump618.github.io/ai4s-medicine-hot/",
        "https://forrestgump618.github.io/clinical-evidence-radar/",
        "https://github.com/ForrestGump618/BioLib",
    ):
        assert url in html, f"missing network link {url}"
    js = (site / "assets/app.js").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+https?://", html, re.IGNORECASE), "site must not require external script CDN"
    assert "snapshot.json" in js
    print(
        "site check OK:",
        f"papers={snap['overview']['counts']['papers']}",
        f"claims_public={snap['claims']['count']}",
        f"candidates={len(candidates)}",
        f"theorems={len(theorems)}",
        f"nodes={len(snap['graph']['nodes'])}",
        f"edges={len(snap['graph']['edges'])}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
