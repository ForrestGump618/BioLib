"""Extend the static graph with identity links, never evidence inferred from co-mentions."""
import json
from itertools import combinations
from datetime import datetime, timezone
from biolib.evidence.assessment import audit, historical_model, evaluate


def enrich(index, data, root):
    claims = data["claims"]["items"]
    model = historical_model(claims)
    observed = json.loads((root / "docs/geo_replay.json").read_text(encoding="utf-8"))
    index["research"] = dict(audit(claims), model=model, geo=observed, result=evaluate(model, observed))
    index["built"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    graph = index["graph"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    edges = {(e["source"], e["target"], e["relation"]) for e in graph["edges"]}

    def node(kind, key, label):
        ref = kind + ":" + str(key)
        nodes.setdefault(ref, dict(id=ref, type=kind, label=label))
        return ref

    pmids = {}
    for paper in data["papers"]["items"]:
        ref = node("paper", paper["id"], paper["title"])
        if paper.get("pmid"):
            pmids[paper["pmid"]] = ref
            nodes[ref]["pmid"] = paper["pmid"]
    for claim in claims:
        ref = node("claim", claim["claim_id"], " · ".join(claim[k] for k in ("subject", "relation", "object")))
        pmid = claim.get("pmid")
        if pmid:
            paper = pmids.get(pmid) or node("pmid", pmid, "PMID " + pmid)
            edges.add((ref, paper, "reported_in"))
        for key in ("subject", "object"):
            term = claim[key]
            edges.add((ref, node("entity", term, term), "mentions"))
    for a, b in combinations(claims, 2):
        if (a["subject"], a["object"]) == (b["subject"], b["object"]) and a["species"] != b["species"] and a["effect_direction"] != b["effect_direction"]:
            edges.add(("claim:" + a["claim_id"], "claim:" + b["claim_id"], "different_context"))
    for row in data["authority"]["items"]:
        ref = "authority:" + row["id"]
        if ref not in nodes:
            continue
        for cite in row["original_literature"]:
            if cite.startswith("PMID:") and cite[5:].isdigit():
                target = pmids.get(cite[5:]) or node("pmid", cite[5:], cite)
                edges.add((ref, target, "reported_in"))
        if row["source"] == "signor":
            for field in ("source_entity", "target_entity"):
                name = row["normalized"][field]["name"]
                edges.add((ref, node("entity", name, name), "mentions"))
    for t in data["theorems"]["items"]:
        if t["origin"] == "derived":
            for dep in t["dependencies"]:
                if not any(r["lean_name"] == dep for r in data["theorems"]["items"]):
                    raise ValueError(dep)
                edges.add((node("theorem", t["lean_name"], t["lean_name"]),
                           node("theorem", dep, dep), "depends_on"))
    if model:
        case = node("benchmark", "GSE211244", "CDKN1A · HCT116 · GSE211244")
        for key in model["ids"]:
            edges.add((case, "claim:" + key, "model_input"))
        edges.add((case, node("theorem", "BioLib.PhaseIII.positive_edge_increases",
                              "正向调控的单调性"), "template"))
    for a, b, relation in index["research"]["conflicts"]:
        edges.add(("claim:" + a, "claim:" + b, relation))
    graph["nodes"] = list(nodes.values())
    graph["edges"] = [dict(source=a, target=b, relation=r) for a, b, r in sorted(edges)]
    print(f"Explorer graph: {len(nodes)} nodes, {len(edges)} links")
    if any(a not in nodes or b not in nodes for a, b, _ in edges):
        raise ValueError("unresolved research link")
