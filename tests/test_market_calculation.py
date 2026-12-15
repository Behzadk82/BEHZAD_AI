
import pytest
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
