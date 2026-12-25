"""Causal OHLCV feature engineering for canonical, source-backed market bars.

All features at index t use observations at or before t. Future prices are used
only to form the supervised target and are never included in the feature vector.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from statistics import pstdev


def _finite(value, field):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def _utc_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("observed_at must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("observed_at must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("observed_at must include a timezone offset")
    return parsed.astimezone(timezone.utc)


def _validate_bars(bars):
    if isinstance(bars, (str, bytes)):
        raise ValueError("bars must be a non-empty sequence of canonical bar records")
    try:
        records = list(bars)
    except TypeError as exc:
        raise ValueError("bars must be a non-empty sequence") from exc
    if len(records) < 3:
        raise ValueError("at least three canonical bars are required")
    normalized = []
    previous_time = None
    instrument_id = None
    price_basis = None
    source_ids = set()
    for index, row in enumerate(records):
        if not isinstance(row, dict):
            raise ValueError(f"bar {index} must be a mapping")
        current_instrument = row.get("instrument_id")
        current_source = row.get("source_id")
        current_basis = row.get("price_basis")
        if not isinstance(current_instrument, str) or not current_instrument.strip():
            raise ValueError(f"bar {index} is missing stable instrument_id")
        if not isinstance(current_source, str) or not current_source.strip():
            raise ValueError(f"bar {index} is missing source_id provenance")
        if not isinstance(current_basis, str) or not current_basis.strip():
            raise ValueError(f"bar {index} is missing price_basis")
        if instrument_id is None:
            instrument_id, price_basis = current_instrument.strip(), current_basis.strip()
        if current_instrument.strip() != instrument_id:
            raise ValueError("bars must belong to one stable instrument_id")
        if current_basis.strip() != price_basis:
            raise ValueError("price_basis must be consistent across the dataset")
        observed_at = _utc_timestamp(row.get("observed_at"))
        if previous_time is not None and observed_at <= previous_time:
            raise ValueError("bars must be strictly chronological without duplicate timestamps")
        previous_time = observed_at
        values = {key: _finite(row.get(key), f"bar[{index}].{key}")
                  for key in ("open", "high", "low", "close", "volume")}
        if any(values[key] <= 0 for key in ("open", "high", "low", "close")):
            raise ValueError(f"bar {index} prices must be positive")
        if values["volume"] < 0:
            raise ValueError(f"bar {index} volume must be non-negative")
        if values["low"] > min(values["open"], values["close"]):
            raise ValueError(f"bar {index} low is above open or close")
        if values["high"] < max(values["open"], values["close"]):
            raise ValueError(f"bar {index} high is below open or close")
        if values["high"] < values["low"]:
            raise ValueError(f"bar {index} high is below low")
        normalized.append({
            **values,
            "instrument_id": instrument_id,
            "source_id": current_source.strip(),
            "price_basis": price_basis,
            "observed_at": observed_at,
        })
        source_ids.add(current_source.strip())
    return normalized, instrument_id, price_basis, sorted(source_ids)


def _mean(values):
    return sum(values) / len(values)


def _std(values):
    return pstdev(values) if len(values) > 1 else 0.0


def engineer_ohlcv_features(bars, *, windows=(5, 20)):
    """Return causal feature rows aligned to their source bar timestamps."""
    normalized, instrument_id, price_basis, source_ids = _validate_bars(bars)
    if isinstance(windows, (str, bytes)):
        raise ValueError("windows must be a sequence of integers")
    try:
        requested = list(windows)
    except TypeError as exc:
        raise ValueError("windows must be a sequence of integers") from exc
    if not requested:
        raise ValueError("at least one feature window is required")
    if any(isinstance(w, bool) or not isinstance(w, int) or w < 2 for w in requested):
        raise ValueError("feature windows must be integers >= 2")
    if len(set(requested)) != len(requested):
        raise ValueError("feature windows must be unique")
    ordered_windows = sorted(requested)
    closes = [row["close"] for row in normalized]
    volumes = [row["volume"] for row in normalized]
    feature_names = ["return_1", "intraday_range_pct", "close_location"]
    for window in ordered_windows:
        feature_names.extend([
            f"return_{window}",
            f"sma_gap_{window}",
            f"volatility_{window}",
            f"volume_zscore_{window}",
        ])
    features, timestamps, source_rows = [], [], []
    warmup = max(ordered_windows)
    for index in range(warmup, len(normalized)):
        close = closes[index]
        row_features = {
            "return_1": close / closes[index - 1] - 1.0,
            "intraday_range_pct": (
                normalized[index]["high"] - normalized[index]["low"]
            ) / close,
            "close_location": (
                (close - normalized[index]["low"])
                / (normalized[index]["high"] - normalized[index]["low"])
                if normalized[index]["high"] != normalized[index]["low"] else 0.5
            ),
        }
        for window in ordered_windows:
            close_window = closes[index - window:index + 1]
            returns = [
                close_window[offset] / close_window[offset - 1] - 1.0
                for offset in range(1, len(close_window))
            ]
            volume_window = volumes[index - window + 1:index + 1]
            volume_std = _std(volume_window)
            row_features[f"return_{window}"] = close / closes[index - window] - 1.0
            row_features[f"sma_gap_{window}"] = close / _mean(close_window) - 1.0
            row_features[f"volatility_{window}"] = _std(returns)
            row_features[f"volume_zscore_{window}"] = (
                (volumes[index] - _mean(volume_window)) / volume_std
                if volume_std else 0.0
            )
        vector = [row_features[name] for name in feature_names]
        if not all(math.isfinite(value) for value in vector):
            raise ValueError(f"non-finite engineered feature at bar {index}")
        features.append(vector)
        timestamps.append(normalized[index]["observed_at"].isoformat())
        source_rows.append(index)
    return {
        "feature_names": feature_names,
        "X": features,
        "observed_at": timestamps,
        "source_row_indices": source_rows,
        "instrument_id": instrument_id,
        "price_basis": price_basis,
        "source_ids": source_ids,
        "feature_warmup_bars": warmup,
        "causal_features": True,
        "future_data_in_features": False,
        "method": "causal_ohlcv_rolling_features_v1",
    }


__all__ = ["engineer_ohlcv_features"]
