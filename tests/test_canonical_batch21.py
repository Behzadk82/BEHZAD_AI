import pytest
import numpy as np
from src.indicators.canonical_batch21 import (
    zigzag, fractals, bill_williams_fractals, swing_hl, market_structure,
    higher_high, higher_low, lower_high, lower_low, bos, choch,
    fair_value_gap, order_blocks, liquidity_zones, equal_hl,
    previous_day_hl, previous_week_hl, opening_range, gap_detection,
    price_channel,
)


def _ohlc_osc(n=80):
    h = [100 + 10 * np.sin(i / 5) + i * 0.3 for i in range(n)]
    l = [h[i] - 2 for i in range(n)]
    c = [h[i] - 1 for i in range(n)]
    return h, l, c


def test_zz():
    h, l, c = _ohlc_osc()
    r = zigzag(h, l, 3.0)
    assert "pivots" in r

def test_fr():
    h, l, c = _ohlc_osc()
    r = fractals(h, l, 2)
    assert r["current_count"] >= 0

def test_bwf():
    h, l, c = _ohlc_osc()
    r = bill_williams_fractals(h, l, 2)
    assert "fractal_highs" in r

def test_swing():
    h, l, c = _ohlc_osc()
    r = swing_hl(h, l, 5)
    assert "swing_highs" in r

def test_ms():
    h, l, c = _ohlc_osc()
    r = market_structure(h, l, 5)
    assert "structure" in r

def test_hh():
    h, l, c = _ohlc_osc()
    assert "hh" in higher_high(h, 5)

def test_hl():
    h, l, c = _ohlc_osc()
    assert "hl" in higher_low(l, 5)

def test_lh():
    h, l, c = _ohlc_osc()
    assert "lh" in lower_high(h, 5)

def test_ll():
    h, l, c = _ohlc_osc()
    assert "ll" in lower_low(l, 5)

def test_bos():
    h, l, c = _ohlc_osc()
    assert "bos" in bos(h, l, 5)

def test_choch():
    h, l, c = _ohlc_osc()
    assert "choch" in choch(h, l, 5)

def test_fvg():
    h, l, c = _ohlc_osc()
    assert "fvgs" in fair_value_gap(h, l, 3)

def test_ob():
    h, l, c = _ohlc_osc()
    assert "blocks" in order_blocks(h, l, c, 3)

def test_liq():
    h, l, c = _ohlc_osc()
    r = liquidity_zones(h, l, 10)
    assert r["upper_liquidity"] is not None

def test_eqhl():
    h, l, c = _ohlc_osc()
    r = equal_hl(h, l, 0.5, 10)
    assert "equal_highs" in r

def test_prev_day():
    h, l, c = _ohlc_osc()
    r = previous_day_hl(h, l, 1)
    assert r["prev_day_high"] is not None

def test_prev_week():
    h, l, c = _ohlc_osc()
    r = previous_week_hl(h, l, 5)
    assert r["prev_day_high"] is not None

def test_or():
    h, l, c = _ohlc_osc()
    r = opening_range(h, l, 5)
    assert r["opening_high"] is not None

def test_gap():
    h, l, c = _ohlc_osc()
    assert "gaps" in gap_detection(h, l, c, 0.5)

def test_pc():
    h, l, c = _ohlc_osc()
    r = price_channel(h, l, 20)
    assert "upper" in r and "lower" in r
