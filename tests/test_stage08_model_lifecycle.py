from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from src.ai_ecosystem.model_lifecycle import (
    ModelLifecycleError,
    PersistentModelLifecycle,
    evaluate_candidate_release,
)


class MemoryArtifactService:
    def __init__(self):
        self.items = []

    def save(self, domain, subject_key, artifact_type, payload):
        self.items.append({
            "domain": domain, "subject_key": subject_key,
            "artifact_type": artifact_type, "payload": dict(payload),
        })
        return {"artifact_type": artifact_type, "subject_key": subject_key}

    def history(self, domain, subject_key, limit=50):
        return [
            item for item in reversed(self.items)
            if item["domain"] == domain and item["subject_key"] == subject_key
        ][:limit]


class FakeIntegration:
    def __init__(self, root):
        self.project_root = Path(root)
        self.artifact_dir = self.project_root / "models" / "stage08"
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.service = MemoryArtifactService()


def make_run(integration, run_id, *, rmse, dataset_hash="a" * 64):
    relative = f"models/stage08/{run_id}.pkl"
    path = integration.project_root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("trusted-test-artifact:" + run_id).encode())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "run_id": run_id,
        "model_name": "demo-model",
        "model_version": "1.0",
        "task": "regression",
        "status": "chronological_holdout_evaluated",
        "metrics": {"rmse": rmse, "mae": rmse / 2, "n": 30},
        "split": {
            "leakage_guard": True,
            "gap": 2,
            "gap_indices": [30, 31],
            "train_indices": list(range(30)),
            "test_indices": list(range(32, 62)),
        },
        "dataset": {
            "dataset_hash": dataset_hash,
            "target_horizon_bars": 2,
            "observation_count": 62,
            "source_ids": ["fixture-source"],
        },
        "artifact": {"path": relative, "sha256": digest},
    }


def add_run(integration, run):
    integration.service.save("ai", "demo-model", "ml_model_run", run)


def test_release_gate_requires_same_dataset_and_improved_oos_metric(tmp_path):
    integration = FakeIntegration(tmp_path)
    candidate = make_run(integration, "candidate", rmse=0.8)
    baseline = make_run(integration, "baseline", rmse=1.0)
    gate = evaluate_candidate_release(candidate, baseline, source_authorized=True)
    assert gate["status"] == "PASS"
    assert gate["promotion_allowed"] is True
    assert gate["relative_metric_change"] == pytest.approx(-0.2)

    worse = make_run(integration, "worse", rmse=1.1)
    blocked = evaluate_candidate_release(worse, baseline, source_authorized=True)
    assert blocked["status"] == "BLOCKED"
    assert "candidate_does_not_meet_baseline_metric_tolerance" in blocked["reasons"]


def test_release_gate_blocks_source_and_dataset_mismatch(tmp_path):
    integration = FakeIntegration(tmp_path)
    candidate = make_run(integration, "candidate", rmse=0.8)
    baseline = make_run(integration, "baseline", rmse=1.0, dataset_hash="b" * 64)
    gate = evaluate_candidate_release(candidate, baseline, source_authorized=False)
    assert gate["promotion_allowed"] is False
    assert "candidate_and_baseline_dataset_hash_mismatch" in gate["reasons"]
    assert "source_authorization_and_semantics_not_accepted" in gate["reasons"]


def test_release_gate_blocks_small_test_sample_and_invalid_purge(tmp_path):
    integration = FakeIntegration(tmp_path)
    candidate = make_run(integration, "candidate", rmse=0.8)
    baseline = make_run(integration, "baseline", rmse=1.0)
    candidate["split"]["test_indices"] = [32, 33]
    candidate["split"]["gap"] = 0
    gate = evaluate_candidate_release(candidate, baseline, source_authorized=True)
    assert "candidate_test_sample_count_below_minimum" in gate["reasons"]
    assert "candidate_purge_gap_below_target_horizon" in gate["reasons"]


def test_promotion_requires_explicit_approval_and_rollback_restores_previous(tmp_path):
    integration = FakeIntegration(tmp_path)
    baseline = make_run(integration, "baseline", rmse=1.0)
    first = make_run(integration, "first", rmse=0.9)
    second = make_run(integration, "second", rmse=0.8)
    for run in (baseline, first, second):
        add_run(integration, run)
    lifecycle = PersistentModelLifecycle(integration)

    with pytest.raises(PermissionError):
        lifecycle.promote("demo-model", "first", "baseline", source_authorized=True)

    promoted_first = lifecycle.promote(
        "demo-model", "first", "baseline",
        source_authorized=True, approved=True,
    )
    assert promoted_first["active_run_id"] == "first"
    promoted_second = lifecycle.promote(
        "demo-model", "second", "baseline",
        source_authorized=True, approved=True,
    )
    assert promoted_second["previous_active_run_id"] == "first"

    rolled_back = lifecycle.rollback("demo-model", approved=True)
    assert rolled_back["active_run_id"] == "first"
    status = lifecycle.status("demo-model")
    assert status["active_run_id"] == "first"
    assert status["lifecycle_status"] == "rolled_back_for_research_serving"
    assert status["order_execution"] is False


def test_promotion_rejects_artifact_checksum_mismatch(tmp_path):
    integration = FakeIntegration(tmp_path)
    baseline = make_run(integration, "baseline", rmse=1.0)
    candidate = make_run(integration, "candidate", rmse=0.8)
    add_run(integration, baseline)
    add_run(integration, candidate)
    (integration.project_root / candidate["artifact"]["path"]).write_text("tampered")
    lifecycle = PersistentModelLifecycle(integration)
    with pytest.raises(ModelLifecycleError, match="checksum mismatch"):
        lifecycle.promote(
            "demo-model", "candidate", "baseline",
            source_authorized=True, approved=True,
        )


def test_rollback_requires_approval_and_existing_previous_champion(tmp_path):
    integration = FakeIntegration(tmp_path)
    baseline = make_run(integration, "baseline", rmse=1.0)
    candidate = make_run(integration, "candidate", rmse=0.8)
    add_run(integration, baseline)
    add_run(integration, candidate)
    lifecycle = PersistentModelLifecycle(integration)
    lifecycle.promote(
        "demo-model", "candidate", "baseline",
        source_authorized=True, approved=True,
    )
    with pytest.raises(PermissionError):
        lifecycle.rollback("demo-model")
    with pytest.raises(ModelLifecycleError, match="no valid previous"):
        lifecycle.rollback("demo-model", approved=True)



def test_release_gate_supports_higher_is_better_and_identical_holdout_windows(tmp_path):
    integration = FakeIntegration(tmp_path)
    candidate = make_run(integration, "candidate", rmse=0.8)
    baseline = make_run(integration, "baseline", rmse=1.0)
    candidate["metrics"]["accuracy"] = 0.92
    baseline["metrics"]["accuracy"] = 0.85
    gate = evaluate_candidate_release(
        candidate, baseline, source_authorized=True,
        metric="accuracy", metric_direction="higher_is_better",
    )
    assert gate["promotion_allowed"] is True

    baseline["split"]["test_indices"] = list(range(33, 63))
    blocked = evaluate_candidate_release(candidate, baseline, source_authorized=True)
    assert "candidate_and_baseline_test_window_mismatch" in blocked["reasons"]
