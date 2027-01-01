import pytest
import numpy as np
from src.indicators.canonical_batch25 import *

def _data(n=100):
    h = [100 + i * 0.5 + 3 * np.sin(i / 5) for i in range(n)]
    l = [x - 2 for x in h]
    c = [x - 1 for x in h]
    v = [1000 + i * 10 for i in range(n)]
    return h, l, c, v

def test_all():
    h, l, c, v = _data()
    assert "signals" in ichimoku_signals(c, h, l)
    assert "score" in macd_rsi_composite(c)
    assert "score" in rsi_volume_composite(c, v)
    assert "score" in trend_strength_composite(h, l, c)
    assert "score" in momentum_composite(c)
    assert "score" in volume_flow_composite(h, l, c, v)
    assert "score" in smart_money_composite(h, l, c, v)
    assert "sentiment" in market_sentiment_index(h, l, c, v)
    assert "pct" in technical_score(h, l, c, v)
    assert "confirmed" in multi_timeframe_confirmation(h, l, c)
    assert "ranking" in relative_strength_ranking({"A": 0.05, "B": 0.02, "C": 0.01})
    assert "score" in trend_confirmation_index(c)
    assert "score" in breakout_probability_score(h, l, c)
    assert "score" in reversal_detection_score(h, l, c)
    assert "score" in divergence_detection_score(c)
    assert "regime" in volatility_regime_detection(h, l, c)
    assert "regime" in market_regime_classification(h, l, c)
    assert "trend" in adaptive_trend_score(c)
    assert "score" in composite_market_breadth(100, 50, 30, 20)
    assert "signal" in multi_indicator_consensus(c, h, l, v)
