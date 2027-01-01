import pytest
from src.indicators.canonical_batch13 import (
    awesome_oscillator, accelerator_oscillator, ppo, fisher_transform, inverse_fisher_transform
)


def test_ao_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    r = awesome_oscillator(h, l)
    assert r["current"] is not None


def test_ac_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    r = accelerator_oscillator(h, l)
    assert r["current"] is not None


def test_ppo_uptrend():
    c = list(range(100, 200))
    r = ppo(c, 12, 26, 9)
    assert r["current"] is not None


def test_fisher_uptrend():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    r = fisher_transform(h, l, 10)
    assert r["current"] is not None


def test_inv_fisher():
    n = 60
    h = [100 + i for i in range(n)]
    l = [99 + i for i in range(n)]
    r = inverse_fisher_transform(h, l, 10)
    assert r["current"] is not None
