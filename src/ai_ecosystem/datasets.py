"""Leakage-aware supervised dataset construction from canonical market bars."""
from __future__ import annotations

import math
from .features.engineering import engineer_ohlcv_features
from .modeling import dataset_fingerprint


def build_forward_return_dataset(bars, *, horizon=1, windows=(5, 20)):
    """Build features at t and a forward return target ending at t+horizon.

    Target rows are retained only when the future close exists. The returned
    target timestamps are explicit so temporal evaluation can purge overlap.
    """
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise ValueError("horizon must be a positive integer")
    records = list(bars) if not isinstance(bars, (str, bytes)) else []
    if not records:
        raise ValueError("bars must be a non-empty sequence")
    engineered = engineer_ohlcv_features(records, windows=windows)
    closes = [float(row["close"]) for row in records]
    timestamps = [row["observed_at"] for row in records]
    sample_indices = engineered["source_row_indices"]
    X, y, feature_times, target_times = [], [], [], []
    target_values = []
    for source_index, vector, feature_time in zip(
        sample_indices, engineered["X"], engineered["observed_at"]
    ):
        target_index = source_index + horizon
        if target_index >= len(records):
            continue
        target = closes[target_index] / closes[source_index] - 1.0
        if not math.isfinite(target):
            raise ValueError("forward target is non-finite")
        X.append(vector)
        y.append(target)
        feature_times.append(feature_time)
        target_times.append(str(timestamps[target_index]))
        target_values.append({
            "source_row_index": source_index,
            "target_row_index": target_index,
            "target_return": target,
        })
    if len(X) < 5:
        raise ValueError("not enough samples after feature warmup and target horizon")
    digest = dataset_fingerprint(X, y)
    return {
        "X": X,
        "y": y,
        "feature_names": engineered["feature_names"],
        "feature_times": feature_times,
        "target_times": target_times,
        "target_horizon_bars": horizon,
        "instrument_id": engineered["instrument_id"],
        "price_basis": engineered["price_basis"],
        "source_ids": engineered["source_ids"],
        "dataset_hash": digest,
        "sample_count": len(X),
        "feature_warmup_bars": engineered["feature_warmup_bars"],
        "causal_features": True,
        "future_data_in_features": False,
        "target_definition": f"close[t+{horizon}] / close[t] - 1",
        "target_alignment": target_values,
    }


def build_hybrid_market_fundamental_dataset(
    bars,
    financial_records,
    *,
    horizon=1,
    windows=(5, 20),
    fundamental_max_age_days=None,
):
    """Join causal market features with fundamentals available at each bar time.

    Fundamental features are selected independently at every market feature
    timestamp. Only feature names present at every retained sample are used;
    absent values are never imputed or backfilled.
    """
    from src.fundamentals.point_in_time import build_point_in_time_features

    market = build_forward_return_dataset(bars, horizon=horizon, windows=windows)
    records = list(financial_records) if not isinstance(financial_records, (str, bytes)) else []
    if not records:
        raise ValueError("financial_records must be a non-empty sequence")
    snapshots = []
    for index, feature_time in enumerate(market["feature_times"]):
        snapshot = build_point_in_time_features(
            records,
            as_of=feature_time,
            instrument_id=market["instrument_id"],
            max_age_days=fundamental_max_age_days,
        )
        if snapshot["feature_count"]:
            snapshots.append({
                "market_index": index,
                "snapshot": snapshot,
            })
    if len(snapshots) < 5:
        raise ValueError("not enough market samples have point-in-time fundamental features")
    common_names = set(snapshots[0]["snapshot"]["features"])
    for item in snapshots[1:]:
        common_names.intersection_update(item["snapshot"]["features"])
    fundamental_names = sorted(common_names)
    if not fundamental_names:
        raise ValueError("no fundamental feature is available at every retained sample")

    X, y, feature_times, target_times = [], [], [], []
    source_ids = set(market["source_ids"])
    source_documents = set()
    target_alignment = []
    for item in snapshots:
        index = item["market_index"]
        snapshot = item["snapshot"]
        market_vector = market["X"][index]
        fundamental_vector = [
            snapshot["features"][name] for name in fundamental_names
        ]
        X.append(market_vector + fundamental_vector)
        y.append(market["y"][index])
        feature_times.append(market["feature_times"][index])
        target_times.append(market["target_times"][index])
        target_alignment.append(market["target_alignment"][index])
        for details in snapshot["feature_metadata"].values():
            if details.get("source_id"):
                source_ids.add(details["source_id"])
            if details.get("source_document_id"):
                source_documents.add(details["source_document_id"])

    feature_names = list(market["feature_names"]) + [
        f"fundamental::{name}" for name in fundamental_names
    ]
    digest = dataset_fingerprint(X, y)
    return {
        "X": X,
        "y": y,
        "feature_names": feature_names,
        "market_feature_names": list(market["feature_names"]),
        "fundamental_feature_names": fundamental_names,
        "feature_times": feature_times,
        "target_times": target_times,
        "target_horizon_bars": horizon,
        "instrument_id": market["instrument_id"],
        "price_basis": market["price_basis"],
        "source_ids": sorted(source_ids),
        "source_document_ids": sorted(source_documents),
        "dataset_hash": digest,
        "sample_count": len(X),
        "market_sample_count": market["sample_count"],
        "samples_with_fundamental_data": len(snapshots),
        "feature_warmup_bars": market["feature_warmup_bars"],
        "causal_features": True,
        "point_in_time_guard": True,
        "future_data_in_features": False,
        "missing_fundamental_policy": "intersection_only_no_imputation_no_backfill",
        "target_definition": market["target_definition"],
        "target_alignment": target_alignment,
    }


__all__ = ["build_forward_return_dataset", "build_hybrid_market_fundamental_dataset"]
