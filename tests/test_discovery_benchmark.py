from __future__ import annotations

import json

import pytest

from biolib.benchmark import ARMS, METRICS, run_benchmark
from biolib.benchmark.arms import ArmResult, MaskedTask
from biolib.benchmark.metrics import compute_metrics
from biolib.benchmark.tasks import SUBSETS, load_tasks
from biolib.discovery import DiscoveryEngine, EngineConfig, RankingWeights
from biolib.discovery.patterns import generate_candidates
from biolib.evidence import Claim, EvidenceStore
from biolib.reasoning.status import ProofStatus
from conftest import ROOT, minimal_claim_dict


def _complete_claim(claim_id: str, subject: str, obj: str):
    return minimal_claim_dict(
        claim_id=claim_id, subject=subject, object=obj, species="Homo sapiens", tissue="liver",
        cell_type="hepatocyte", cell_state="basal", disease="none", experimental_model="cell culture", time_window="24h",
    )


def test_unknown_public_context_blocks_old_automatic_composition():
    store = EvidenceStore.from_dir(ROOT / "evidence")
    candidates = generate_candidates(store)
    assert candidates == []
    combo = store.combine(store.claim("CLM-0001"), store.claim("CLM-0002"))
    assert not combo.allowed and "unknown context" in combo.reason and "tissue" in combo.reason
    assert any(bridge.review_status.value == "pending_review" for bridge in store.bridges)
    human = store.claim("CLM-0008")
    mouse = store.claim("CLM-0014")
    assert not store.combine(human, mouse).allowed


def test_discovery_without_lean_never_claims_verified_statuses():
    claims = [
        Claim.model_validate(_complete_claim("CLM-9001", "A", "B")),
        Claim.model_validate(_complete_claim("CLM-9002", "B", "C")),
    ]
    store = EvidenceStore(claims, [])
    engine = DiscoveryEngine(store, runner=None, config=EngineConfig(use_lean=False, use_solver=True))
    results = engine.discover()
    assert results and any(item.result.conclusion_id.startswith("CAND-downstream") for item in results)
    for item in results:
        assert item.result.proof_status in {ProofStatus.UNDETERMINED, ProofStatus.COUNTEREXAMPLE, ProofStatus.INCONSISTENT}
        assert item.result.lean_source is None
        assert item.result.empirical_status.value == "Untested"
    weights = RankingWeights().weights
    assert all(abs(item.total - sum(weights[name] * item.breakdown[name] for name in weights)) < 1e-9 for item in results)


def test_ranking_weights_must_sum_to_one_and_reject_unknown_dimensions():
    with pytest.raises(ValueError, match="weights must sum to 1"):
        RankingWeights({key: 2.0 for key in RankingWeights().weights})
    with pytest.raises(ValueError, match="unknown ranking dimensions"):
        RankingWeights({**RankingWeights().weights, "mystery": 0.01})
    with pytest.raises(ValueError, match="missing ranking dimensions"):
        RankingWeights({"evidence_support": 1.0})


def test_benchmark_shape_five_arms_six_subsets_nine_metrics():
    tasks = load_tasks()
    assert len(tasks) == 14
    assert len(SUBSETS) == 6 and {task.subset for task in tasks} == set(SUBSETS)
    assert len(ARMS) == 5 and len(METRICS) == 9
    assert len({task.task_id for task in tasks}) == 14
    assert all(task.question and task.statement and task.rationale for task in tasks)
    masked = MaskedTask.of(tasks[0])
    assert not hasattr(masked, "expected_status") and not hasattr(masked, "rationale")


def test_dyn03_supplied_budget_deliberately_does_not_invoke_known_proof():
    task = next(task for task in load_tasks() if task.task_id == "DYN-03")
    assert task.expected_status is ProofStatus.UNDETERMINED
    assert task.spec is None
    text = " ".join(" ".join(script) for script in task.tactic_scripts)
    assert "fixedPoint_persists" not in text
    assert len(task.tactic_scripts) >= 2
    assert "fixedPoint_persists" in task.rationale


def test_no_lean_benchmark_report_is_complete_and_reports_disagreements():
    report = run_benchmark(runner=None)
    assert len(report.tasks) == 14 and len(report.arms) == 5
    assert not report.lean_available
    payload = report.to_dict()
    assert payload["task_count"] == 14
    assert payload["arms"] == list(ARMS)
    assert len(payload["arm_reports"]) == 5
    for arm in payload["arm_reports"]:
        assert len(arm["results"]) == 14
        assert set(arm["metrics"]) == set(METRICS)
        assert all(0.0 <= value <= 1.0 for key, value in arm["metrics"].items() if key != "mean_runtime_s")
    full = report.by_arm("full")
    assert full is not None
    status = {item.task_id: item.status for item in full.results}
    assert status["DYN-03"] is ProofStatus.UNDETERMINED
    assert status["CEX-01"] is ProofStatus.COUNTEREXAMPLE
    solver = report.by_arm("solver_only")
    assert solver is not None and solver.metrics["refutation_recall"] == 1.0
    random_arm = report.by_arm("random_baseline")
    assert random_arm is not None and random_arm.metrics["false_verification_rate"] > 0
    markdown = report.to_markdown()
    assert "DYN-03" in markdown and "not a measure of biological prediction accuracy" in markdown
    assert json.loads(report.to_json())["task_count"] == 14


def test_metrics_handle_empty_claims_and_false_verification_denominator():
    tasks = load_tasks()
    results = [
        ArmResult(task_id=task.task_id, subset=task.subset, status=ProofStatus.PROVEN)
        for task in tasks
    ]
    metrics = compute_metrics(results, tasks)
    assert metrics["status_accuracy"] == sum(task.expected_status is ProofStatus.PROVEN for task in tasks) / 14
    assert 0 <= metrics["false_verification_rate"] <= 1
    assert compute_metrics([], tasks) == {name: 0.0 for name in METRICS}
