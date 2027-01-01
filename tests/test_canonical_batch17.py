import pytest
import numpy as np
from src.indicators.canonical_batch17 import (
    volume, volume_sma, volume_ema, chaikin_oscillator, force_index,
    eom, vpt, vroc, nvi, pvi, volume_oscillator, klinger_volume_oscillator,
    price_volume_rank, anchored_vwap, volume_profile, fixed_range_volume_profile,
    visible_range_volume_profile, money_flow_volume, demand_index, rvol,
    volume_weighted_macd,
)


def _up(n=60):
    return [100 + i for i in range(n)]


def test_volume_65():
    r = volume([100, 200, 300])
    assert r["current"] == 300


def test_volume_sma_66():
    r = volume_sma([10, 20, 30, 40, 50], 3)
    assert r["current"] == 40.0


def test_volume_ema_67():
    r = volume_ema([10, 20, 30, 40, 50], 3)
    assert r["current"] is not None


def test_chaikin_osc_71():
    n = 50
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = chaikin_oscillator(h, l, c, v, 3, 10)
    assert r["current"] is not None


def test_force_index_73():
    c = list(range(100, 160))
    v = [1000 for _ in range(60)]
    r = force_index(c, v, 13)
    assert r["current"] is not None


def test_eom_74():
    n = 50
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000000 for _ in range(n)]
    r = eom(h, l, c, v, 14)
    assert r["current"] is not None


def test_vpt_75():
    c = list(range(100, 130))
    v = [1000 for _ in range(30)]
    r = vpt(c, v)
    assert r["current"] is not None


def test_vroc_76():
    v = [1000 + i * 10 for i in range(60)]
    r = vroc(v, 25)
    assert r["current"] is not None


def test_nvi_77():
    c = list(range(100, 130))
    v = [1000 + (i % 3) * 100 for i in range(30)]
    r = nvi(c, v)
    assert r["current"] is not None


def test_pvi_78():
    c = list(range(100, 130))
    v = [1000 + (i % 3) * 100 for i in range(30)]
    r = pvi(c, v)
    assert r["current"] is not None


def test_volume_osc_79():
    v = [1000 + i * 10 for i in range(60)]
    r = volume_oscillator(v, 5, 10)
    assert r["current"] is not None


def test_kvo_80():
    n = 100
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = klinger_volume_oscillator(h, l, c, v, 34, 55)
    assert r["current"] is not None


def test_pvr_81():
    c = list(range(100, 130))
    v = [1000 + i * 10 for i in range(30)]
    r = price_volume_rank(c, v)
    assert r["current"] is not None


def test_avwap_83():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = anchored_vwap(h, l, c, v, anchor=10)
    assert r["current"] is not None


def test_volume_profile_84():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = volume_profile(h, l, c, v, 10)
    assert "poc" in r
    assert "vah" in r
    assert "val" in r


def test_frvp_85():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = fixed_range_volume_profile(h, l, c, v, 0, 20, 5)
    assert "poc" in r


def test_vrvp_86():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = visible_range_volume_profile(h, l, c, v, 20, 5)
    assert "poc" in r


def test_mfv_87():
    n = 30
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = money_flow_volume(h, l, c, v)
    assert r["current"] is not None


def test_demand_index_88():
    n = 40
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    c = [99.5 + i for i in range(n)]
    v = [1000 for _ in range(n)]
    r = demand_index(h, l, c, v, 20)
    assert r["current"] is not None


def test_rvol_89():
    v = [1000 for _ in range(25)] + [2000]
    r = rvol(v, 20)
    assert r["current"] is not None


def test_vw_macd_90():
    c = list(range(100, 200))
    v = [1000 for _ in range(100)]
    r = volume_weighted_macd(c, v, 12, 26, 9)
    assert r["current_macd"] is not None
