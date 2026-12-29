import json
import sys
from pathlib import Path

import pytest

from biolib.authority.connectors import check_rhea_parents
from biolib.evidence.assessment import AXES, audit, compare, evaluate, historical_model
from biolib.knowledge.worker import KnowledgeWorker, WorkerConfig

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from public_feed import export
from research_index import enrich


def test_release_derivation_and_withdrawal():
    data = json.loads((ROOT / "web/data/snapshot.json").read_text(encoding="utf8"))
    index = {"graph": data["graph"]}
    enrich(index, data, ROOT)
    research = index["research"]
    assert research["model"]["wt"] == 1 and research["model"]["pko"] is None
    assert research["result"] == "supported"
    assert len(research["geo"]["wt"]["dmso"]) == 3
    assert evaluate(research["model"], {"wt": dict(padj=.02, log2FC=-1, log2TPM=-1)}) == "contradicted"
    assert evaluate(research["model"], {"wt": dict(padj=1, log2FC=1, log2TPM=1)}) == "inconclusive"
    assert len([n for n in index["graph"]["nodes"] if n["type"] == "paper"]) == 69
    assert len([n for n in index["graph"]["nodes"] if n["type"] == "claim"]) == 19
    assert any(b["ids"] == ["CLM-0004","CLM-0001"] for b in research["blocked"])
    assert historical_model([r for r in data["claims"]["items"] if r["claim_id"] != "CLM-0001"]) is None


def test_conflict_and_competing_paths():
    def edge(a, b, k, down=False):
        return dict({x:"known" for x in AXES}, subject=a, object=b, claim_id=f"c{k}", pmid=str(k),
                    review_status="reviewed", intervention="i", comparator="control", outcome=b,
                    evidence_type="experimental", relation="inhibits" if down else "activates",
                    effect_direction="decrease" if down else "increase")
    x, y = edge("A","B",1), edge("A","B",2,True)
    assert compare(x,y) == "conflict"
    assert compare(x,dict(y,dose="other")) == "different_context"
    assert compare(x,dict(y,dose=None)) == "unknown_context"
    assert compare(x,dict(y,outcome="protein")) == "different_endpoint"
    assert compare(x,dict(y,effect_direction="no_change")) == "null_difference"
    result = audit([x, edge("B","C",3), edge("A","D",4), edge("D","C",5,True)])
    row, = result["composed"]
    assert row["opposing"] and row["net"] is None and row["path_sign"] is None
    assert not audit([x,edge("B","C",1)])["composed"]
    assert not audit([dict(x,evidence_type="observational"),edge("B","C",3)])["composed"]


def test_withdrawals_survive_bootstrap_and_feed_is_scoped(store, fake_runner):
    w = KnowledgeWorker(store, WorkerConfig(ROOT, ROOT / "evidence"), runner=fake_runner)
    w.bootstrap()
    store.retract_claim("CLM-0001",reason="private-test")
    w.bootstrap()
    discovery = w._load_discovery_store()
    assert {c.claim_id for c in discovery.find(subject="p53",object="CDKN1A")} == {"CLM-0015"}
    assert all("CLM-0001" not in b.supporting_claims for b in discovery.bridges)
    store.heartbeat("private-test",status="idle",pid=123,host="private-test",started_at=w.started_at)
    for n,key in enumerate(("private-test","p53_mdm2_feedback")):
        store.save_paper(dict(source="pubmed",source_id=str(123+n),pmid=str(123+n),
                              query_key=key,title="title"+str(n),abstract="private-test"))
    feed = export(store.path)
    assert not feed["benchmark_active"] and feed["withdrawn"] == 1
    assert "private-test" not in json.dumps(feed)
    assert [p["title"] for p in feed["papers"]] == ["title1"]


def test_rhea_rest_requires_matching_equations_and_participants():
    records = [dict(record_type="reaction", normalized=dict(rhea_id="RHEA:1", definition="A = B", equation="CHEBI:1 = CHEBI:2"))]
    raw = b"Reaction identifier\tEquation\tChEBI identifier\nRHEA:1\tA = B\tCHEBI:1;CHEBI:2\n"
    assert check_rhea_parents(records, lambda _: raw) == 1
    for change in (raw.replace(b"CHEBI:2",b"CHEBI:3"),raw.replace(b"A = B",b"B = A"),raw[:10]):
        with pytest.raises(ValueError):
            check_rhea_parents(records, lambda _: change)
