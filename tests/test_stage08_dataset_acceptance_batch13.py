from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from src.ai_ecosystem.data_acceptance import (
    assess_research_dataset, build_dataset_manifest,
)
from src.ai_ecosystem.modeling import dataset_fingerprint
from src.ai_ecosystem.temporal_validation import (
    horizon_purged_holdout, horizon_purged_walk_forward,
)


def valid_dataset():
    X = [[float(i), float(i + 1)] for i in range(8)]
    y = [float(i) / 100 for i in range(8)]
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    feature_times = [(base + timedelta(days=i)).isoformat() for i in range(8)]
    target_times = [(base + timedelta(days=i + 2)).isoformat() for i in range(8)]
    return {
        "instrument_id": "INSTRUMENT-001",
        "source_ids": ["provider-verified"],
        "source_authorization_reference": "provider-license-record-2026-01",
        "source_calendar": "verified-exchange-calendar-v1",
        "feature_names": ["close_return", "volume_change"],
        "target_definition": "close[t+2]/close[t]-1",
        "target_horizon_bars": 2,
        "price_basis": "split_adjusted_close",
        "X": X,
        "y": y,
        "feature_times": feature_times,
        "target_times": target_times,
        "target_alignment": [
            {"source_row_index": i, "target_row_index": i + 2}
            for i in range(8)
        ],
        "dataset_hash": dataset_fingerprint(X, y),
    }


def test_dataset_acceptance_requires_explicit_source_calendar_and_price_evidence():
    dataset = valid_dataset()
    blocked = assess_research_dataset(dataset)
    assert blocked["status"] == "BLOCKED"
    assert "source_authorization_not_verified" in blocked["reasons"]
    assert "source_calendar_not_verified" in blocked["reasons"]
    assert "price_basis_not_verified" in blocked["reasons"]

    accepted = assess_research_dataset(
        dataset, source_authorized=True, calendar_verified=True,
        price_basis_verified=True,
    )
    assert accepted["status"] == "ACCEPTED"
    assert accepted["promotion_or_training_allowed"] is True
    assert accepted["sample_count"] == 8


def test_dataset_acceptance_blocks_hash_timestamp_and_target_horizon_mismatch():
    dataset = valid_dataset()
    dataset["dataset_hash"] = "0" * 64
    dataset["target_alignment"][3]["target_row_index"] = 99
    dataset["feature_times"][4] = "2026-01-05T00:00:00"
    result = assess_research_dataset(
        dataset, source_authorized=True, calendar_verified=True,
        price_basis_verified=True,
    )
    assert result["status"] == "BLOCKED"
    assert "dataset_hash_mismatch" in result["reasons"]
    assert any("target_alignment_row_3" in reason for reason in result["reasons"])
    assert any("timestamp_validation_failed" in reason for reason in result["reasons"])


def test_manifest_is_deterministic_and_contains_acceptance_evidence():
    dataset = valid_dataset()
    acceptance = assess_research_dataset(
        dataset, source_authorized=True, calendar_verified=True,
        price_basis_verified=True,
    )
    first = build_dataset_manifest(dataset, acceptance)
    second = build_dataset_manifest(dataset, acceptance)
    assert first == second
    assert len(first["manifest_sha256"]) == 64
    assert first["target_horizon_bars"] == 2
    assert first["acceptance_status"] == "ACCEPTED"


def test_horizon_purged_holdout_and_walk_forward_exclude_boundary_rows():
    X = [[float(i)] for i in range(100)]
    y = [float(i) for i in range(100)]
    holdout = horizon_purged_holdout(
        X, y, target_horizon_bars=5, test_fraction=0.2
    )
    assert len(holdout["gap_indices"]) == 5
    assert max(holdout["train_indices"]) < min(holdout["gap_indices"])
    assert max(holdout["gap_indices"]) < min(holdout["test_indices"])

    walk = horizon_purged_walk_forward(
        100, min_train_size=40, test_size=10, target_horizon_bars=5
    )
    assert walk["leakage_guard"] is True
    assert walk["fold_count"] > 0
    assert all(len(fold["gap_indices"]) == 5 for fold in walk["folds"])


def test_horizon_split_rejects_missing_or_invalid_horizon():
    with pytest.raises(ValueError):
        horizon_purged_holdout([[1]] * 10, [1] * 10, target_horizon_bars=0)
    with pytest.raises(ValueError):
        horizon_purged_walk_forward(
            100, min_train_size=40, test_size=10, target_horizon_bars=True
        )
