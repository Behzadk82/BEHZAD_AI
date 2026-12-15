import math
import pytest
from src.risk.engine import volatility, maximum_drawdown, historical_var, historical_expected_shortfall, stress_test, concentration
from src.portfolio.engine import normalize_weights, weighted_return, portfolio_return_series, portfolio_variance, portfolio_volatility, diversification_report, rebalance_trades, performance_attribution, tracking_error, portfolio_stress_test
from src.derivatives.engine import put_call_parity, black_scholes_price, option_greeks, implied_volatility, futures_basis, futures_curve_classification, volatility_skew, hedging_units

def test_risk():
    assert volatility([.01,-.01,.02],252)[1] > 0
    assert maximum_drawdown([100,110,99,120]) == pytest.approx(.1)
    assert historical_var([-.1,-.05,.01,.02,.03],.8) >= 0
    assert historical_expected_shortfall([-.1,-.05,.01,.02,.03],.8) >= 0
    assert stress_test(1000,{"down":-.2})["down"]["stressed_value"] == 800
    assert concentration([50,30,20])["hhi"] == pytest.approx(.38)

def test_portfolio():
    assert normalize_weights([2,2]) == [.5,.5]
    assert weighted_return([.5,.5],[.1,.2]) == pytest.approx(.15)
    assert portfolio_return_series([.5,.5],[[.1,.2],[.2,0]]) == pytest.approx([.15,.1])
    cov = [[.04,.01],[.01,.09]]
    assert portfolio_variance([.5,.5],cov) == pytest.approx(.0375)
    assert portfolio_volatility([.5,.5],cov) == pytest.approx(math.sqrt(.0375))
    assert diversification_report([60,40])["largest_weight"] == pytest.approx(.6)
    assert rebalance_trades([.8,.2],[.5,.5],1000)[0]["trade_value"] == pytest.approx(-300)
    assert performance_attribution([.5,.5],[.1,.2],.12)["active_return"] == pytest.approx(.03)
    assert tracking_error([.1,.2],[.1,.2],252) == pytest.approx(0)
    assert portfolio_stress_test([.5,.5],[-.2,-.1],1000)["stressed_value"] == pytest.approx(850)

def test_derivatives():
    assert put_call_parity(5,5,100,100,0,0)["parity_residual"] == pytest.approx(0)
    price = black_scholes_price(100,100,1,.05,.2,"call")
    assert price > 0
    assert option_greeks(100,100,1,.05,.2)["gamma"] > 0
    assert implied_volatility(price,100,100,1,.05) == pytest.approx(.2,abs=1e-5)
    assert futures_basis(105,100)["percentage_basis"] == pytest.approx(.05)
    assert futures_curve_classification([100,102,105])["classification"] == "contango"
    assert len(volatility_skew([90,100,110],[.3,.2,.25])) == 3
    assert hedging_units(100,.5,100) == pytest.approx(-2)

def test_invalid_inputs():
    with pytest.raises(ValueError):
        volatility([.1,float("nan")])
    with pytest.raises(ValueError):
        black_scholes_price(-1,100,1,.05,.2)
