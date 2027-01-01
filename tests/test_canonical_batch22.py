import pytest
import numpy as np
from src.indicators.canonical_batch22 import (
    linear_regression_171, correlation_coefficient, beta_173, alpha,
    r_squared, z_score_176, rolling_mean, rolling_std, percentile_rank,
    quantile_indicator, skewness_181, kurtosis_182, hurst_exponent,
    entropy, fractal_dimension, autocorrelation, cross_correlation,
    rolling_volatility, rolling_sharpe, drawdown, max_drawdown,
    calmar_ratio, information_ratio, sortino_ratio, rolling_beta,
)


def _series(n=200):
    return [100 + 5 * np.sin(i / 5) + i * 0.3 for i in range(n)]


def test_lr_171():
    assert linear_regression_171(_series(), 20)["current_slope"] is not None

def test_cc():
    s = _series()
    assert correlation_coefficient(s, s, 20)["current"] is not None

def test_beta_173():
    s = _series()
    assert beta_173(s, s, 60)["current"] is not None

def test_alpha():
    s = _series()
    assert alpha(s, s, 0.0, 60)["current"] is not None

def test_r2():
    s = _series()
    assert r_squared(s, s, 20)["current"] is not None

def test_z():
    assert z_score_176(_series(), 20)["current"] is not None

def test_rm():
    assert rolling_mean(_series(), 20)["current"] is not None

def test_rs():
    assert rolling_std(_series(), 20)["current"] is not None

def test_pr():
    assert percentile_rank(_series(), 20)["current"] is not None

def test_q():
    assert quantile_indicator(_series(), 20, 0.5)["current"] is not None

def test_sk():
    assert skewness_181(_series(), 20)["current"] is not None

def test_ku():
    assert kurtosis_182(_series(), 20)["current"] is not None

def test_hurst():
    s = _series(250)
    r = hurst_exponent(s, 10, 100)
    assert r["hurst"] is not None

def test_ent():
    assert entropy(_series(), 20)["current"] is not None

def test_fd():
    s = _series(250)
    r = fractal_dimension(s, 100)
    assert r.get("fractal_dim") is not None

def test_ac():
    assert autocorrelation(_series(), 20, 1)["current"] is not None

def test_cc2():
    s = _series()
    r = cross_correlation(s, s, 20, 3)
    assert r["best_correlation"] is not None

def test_rv():
    assert rolling_volatility(_series(), 20)["current"] is not None

def test_rsh():
    assert rolling_sharpe(_series(), 60, 0.0)["current"] is not None

def test_dd():
    assert drawdown(_series())["current"] is not None

def test_mdd():
    assert max_drawdown(_series(300), 252)["current"] is not None

def test_calmar():
    assert calmar_ratio(_series(300), 252)["calmar"] is not None

def test_ir():
    import numpy as np
    s1 = _series()
    s2 = [x + 0.1 * np.sin(i) for i, x in enumerate(s1)]
    assert information_ratio(s1, s2, 60)["current"] is not None

def test_sortino():
    assert sortino_ratio(_series(), 60, 0.0)["current"] is not None

def test_rbeta():
    s = _series()
    assert rolling_beta(s, s, 60)["current"] is not None
