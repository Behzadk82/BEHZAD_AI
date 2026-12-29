
import pytest
import json
import sqlite3
from src.indicators.market_calculation import load_instrument_ohlcv
from src.indicators.market_calculation import (
    sma, ema, rsi, atr, macd, bollinger_bands, obv,
    calculate_indicator, MarketCalculationError
)

def test_sma_seed_and_values():
    assert sma([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]

def test_ema_seed_and_values():
    result = ema([1, 2, 3, 4], 2)
    assert result[:2] == [None, 1.5]
    assert result[2] == pytest.approx(2.5)

def test_rsi_flat_series():
    assert rsi([5] * 20, 14)[14] == 50

def test_atr_uses_true_range():
    result = atr([10, 12, 13], [8, 9, 11], [9, 11, 12], 2)
    assert result[1] is not None

def test_macd_returns_three_series():
    result = macd(list(range(1, 50)))
    assert set(result) == {"macd", "signal", "histogram"}
    assert len(result["macd"]) == 49

def test_bollinger_bands():
    result = bollinger_bands(list(range(1, 25)), 5)
    assert result["middle"][3] is None
    assert result["upper"][4] > result["middle"][4]
    assert result["lower"][4] < result["middle"][4]

def test_obv():
    assert obv([10, 11, 10], [100, 50, 25]) == [0.0, 50.0, 25.0]

def test_dispatcher():
    result = calculate_indicator("SMA", {"close": [1,2,3]}, {"period": 2})
    assert result["result"] == [None, 1.5, 2.5]
    assert result["trading_signal"] is False

def test_rejects_nan():
    with pytest.raises(MarketCalculationError):
        sma([1, float("nan"), 3], 2)

def test_rejects_negative_volume():
    with pytest.raises(MarketCalculationError):
        obv([1,2], [10,-1])

def test_load_instrument_ohlcv_uses_read_only_gateway(tmp_path):
    database_path = tmp_path / "market.sqlite3"
    with sqlite3.connect(database_path) as conn:
        conn.execute("""
            CREATE TABLE market_observations (
                observed_at TEXT,
                payload_json TEXT,
                payload_hash TEXT,
                instrument_id TEXT,
                observation_type TEXT
            )
        """)
        conn.execute(
            "INSERT INTO market_observations VALUES(?,?,?,?,?)",
            ("2026-01-01T00:00:00+00:00",
             json.dumps({"open": 10, "high": 12, "low": 9, "close": 11, "volume": 100}),
             "hash-1", "INS-1", "daily_history"),
        )

    before = database_path.read_bytes()
    result = load_instrument_ohlcv(database_path, "INS-1")
    assert result["record_count"] == 1
    assert result["records"][0]["close"] == 11
    assert database_path.read_bytes() == before
