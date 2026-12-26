"""Read-only indicator snapshot adapter over canonical, source-backed OHLCV bars."""
from __future__ import annotations

import hashlib
import json

from src.ai_ecosystem.features.engineering import engineer_ohlcv_features
from .engine import (
    sma, ema, rsi, macd, atr, bollinger, obv, adl,
    stochastic, roc, support_resistance,
)


def calculate_market_indicator_snapshot(bars, *, timeframe):
    """Calculate a point-in-time indicator snapshot; never emits trade signals."""
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise ValueError("timeframe must be a non-empty explicit string")
    records = list(bars) if not isinstance(bars, (str, bytes)) else []
    if len(records) < 3:
        raise ValueError("at least three canonical bars are required")
    # Reuse the canonical bar validator so indicator inputs share the same
    # instrument/source/timezone/price-basis/OHLCV acceptance contract.
    engineered = engineer_ohlcv_features(records, windows=(2,))
    high = [float(row["high"]) for row in records]
    low = [float(row["low"]) for row in records]
    close = [float(row["close"]) for row in records]
    volume = [float(row["volume"]) for row in records]

    macd_result = macd(close)
    bands = bollinger(close, period=20, multiplier=2.0)
    stoch = stochastic(high, low, close, k_period=14, d_period=3)
    levels = support_resistance(high, low, window=20)
    arrays = {
        "sma_5": sma(close, 5),
        "sma_20": sma(close, 20),
        "ema_5": ema(close, 5),
        "ema_20": ema(close, 20),
        "rsi_14": rsi(close, 14),
        "macd": macd_result["macd"],
        "macd_signal": macd_result["signal"],
        "macd_histogram": macd_result["histogram"],
        "atr_14": atr(high, low, close, 14),
        "bollinger_middle_20": bands["middle"],
        "bollinger_upper_20": bands["upper"],
        "bollinger_lower_20": bands["lower"],
        "obv": obv(close, volume),
        "adl": adl(high, low, close, volume),
        "stochastic_k_14": stoch["k"],
        "stochastic_d_3": stoch["d"],
        "roc_12": roc(close, 12),
        "support_20": levels["support"],
        "resistance_20": levels["resistance"],
    }
    values = {
        name: (series[-1] if series else None)
        for name, series in arrays.items()
    }
    availability = {name: value is not None for name, value in values.items()}
    encoded = json.dumps(
        records,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return {
        "instrument_id": engineered["instrument_id"],
        "source_ids": engineered["source_ids"],
        "price_basis": engineered["price_basis"],
        "timeframe": timeframe.strip(),
        "observed_at": engineered["observed_at"][-1],
        "input_hash": hashlib.sha256(encoded).hexdigest(),
        "indicator_values": values,
        "indicator_availability": availability,
        "available_indicator_count": sum(availability.values()),
        "indicator_count": len(values),
        "calculation_version": "canonical_ohlcv_snapshot_v1",
        "trading_signal": None,
        "order_execution": False,
        "limitations": [
            "Indicators are descriptive calculations, not forecasts or recommendations.",
            "Values are only as reliable as the source bars and their adjustment semantics.",
            "Order-book and intraday microstructure metrics are not inferred from OHLCV.",
        ],
    }


__all__ = ["calculate_market_indicator_snapshot"]
