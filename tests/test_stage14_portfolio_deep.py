"""Stage 14 deep acceptance tests for the portfolio research modules.

Covers every public function of ``src.portfolio.engine``,
``src.portfolio.analytics``, ``src.portfolio.optimization`` and
``src.portfolio.research_risk`` with hand-computed arithmetic, validation
contracts and explicit regression tests for silently-corrupting inputs.
"""
from __future__ import annotations

import math
import statistics

import pytest

from src.portfolio import analytics, engine, optimization, research_risk


# ---------------------------------------------------------------------------
# engine.py
# ---------------------------------------------------------------------------

def test_normalize_weights_scales_to_unit_sum():
    assert engine.normalize_weights([2, 2]) == [0.5, 0.5]
    assert engine.normalize_weights([3, 1]) == pytest.approx([0.75, 0.25])


@pytest.mark.parametrize(
    "weights",
    [None, [], [0.0, 0.0], [-0.5, 1.5], [float("nan"), 1.0], [float("inf"), 1.0], ["a", "b"]],
)
def test_normalize_weights_rejects_invalid_input(weights):
    with pytest.raises(ValueError):
        engine.normalize_weights(weights)


def test_weighted_return_and_return_series_arithmetic():
    # 0.6*0.01 + 0.4*0.0 = 0.006
    assert engine.weighted_return([0.6, 0.4], [0.01, 0.0]) == pytest.approx(0.006)
    series = engine.portfolio_return_series([0.5, 0.5], [[0.01, 0.03], [0.02, 0.01]])
    # t0: 0.5*0.01 + 0.5*0.02 = 0.015 ; t1: 0.5*0.03 + 0.5*0.01 = 0.02
    assert series == pytest.approx([0.015, 0.02])
    with pytest.raises(ValueError):
        engine.weighted_return([0.5, 0.5], [0.01])
    with pytest.raises(ValueError):
        engine.portfolio_return_series([0.5, 0.5], [[0.01, 0.02], [0.01]])


def test_portfolio_variance_and_volatility_manual_value():
    covariance = [[0.04, 0.0], [0.0, 0.09]]
    # 0.36*0.04 + 0.16*0.09 = 0.0144 + 0.0144 = 0.0288
    variance = engine.portfolio_variance([0.6, 0.4], covariance)
    assert variance == pytest.approx(0.0288)
    assert engine.portfolio_volatility([0.6, 0.4], covariance) == pytest.approx(math.sqrt(0.0288))


def test_portfolio_variance_guards():
    with pytest.raises(ValueError):
        engine.portfolio_variance([0.5, 0.5], [[0.04, 0.01], [0.02, 0.09]])  # asymmetric
    with pytest.raises(ValueError):
        engine.portfolio_variance([0.5, 0.5], [[0.04, 0.0]])
    with pytest.raises(ValueError):
        engine.portfolio_variance([0.5, 0.5], [[0.04, float("nan")], [float("nan"), 0.09]])
    with pytest.raises(ValueError):
        engine.portfolio_variance([0.5, 0.5], [[0.04, -0.09], [-0.09, 0.04]])  # negative variance


def test_diversification_report_concentration_statistics():
    report = engine.diversification_report([0.6, 0.4], ["AAA", "BBB"])
    assert report["hhi"] == pytest.approx(0.36 + 0.16)
    assert report["effective_positions"] == pytest.approx(1 / 0.52)
    assert report["largest_weight"] == pytest.approx(0.6)
    assert report["active_share"] is None
    assert [position["asset"] for position in report["positions"]] == ["AAA", "BBB"]
    with pytest.raises(ValueError):
        engine.diversification_report([0.6, 0.4], ["AAA"])


def test_rebalance_trades_and_performance_attribution():
    trades = engine.rebalance_trades([0.6, 0.4], [0.5, 0.5], 1000)
    assert [trade["trade_value"] for trade in trades] == pytest.approx([-100.0, 100.0])
    with pytest.raises(ValueError):
        engine.rebalance_trades([0.6, 0.4], [0.5, 0.5], -1)

    attribution = engine.performance_attribution([0.6, 0.4], [0.01, 0.02], 0.015)
    assert attribution["contributions"] == pytest.approx([0.006, 0.008])
    assert attribution["portfolio_return"] == pytest.approx(0.014)
    assert attribution["active_return"] == pytest.approx(-0.001)


def test_engine_tracking_error_equals_sample_stdev():
    portfolio = [0.02, 0.01, 0.03]
    benchmark = [0.01, 0.02, 0.02]
    expected = statistics.stdev([0.01, -0.01, 0.01])
    assert engine.tracking_error(portfolio, benchmark, 1) == pytest.approx(expected)
    with pytest.raises(ValueError):
        engine.tracking_error(portfolio, benchmark, 0)


def test_portfolio_stress_test_manual_value():
    result = engine.portfolio_stress_test([0.6, 0.4], [-0.2, -0.1], 1000)
    # 0.6*(-0.2) + 0.4*(-0.1) = -0.16
    assert result["portfolio_shock"] == pytest.approx(-0.16)
    assert result["pnl"] == pytest.approx(-160.0)
    assert result["stressed_value"] == pytest.approx(840.0)
    with pytest.raises(ValueError):
        engine.portfolio_stress_test([0.6, 0.4], [-1.2, 0.0], 1000)


# ---------------------------------------------------------------------------
# analytics.py
# ---------------------------------------------------------------------------

def test_capm_beta_recovers_exact_scaling():
    market = [0.01, 0.02, 0.03, 0.04]
    asset = [2 * value for value in market]
    assert analytics.capm_beta(asset, market) == pytest.approx(2.0)


def test_capm_beta_validation():
    with pytest.raises(ValueError):
        analytics.capm_beta([0.01, 0.02], [0.01, 0.02])  # fewer than three observations
    with pytest.raises(ValueError):
        analytics.capm_beta([0.01, 0.02, 0.03], [0.01, 0.01, 0.01])  # zero market variance
    with pytest.raises(ValueError):
        analytics.capm_beta([0.01, True, 0.03], [0.01, 0.02, 0.03])


def test_active_share_is_half_turnover():
    assert analytics.active_share({"A": 0.6, "B": 0.4}, {"A": 0.5, "B": 0.5}) == pytest.approx(0.1)
    with pytest.raises(ValueError):
        analytics.active_share({"A": 0.6, "B": 0.4}, {"A": 0.5, "C": 0.5})
    with pytest.raises(ValueError):
        analytics.active_share({"A": 0.6, "B": 0.3}, {"A": 0.5, "B": 0.5})


def test_analytics_tracking_error_matches_manual_formula():
    portfolio = [0.02, 0.01, 0.03, 0.0]
    benchmark = [0.01, 0.02, 0.02, 0.01]
    differences = [0.01, -0.01, 0.01, -0.01]
    expected = statistics.stdev(differences) * math.sqrt(4)
    assert analytics.tracking_error(portfolio, benchmark, 4) == pytest.approx(expected)
    with pytest.raises(ValueError):
        analytics.tracking_error(portfolio, benchmark, 0)


def test_fama_french_recovers_known_coefficients():
    market = [0.01, 0.02, 0.0, 0.03, 0.01]
    smb = [0.0, 0.01, 0.02, 0.0, 0.01]
    hml = [0.01, 0.0, 0.02, 0.01, 0.0]
    asset = [
        0.001 + 2 * market[i] - 1 * smb[i] + 0.5 * hml[i] for i in range(5)
    ]
    result = analytics.fama_french_three_factor(asset, market, smb, hml)
    assert result["status"] == "ESTIMATED_OLS"
    assert result["observations"] == 5
    assert result["alpha"] == pytest.approx(0.001, abs=1e-12)
    assert result["market_beta"] == pytest.approx(2.0)
    assert result["smb_beta"] == pytest.approx(-1.0)
    assert result["hml_beta"] == pytest.approx(0.5)
    assert result["residual_std_error"] == pytest.approx(0.0, abs=1e-12)


def test_fama_french_requires_four_aligned_series():
    with pytest.raises(ValueError):
        analytics.fama_french_three_factor([0.01] * 4, [0.01] * 4, [0.0] * 4, [0.0] * 4)
    with pytest.raises(ValueError):
        analytics.fama_french_three_factor([0.01] * 5, [0.01] * 5, [0.0] * 4, [0.0] * 5)


def test_factor_style_allocation_weighted_exposures():
    result = analytics.factor_style_allocation(
        {"A": 0.6, "B": 0.4},
        {"A": {"value": 0.8, "size": 0.2}, "B": {"value": 0.1, "size": 0.9}},
    )
    # value: 0.6*0.8 + 0.4*0.1 = 0.52 ; size: 0.6*0.2 + 0.4*0.9 = 0.48
    assert result == pytest.approx({"value": 0.52, "size": 0.48})
    with pytest.raises(ValueError):
        analytics.factor_style_allocation({"A": 0.6, "C": 0.4}, {"A": {}, "B": {}})


# ---------------------------------------------------------------------------
# optimization.py
# ---------------------------------------------------------------------------

def test_covariance_matrix_sample_statistics():
    names, matrix = optimization.covariance_matrix(
        {"A": [0.01, 0.02, 0.03], "B": [0.0, 0.01, 0.02]}
    )
    assert names == ["A", "B"]
    # mean A = 0.02 -> deviations -0.01, 0, 0.01 -> sumsq 2e-4 / 2 = 1e-4
    assert matrix[0][0] == pytest.approx(1e-4)
    assert matrix[1][1] == pytest.approx(1e-4)
    assert matrix[0][1] == pytest.approx(1e-4)
    assert matrix[0][1] == matrix[1][0]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize(
    "call",
    [
        lambda series: optimization.covariance_matrix(series),
        lambda series: optimization.portfolio_metrics({"A": 0.5, "B": 0.5}, series),
        lambda series: optimization.min_variance_weights(series, iterations=2),
        lambda series: optimization.max_sharpe_weights(series, iterations=2),
        lambda series: optimization.risk_parity_weights(series, iterations=2),
    ],
)
def test_non_finite_returns_are_rejected(call, value):
    """Regression: non-finite returns used to produce NaN covariances or raw crashes."""
    with pytest.raises(ValueError):
        call({"A": [0.01, value, 0.02], "B": [0.0, 0.01, 0.02]})


@pytest.mark.parametrize(
    "call",
    [
        lambda series: optimization.covariance_matrix(series),
        lambda series: optimization.portfolio_metrics({"A": 0.5, "B": 0.5}, series),
        lambda series: optimization.min_variance_weights(series, iterations=2),
    ],
)
def test_boolean_returns_are_rejected(call):
    """Regression: booleans were silently cast to 1.0/0.0 return observations."""
    with pytest.raises(ValueError):
        call({"A": [True, False, True], "B": [0.0, 0.01, 0.02]})


def test_portfolio_metrics_matches_manual_arithmetic():
    series = {"A": [0.01, 0.02, 0.03], "B": [0.0, 0.01, 0.02]}
    metrics = optimization.portfolio_metrics({"A": 0.5, "B": 0.5}, series, 0.0, 252)
    # portfolio returns: 0.005, 0.015, 0.025 -> mean 0.015, sample var 1e-4, sd 0.01
    assert metrics["period_return_mean"] == pytest.approx(0.015)
    assert metrics["annualized_volatility"] == pytest.approx(0.01 * math.sqrt(252))
    assert metrics["annualized_return"] == pytest.approx(1.015 ** 252 - 1)
    assert metrics["sharpe"] == pytest.approx((1.015 ** 252 - 1) / (0.01 * math.sqrt(252)))
    assert metrics["observations"] == 3
    assert metrics["assets"] == ["A", "B"]


def test_portfolio_metrics_rejects_invalid_inputs():
    series = {"A": [0.01, 0.02, 0.03], "B": [0.0, 0.01, 0.02]}
    with pytest.raises(ValueError):
        optimization.portfolio_metrics({"A": 1.0}, series)
    with pytest.raises(ValueError):
        optimization.portfolio_metrics({"A": float("nan"), "B": 0.5}, series)
    with pytest.raises(ValueError):
        optimization.portfolio_metrics({"A": 1.5, "B": -0.5}, series)
    with pytest.raises(ValueError):
        optimization.portfolio_metrics({"A": 0.5, "B": 0.4}, series)
    with pytest.raises(ValueError):
        optimization.portfolio_metrics({"A": 0.5, "B": 0.5}, series, periods_per_year=0)
    with pytest.raises(ValueError):
        optimization.portfolio_metrics({"A": 0.5, "B": 0.5}, series, risk_free_rate=float("nan"))


def test_equal_weight_contract():
    assert optimization.equal_weight(["A", "B", "C", "D"]) == pytest.approx(
        {"A": 0.25, "B": 0.25, "C": 0.25, "D": 0.25}
    )
    with pytest.raises(ValueError):
        optimization.equal_weight([])
    with pytest.raises(ValueError):
        optimization.equal_weight(["A", "A"])


def test_min_variance_weights_stay_on_simplex():
    series = {"A": [0.01, -0.01, 0.01, -0.01], "B": [0.02, -0.02, 0.02, -0.02]}
    weights = optimization.min_variance_weights(series)
    assert sum(weights.values()) == pytest.approx(1.0)
    assert all(value >= 0 for value in weights.values())
    # The minimum-variance objective cannot be worse than equal weighting.
    _, covariance = optimization.covariance_matrix(series)
    def variance(vector):
        return sum(
            vector[i] * covariance[i][j] * vector[j]
            for i in range(2) for j in range(2)
        )
    assert variance([weights["A"], weights["B"]]) <= variance([0.5, 0.5]) + 1e-15


def test_max_sharpe_weights_tilt_to_higher_expected_return():
    series = {
        "A": [0.011, 0.009, 0.010, 0.010, 0.010],
        "B": [0.0, 0.001, -0.001, 0.0, 0.0],
    }
    weights = optimization.max_sharpe_weights(series)
    assert sum(weights.values()) == pytest.approx(1.0)
    assert weights["A"] > weights["B"]
    with pytest.raises(ValueError):
        optimization.max_sharpe_weights(series, risk_free_rate=-1.0)


def test_risk_parity_weights_match_analytic_solution():
    # Zero covariance, sd ratio 2:1 -> risk parity weights 2/3 and 1/3.
    series = {"A": [0.01, -0.01, 0.01, -0.01], "B": [0.02, 0.02, -0.02, -0.02]}
    _, covariance = optimization.covariance_matrix(series)
    assert covariance[0][1] == pytest.approx(0.0)
    weights = optimization.risk_parity_weights(series)
    assert weights["A"] == pytest.approx(2 / 3, rel=1e-6)
    assert weights["B"] == pytest.approx(1 / 3, rel=1e-6)


@pytest.mark.parametrize(
    "call",
    [
        lambda series: optimization.min_variance_weights(series, iterations=0),
        lambda series: optimization.min_variance_weights(series, iterations=1.5),
        lambda series: optimization.min_variance_weights(series, step=0.0),
        lambda series: optimization.max_sharpe_weights(series, step=-0.1),
        lambda series: optimization.risk_parity_weights(series, iterations=True),
    ],
)
def test_optimizer_control_parameters_are_validated(call):
    series = {"A": [0.01, 0.02, 0.03], "B": [0.0, 0.01, 0.02]}
    with pytest.raises(ValueError):
        call(series)


def test_black_litterman_posterior_matches_closed_form():
    result = optimization.black_litterman_posterior(
        [0.05, 0.05], [[1.0, 0.0], [0.0, 1.0]], 1.0, [0.10], [[1.0, 0.0]], [[0.01]]
    )
    # (0.05 + 100*0.10) / (1 + 100) = 10.05 / 101
    assert result["posterior_returns"][0] == pytest.approx(10.05 / 101)
    assert result["posterior_returns"][1] == pytest.approx(0.05)
    assert result["method"] == "BLACK_LITTERMAN"
    assert result["view_count"] == 1


def test_black_litterman_validation_errors():
    prior = [0.05, 0.05]
    covariance = [[1.0, 0.0], [0.0, 1.0]]
    with pytest.raises(ValueError):
        optimization.black_litterman_posterior(prior, covariance, 0.0, [0.1], [[1.0, 0.0]], [[0.01]])
    with pytest.raises(ValueError):
        optimization.black_litterman_posterior(prior, covariance, 1.0, [0.1], [[1.0, 0.0, 0.0]], [[0.01]])
    with pytest.raises(ValueError):
        optimization.black_litterman_posterior(prior, covariance, 1.0, [0.1], [[1.0, 0.0]], [[0.01, 0.0]])
    with pytest.raises(ValueError):
        optimization.black_litterman_posterior(prior, covariance, 1.0, [0.1], [[1.0, 0.0]], [[0.0]])
    with pytest.raises(ValueError):
        optimization.black_litterman_posterior(prior, covariance, 1.0, [float("nan")], [[1.0, 0.0]], [[0.01]])


def test_inverse_and_matrix_helpers_guard_dimensions():
    with pytest.raises(ValueError):
        optimization._inverse([[1.0, 2.0], [2.0, 4.0]])  # singular
    with pytest.raises(ValueError):
        optimization._inverse([])
    with pytest.raises(ValueError):
        optimization._matmul([[1.0, 2.0]], [[1.0]])
    with pytest.raises(ValueError):
        optimization._matvec([[1.0, 2.0]], [1.0])
    inverse = optimization._inverse([[4.0, 0.0], [0.0, 2.0]])
    assert inverse[0] == pytest.approx([0.25, 0.0])
    assert inverse[1] == pytest.approx([0.0, 0.5])


# ---------------------------------------------------------------------------
# research_risk.py
# ---------------------------------------------------------------------------

def test_estimate_covariance_shrinkage_manual_value():
    result = research_risk.estimate_covariance(
        {"A": [0.01, 0.02, 0.03], "B": [0.0, 0.01, 0.02]}, shrinkage=0.5
    )
    # sample covariance entries are 1e-4; half-shrunk off-diagonal = 5e-5
    assert result["assets"] == ["A", "B"]
    assert result["matrix"][0][0] == pytest.approx(1e-4)
    assert result["matrix"][1][1] == pytest.approx(1e-4)
    assert result["matrix"][0][1] == pytest.approx(5e-5)
    assert result["observations"] == 3
    assert result["shrinkage"] == pytest.approx(0.5)
    assert result["estimator"] == "diagonal_covariance_shrinkage"
    assert result["positive_semidefinite"] is True


def test_estimate_covariance_validation():
    series = {"A": [0.01, float("inf")], "B": [0.0, 0.01]}
    with pytest.raises(ValueError):
        research_risk.estimate_covariance(series)
    with pytest.raises(ValueError):
        research_risk.estimate_covariance({"A": [0.01, 0.02]}, shrinkage=0.1)
    with pytest.raises(ValueError):
        research_risk.estimate_covariance({"A": [0.01, 0.02], "B": [0.0, 0.01]}, shrinkage=1.5)
    with pytest.raises(ValueError):
        research_risk.estimate_covariance({"A": [0.01, 0.02], "B": [0.0]})


def test_portfolio_risk_contributions_sum_to_volatility():
    covariance = {"assets": ["A", "B"], "matrix": [[0.04, 0.0], [0.0, 0.09]]}
    weights = {"A": 0.6, "B": 0.4}
    result = research_risk.portfolio_risk_contributions(weights, covariance)
    # variance = 0.36*0.04 + 0.16*0.09 = 0.0288
    assert result["portfolio_variance"] == pytest.approx(0.0288)
    assert result["portfolio_volatility"] == pytest.approx(math.sqrt(0.0288))
    assert result["risk_contribution_check"] is True
    assert result["risk_contribution_sum"] == pytest.approx(math.sqrt(0.0288))
    shares = [item["risk_contribution_share"] for item in result["assets"]]
    assert sum(shares) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        research_risk.portfolio_risk_contributions({"A": 0.6, "C": 0.4}, covariance)
    with pytest.raises(ValueError):
        research_risk.portfolio_risk_contributions({"A": 0.6, "B": 0.5}, covariance)


def test_solve_risk_budget_weights_matches_two_asset_analytic_solution():
    covariance = {"assets": ["A", "B"], "matrix": [[0.04, 0.0], [0.0, 0.09]]}
    result = research_risk.solve_risk_budget_weights(covariance, {"A": 0.5, "B": 0.5})
    # Equal risk budgets with diagonal covariance: w_i proportional to 1/sigma_i.
    assert result["converged"] is True
    assert result["status"] == "CONVERGED"
    assert result["weights"]["A"] == pytest.approx(0.6, abs=1e-4)
    assert result["weights"]["B"] == pytest.approx(0.4, abs=1e-4)
    assert result["maximum_risk_budget_error"] <= 1e-6
    assert result["target_risk_budgets"] == pytest.approx({"A": 0.5, "B": 0.5})
    assert result["optimization_scope"] == "research_only"
    assert result["order_submission"] is False


def test_solve_risk_budget_weights_validation():
    covariance = {"assets": ["A", "B"], "matrix": [[0.04, 0.0], [0.0, 0.09]]}
    with pytest.raises(ValueError):
        research_risk.solve_risk_budget_weights(covariance, {"A": 0.5})
    with pytest.raises(ValueError):
        research_risk.solve_risk_budget_weights(covariance, {"A": 1.0, "B": 0.0})
    with pytest.raises(ValueError):
        research_risk.solve_risk_budget_weights(covariance, {"A": 0.5, "B": 0.5}, min_weight=0.6)
    with pytest.raises(ValueError):
        research_risk.solve_risk_budget_weights(covariance, {"A": 0.5, "B": 0.5}, max_iterations=0)
    with pytest.raises(ValueError):
        research_risk.solve_risk_budget_weights(covariance, {"A": 0.5, "B": 0.5}, tolerance=0.0)


def test_validate_portfolio_constraints_pass_and_block():
    passed = research_risk.validate_portfolio_constraints(
        {"A": 0.6, "B": 0.4},
        groups={"A": "equity", "B": "fixed_income"},
        group_caps={"equity": 0.7, "fixed_income": 0.5},
        max_weight=0.7,
    )
    assert passed["status"] == "PASS"
    assert passed["group_exposure"] == pytest.approx({"equity": 0.6, "fixed_income": 0.4})
    blocked = research_risk.validate_portfolio_constraints(
        {"A": 0.6, "B": 0.4},
        groups={"A": "equity", "B": "fixed_income"},
        group_caps={"equity": 0.5},
        max_weight=0.7,
    )
    assert blocked["status"] == "BLOCKED"
    assert blocked["violations"] == ["group_cap_exceeded:equity"]
    capped = research_risk.validate_portfolio_constraints({"A": 0.6, "B": 0.4}, max_weight=0.5)
    assert capped["status"] == "BLOCKED"
    assert capped["violations"] == ["max_weight_exceeded:A"]


def test_validate_portfolio_constraints_validation():
    with pytest.raises(ValueError):
        research_risk.validate_portfolio_constraints({})
    with pytest.raises(ValueError):
        research_risk.validate_portfolio_constraints({"A": 0.6, "B": 0.3})
    with pytest.raises(ValueError):
        research_risk.validate_portfolio_constraints({"A": 0.6, "B": 0.4}, group_caps={"equity": 0.5})
    with pytest.raises(ValueError):
        research_risk.validate_portfolio_constraints({"A": 0.6, "B": 0.4}, max_weight=0.0)


def test_run_portfolio_stress_scenarios_manual_value():
    result = research_risk.run_portfolio_stress_scenarios(
        {"A": 0.6, "B": 0.4}, {"crash": {"A": -0.2, "B": -0.1}}, 1000
    )
    scenario = result["scenarios"]["crash"]
    assert scenario["asset_contributions"] == pytest.approx({"A": -0.12, "B": -0.04})
    assert scenario["portfolio_shock"] == pytest.approx(-0.16)
    assert scenario["pnl"] == pytest.approx(-160.0)
    assert scenario["stressed_value"] == pytest.approx(840.0)
    assert result["portfolio_value"] == pytest.approx(1000.0)
    assert result["scope"] == "deterministic_research_stress"
    assert result["real_order_execution"] is False


def test_run_portfolio_stress_scenarios_guards():
    weights = {"A": 0.6, "B": 0.4}
    with pytest.raises(ValueError):
        research_risk.run_portfolio_stress_scenarios(weights, {}, 1000)
    with pytest.raises(ValueError):
        research_risk.run_portfolio_stress_scenarios(weights, {"crash": {"A": -0.2}}, 1000)
    with pytest.raises(ValueError):
        research_risk.run_portfolio_stress_scenarios(weights, {"crash": {"A": -1.2, "B": 0.0}}, 1000)
    with pytest.raises(ValueError):
        research_risk.run_portfolio_stress_scenarios(weights, {"crash": {"A": -0.2, "B": -0.1}}, -1)
