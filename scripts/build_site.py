"""Build a versioned static explorer. Serve web/ directly for a single-file data fallback."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
SITE = ROOT / "web"
PARTS = ("candidates", "theorems", "claims", "papers", "authority", "activity", "axioms")
BATCHES = {"pathway_batch", "reaction_slice", "causal_subset"}


def verify_records(data: dict, root: Path = ROOT) -> None:
    """Check consistency with the archived audit, without reporting a new Lean run."""
    audit = json.loads((root / "docs/source_axiom_audit.json").read_text(encoding="utf-8"))
    catalog = json.loads((root / "docs/theorem_catalog.json").read_text(encoding="utf-8"))
    locations = {t["lean_name"]: (t["source_file"], t["source_line"]) for t in catalog["theorems"]}
    snapshot_sources: set[str] = set()
    for t in data["theorems"]["items"]:
        name = t["lean_name"]
        if t["origin"] == "source":
            loc = (t["source_path"], t["source_line"])
            if loc != locations.get(name) or not re.fullmatch(r"BioLib/\w+/\w+\.lean", loc[0]):
                raise ValueError(f"Catalog location mismatch: {name}")
            source = (root / loc[0]).read_text(encoding="utf-8")
            if not re.search(r"\btheorem\s+(?:\w+\.)*" + re.escape(name.split(".")[-1]) + r"(?:\s|$)", source.splitlines()[loc[1] - 1]):
                raise ValueError(f"Declaration not at catalog location: {name}")
            if set(t["axioms"]) != set(audit["axioms_by_theorem"][name]):
                raise ValueError(f"Audit mismatch: {name}")
            snapshot_sources.add(name)
        elif t["origin"] == "derived":
            source = t["proof_source"]
        else:
            raise ValueError(f"Unknown proof origin: {name}")
        if not (source and t["kernel_verified"] is True and
                t["verified_hash"] == t["source_hash"] == hashlib.sha256(source.encode()).hexdigest()):
            raise ValueError(f"Unverified or stale source: {name}")
    if snapshot_sources != set(locations) or snapshot_sources != set(audit["axioms_by_theorem"]):
        raise ValueError("Catalog, snapshot and recorded audit have different source declarations")

    records = {f"{prefix}:{item[key]}" for section, prefix, key in (
        ("authority", "authority", "id"), ("claims", "claim", "claim_id"),
        ("theorems", "theorem", "lean_name"), ("candidates", "candidate", "id"),
    ) for item in data[section]["items"]}
    nodes = {node["id"] for node in data["graph"]["nodes"]}
    edges = {(edge["source"], edge["target"]) for edge in data["graph"]["edges"]}
    if not nodes <= records or any(a not in nodes or b not in nodes for a, b in edges):
        raise ValueError("Graph contains an unresolved record")
    for row in data["candidates"]["items"]:
        source = f"candidate:{row['id']}"
        refs = [("claim:" if "claim:" + key in records else "authority:") + key for key in row["evidence"]]
        refs += ["theorem:" + link["lean_name"] for link in row["theorem_links"] if link["lean_name"] != row["lean_theorem"]]
        if row["visibility"] != "public" or row["review_status"] != "reviewed" or not refs:
            raise ValueError(f"Missing public review or references: {source}")
        if any((source, ref) not in edges for ref in refs):
            raise ValueError(f"Missing evidence chain: {source}")


def attach_titles(papers: list[dict], titles: dict) -> int:
    """仅按公开原题精确匹配；译名只用于阅读和检索，不改变证据或审核字段。"""
    count = 0
    for paper in papers:
        # 与 Echo 同步，仅去除物种拉丁名的斜体标签，原始题名与证据保持原样。
        value = titles.get(re.sub(r"</?i>", "", paper.get("title") or "", flags=re.I))
        if (isinstance(value, str) and 1 <= len(value) <= 250
                and re.search(r"[\u3400-\u9fff]", value)
                and not re.search(r"[<>\x60@]|https?:|sk-|ghp_", value, re.I)):
            paper["title_zh"] = value
            count += 1
    return count


def build(out: Path, site: Path = SITE, titles_file: Path | None = None, assets: Path | None = None) -> None:
    data = json.loads((site / "data/snapshot.json").read_text(encoding="utf-8"))
    verify_records(data)
    if titles_file is not None and titles_file.is_file():
        try:
            titles = json.loads(titles_file.read_text(encoding="utf-8"))
            if isinstance(titles, dict):
                print("BioLib static translations:", attach_titles(data["papers"]["items"], titles))
        except (OSError, ValueError):
            print("Title index unavailable, keeping original paper titles")
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(exist_ok=True)

    def asset(path: str, raw: bytes) -> str:
        filename = Path(path)
        digest = hashlib.sha256(raw).hexdigest()[:16]
        target = filename.with_stem(f"{filename.stem}-{digest}")
        (out / target).write_bytes(raw)
        return "./" + target.as_posix()

    def bundle(name: str, obj: dict) -> str:
        return asset(f"data/{name}.json", json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode())

    index = {key: data[key] for key in ("snapshot_format", "fetched_at", "graph")}
    # 首页和证据链只携带公开审阅状态、来源、假设和结论。证明源码随详情一起加载。
    from research_index import enrich
    enrich(index, data, ROOT)
    index["overview"] = {key: data["overview"].get(key) for key in (
        "generated_at", "status", "knowledge_layers", "worker", "crawl", "jobs"
    )}
    index["candidates"] = {"preview": True, "items": []}
    for row in data["candidates"]["items"]:
        preview = {key: row.get(key) for key in (
            "id", "statement", "result_kind", "visibility", "review_status", "assumptions",
            "failure_condition", "proof_status", "empirical_status", "pattern_id"
        )}
        preview["structured_review"] = {key: row["structured_review"][key] for key in (
            "decision", "reviewer", "checks", "candidate_id"
        )}
        metadata = (row.get("ir") or {}).get("source_record") or {}
        preview["ir"] = {"source_record": {key: metadata.get(key) for key in ("source", "source_record_id")}}
        index["candidates"]["items"].append(preview)
    index["parts"] = {key: bundle(key, data[key]) for key in PARTS}
    index["sizes"] = {key: len(data[key]["items"]) for key in PARTS}
    index["sizes"]["batch"] = sum(row["record_type"] in BATCHES for row in data["authority"]["items"])
    index["sizes"]["papersTotal"] = data["papers"]["total"]
    html = (site / "index.html").read_text(encoding="utf-8")
    path = bundle("index", index)
    html = html.replace("./data/snapshot.json", path)
    html = html.replace("</title>", f'</title>\n    <link rel="preload" as="fetch" crossorigin="anonymous" href="{path}">')
    for filename in ("assets/app.js", "assets/style.css", "assets/logo.svg"):
        source = assets / Path(filename).name if assets and not filename.endswith(".svg") else site / filename
        html = html.replace("./" + filename, asset(filename, source.read_bytes()))
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"BioLib | {index['fetched_at']} | {index['sizes']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--titles", type=Path)
    parser.add_argument("--assets", type=Path)
    args = parser.parse_args()
    build(ROOT / "dist", titles_file=args.titles, assets=args.assets)
