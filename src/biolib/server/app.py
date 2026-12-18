"""FastAPI read-only surface over the live knowledge workspace.

There are deliberately no POST/PUT/DELETE endpoints. Public responses are allow-list views:
private candidates and extracted claims never cross this boundary. Reasoners run only inside
the separately deployed worker, which consumes internally generated jobs rather than user
supplied code, queries or proof scripts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .. import __version__
from ..axioms import AXIOM_LAYER_ORDER
from ..knowledge.store import KnowledgeStore
from ..knowledge.formalize import DERIVED_THEOREMS


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _age_seconds(value: Optional[str], now: datetime) -> Optional[float]:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return max(0.0, (now - parsed).total_seconds())


def create_app(
    store: KnowledgeStore,
    *,
    allowed_origins: Optional[list[str]] = None,
    stale_after_seconds: int = 1500,
) -> FastAPI:
    app = FastAPI(
        title="BioLib public read-only API",
        version=__version__,
        description=(
            "Read-only view of the BioLib knowledge workspace. Formal proofs are conditional on encoded assumptions; "
            "empirical observations remain pending unless independently reviewed. No write or proof-execution endpoint exists."
        ),
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    origins = allowed_origins or [
        "https://forrestgump618.github.io",
        "http://127.0.0.1:4321",
        "http://127.0.0.1:8787",
        "http://localhost:4321",
        "http://localhost:8787",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def api_cache_control(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def overview() -> dict[str, Any]:
        now = _now()
        counts = store.counts()
        workers = []
        for worker in store.list_workers():
            age = _age_seconds(worker["last_seen"], now)
            alive = worker["status"] != "stopped" and age is not None and age <= stale_after_seconds
            workers.append({**worker, "age_seconds": round(age or 0, 1), "alive": alive})
        worker = workers[0] if workers else None
        return {
            "service": "BioLib Phase II",
            "version": __version__,
            "generated_at": now.isoformat(timespec="seconds"),
            "status": "ok",
            "counts": counts,
            "jobs": store.job_counts(),
            "worker": worker,
            "workers": workers,
            "knowledge_layers": store.count_knowledge_layers(),
            "authority": store.authority_counts(),
            "crawl": store.crawl_states(),
            "last_event": (store.recent_events(limit=1) or [None])[0],
            "last_theory_tick": store.get_meta("last_theory_tick"),
            "last_theory_summary": store.get_meta("last_theory_summary"),
            "disclaimer": "Kernel verification concerns formal statements under encoded assumptions, not empirical validation of a biological model.",
            "api_mode": "read-only; no arbitrary proof execution; candidates are private until reviewed",
        }

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        info = overview()
        return {"status": "ok", "version": info["version"], "generated_at": info["generated_at"], "worker_alive": bool(info["worker"] and info["worker"]["alive"])}

    @app.get("/api/overview")
    def get_overview() -> dict[str, Any]:
        return overview()

    @app.get("/api/papers")
    def papers(limit: int = Query(20, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
        rows = store.list_papers(limit=limit, offset=offset, public_only=True)
        for row in rows:
            # The UI can expand the abstract; we also keep the record size bounded.
            row["abstract"] = row.get("abstract") or ""
        return {"total": store.counts()["papers"], "items": rows}

    @app.get("/api/papers/{paper_id}")
    def paper(paper_id: int) -> dict[str, Any]:
        row = store.get_paper(paper_id)
        if row is None or row.get("source") not in ("pubmed", "europepmc", "crossref"):
            raise HTTPException(status_code=404, detail="paper not found")
        return row

    @app.get("/api/claims")
    def claims(limit: int = Query(50, ge=1, le=300), public_only: bool = Query(True)) -> dict[str, Any]:
        # The public route ignores attempts to reveal workspace-only claims.
        rows = store.list_claims(limit=limit, public_only=True)
        return {"items": rows, "count": len(rows), "review_policy": "Only explicitly public reviewed or curated-source records are returned."}

    @app.get("/api/theorems")
    def theorems(limit: int = Query(300, ge=1, le=500), offset: int = Query(0, ge=0)) -> dict[str, Any]:
        rows = store.list_theorems(verified_only=True, limit=limit, offset=offset)
        counts = store.counts()
        return {
            "items": rows,
            "returned": len(rows),
            "verified_total": counts["theorems_verified"],
            "source_total": counts["theorems_source"],
            "derived_total": counts["theorems_derived"],
            "registry_total": counts["theorems_total"],
            "verification_policy": "Only declarations accepted by the kernel with standard axioms are marked verified; derived entries include generated source and dependencies.",
        }

    @app.get("/api/axioms")
    def axioms(layer: Optional[str] = Query(None)) -> dict[str, Any]:
        if layer is not None and layer not in AXIOM_LAYER_ORDER:
            raise HTTPException(status_code=400, detail=f"unknown layer; expected one of {list(AXIOM_LAYER_ORDER)}")
        items = store.list_knowledge_items(layer=layer, public_only=True, limit=1000)
        counts = store.count_knowledge_layers()
        return {"items": items, "counts": {name: counts.get(name, 0) for name in AXIOM_LAYER_ORDER}, "layers": list(AXIOM_LAYER_ORDER)}

    @app.get("/api/candidates")
    def candidates(limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
        items = store.list_candidates(public_only=True, limit=limit)
        for item in items:
            item["structured_review"] = store.get_candidate_review(item["id"])
        counts = store.counts()
        return {
            "items": items,
            "returned": len(items),
            "approved_public": counts["public_candidates"],
            "private_held": counts["candidates"] - counts["public_candidates"],
            "policy": "Workspace candidates are private by default. Only separately reviewed candidates appear here; proof status and empirical status remain independent.",
        }

    @app.get("/api/conjectures")
    def conjectures(limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
        items = store.list_candidates(public_only=True, limit=limit)
        open_items = [item for item in items if item["proof_status"] in ("Undetermined", "Conditional", "Counterexample", "Inconsistent")]
        return {"items": open_items, "count": len(open_items)}

    @app.get("/api/graph")
    def graph() -> dict[str, Any]:
        candidates = store.list_candidates(public_only=True, limit=500)
        claims = {item["claim_id"]: item for item in store.list_claims(limit=1000, public_only=True)}
        theorems = {item["lean_name"]: item for item in store.list_theorems(verified_only=True, limit=500)}
        nodes: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []
        edge_set: set[tuple[str, str, str]] = set()

        def add_edge(source: str, target: str, relation: str) -> None:
            key = (source, target, relation)
            if key not in edge_set:
                edge_set.add(key)
                edges.append({"source": source, "target": target, "relation": relation})

        def add_theorem(name: str) -> None:
            item = theorems.get(name)
            if item is None:
                return
            node_id = "theorem:" + name
            if node_id not in nodes:
                nodes[node_id] = {"id": node_id, "type": "theorem", "label": item["statement"] or name, "lean_name": name, "origin": item["origin"], "verified": item["kernel_verified"]}
            for dependency in item.get("dependencies") or []:
                if dependency in theorems:
                    add_theorem(dependency)
                    add_edge(node_id, "theorem:" + dependency, "depends_on")

        for candidate in candidates:
            node_id = "candidate:" + candidate["id"]
            nodes[node_id] = {"id": node_id, "type": "candidate", "label": candidate["statement"], "status": candidate["proof_status"], "empirical_status": candidate["empirical_status"], "pattern": candidate["pattern_id"]}
            for claim_id in candidate.get("evidence") or []:
                claim = claims.get(claim_id)
                if claim is not None:
                    claim_node = "claim:" + claim_id
                    nodes[claim_node] = {"id": claim_node, "type": "claim", "label": f"{claim['subject']} {claim['relation']} {claim['object']}", "claim_id": claim_id, "review_status": claim["review_status"], "source": claim.get("paper")}
                    add_edge(node_id, claim_node, "supported_by")
                    continue
                authority_item = store.get_authority_record(claim_id, include_payload=False)
                if authority_item is not None:
                    authority_node = "authority:" + claim_id
                    nodes[authority_node] = {"id": authority_node, "type": "authority", "label": authority_item["name"], "source": authority_item["source"], "source_record_id": authority_item["source_record_id"], "version": authority_item["source_version"], "license": authority_item["license_name"]}
                    add_edge(node_id, authority_node, "encoded_from_authority")
            for link in candidate.get("theorem_links") or []:
                name = link["lean_name"]
                if name in theorems:
                    add_theorem(name)
                    add_edge(node_id, "theorem:" + name, link["relation"])
        return {"nodes": list(nodes.values()), "edges": edges, "public_candidates": len(candidates)}

    @app.get("/api/activity")
    def activity(limit: int = Query(40, ge=1, le=200)) -> dict[str, Any]:
        return {"items": store.recent_events(limit=limit, public_only=True)}

    @app.get("/api/authority")
    def authority(
        source: Optional[str] = Query(None),
        record_type: Optional[str] = Query(None),
        limit: int = Query(50, ge=1, le=500),
        offset: int = Query(0, ge=0),
    ) -> dict[str, Any]:
        items = store.list_authority_records(source=source, record_type=record_type, limit=limit, offset=offset)
        return {
            "summary": store.authority_counts(),
            "items": items,
            "imports": store.list_source_imports(limit=30),
            "policy": "External curated databases are labeled separately from BioLib formalizations and BioLib-derived candidates. Each record retains original ID, release, evidence type, literature identifiers when supplied, licence and source URL.",
        }

    @app.get("/api/authority/{record_id:path}")
    def authority_record(record_id: str) -> dict[str, Any]:
        item = store.get_authority_record(record_id, include_payload=False)
        if item is None:
            raise HTTPException(status_code=404, detail="authoritative record not found")
        return item

    return app


__all__ = ["create_app"]
