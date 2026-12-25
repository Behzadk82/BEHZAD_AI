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
        target_times.append(timestamps[target_index])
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
        "target_times": [value.isoformat() for value in target_times],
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


__all__ = ["build_forward_return_dataset"]
