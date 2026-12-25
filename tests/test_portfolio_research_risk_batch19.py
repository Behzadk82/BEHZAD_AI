import pytest

from src.portfolio.research_risk import (
    estimate_covariance,
    portfolio_risk_contributions,
    run_portfolio_stress_scenarios,
    solve_risk_budget_weights,
    validate_portfolio_constraints,
)


RETURNS = {
    "A": [0.01, 0.02, -0.01, 0.03, 0.00, 0.01],
    "B": [0.02, 0.01, 0.00, 0.02, -0.01, 0.01],
}


def test_covariance_shrinkage_is_symmetric_and_positive_semidefinite():
    result = estimate_covariance(RETURNS, shrinkage=0.25)
    matrix = result["matrix"]
    assert result["positive_semidefinite"] is True
    assert matrix[0][1] == pytest.approx(matrix[1][0])
    assert matrix[0][0] >= 0
    assert matrix[1][1] >= 0
    with pytest.raises(ValueError, match="aligned"):
        estimate_covariance({"A": [0.1, 0.2], "B": [0.1, 0.2, 0.3]})
    with pytest.raises(ValueError, match="positive semidefinite"):
        portfolio_risk_contributions(
            {"A": 0.5, "B": 0.5},
            {"assets": ["A", "B"], "matrix": [[1.0, 2.0], [2.0, 1.0]]},
        )


def test_portfolio_risk_contributions_reconcile_to_total_volatility():
    covariance = estimate_covariance(RETURNS, shrinkage=0.2)
    result = portfolio_risk_contributions(
        {"A": 0.6, "B": 0.4}, covariance
    )
    assert result["portfolio_volatility"] > 0
    assert result["risk_contribution_check"] is True
    assert result["risk_contribution_sum"] == pytest.approx(result["portfolio_volatility"])
    assert sum(item["risk_contribution_share"] for item in result["assets"]) == pytest.approx(1.0)


def test_risk_budget_optimizer_targets_equal_risk_and_respects_bounds():
    covariance = {
        "assets": ["A", "B"],
        "matrix": [[0.01, 0.0], [0.0, 0.04]],
    }
    result = solve_risk_budget_weights(
        covariance, {"A": 0.5, "B": 0.5},
        min_weight=0.1, max_weight=0.8,
        max_iterations=10000, tolerance=1e-5, step=0.1,
    )
    assert result["status"] == "CONVERGED"
    assert result["weights"]["A"] == pytest.approx(2 / 3, abs=1e-3)
    assert result["weights"]["B"] == pytest.approx(1 / 3, abs=1e-3)
    with pytest.raises(ValueError, match="infeasible"):
        solve_risk_budget_weights(
            covariance, {"A": 0.5, "B": 0.5}, min_weight=0.6, max_weight=0.8
        )


def test_portfolio_constraint_gate_checks_asset_and_group_caps():
    weights = {"A": 0.6, "B": 0.4}
    blocked = validate_portfolio_constraints(
        weights, groups={"A": "technology", "B": "technology"},
        group_caps={"technology": 0.5}, max_weight=0.7,
    )
    assert blocked["status"] == "BLOCKED"
    assert "group_cap_exceeded:technology" in blocked["violations"]
    max_blocked = validate_portfolio_constraints(weights, max_weight=0.5)
    assert "max_weight_exceeded:A" in max_blocked["violations"]
    passed = validate_portfolio_constraints(
        weights, groups={"A": "technology", "B": "finance"},
        group_caps={"technology": 0.7, "finance": 0.5},
        max_weight=0.7,
    )
    assert passed["status"] == "PASS"


def test_stress_scenarios_report_asset_contributions_and_portfolio_pnl():
    result = run_portfolio_stress_scenarios(
        {"A": 0.6, "B": 0.4},
        {
            "market_down": {"A": -0.2, "B": -0.1},
            "mixed": {"A": 0.1, "B": -0.05},
        },
        10000,
    )
    assert result["scenarios"]["market_down"]["portfolio_shock"] == pytest.approx(-0.16)
    assert result["scenarios"]["market_down"]["pnl"] == pytest.approx(-1600)
    assert result["scenarios"]["market_down"]["stressed_value"] == pytest.approx(8400)
    with pytest.raises(ValueError, match="every asset"):
        run_portfolio_stress_scenarios(
            {"A": 0.6, "B": 0.4}, {"incomplete": {"A": -0.1}}, 10000
        )
    with pytest.raises(ValueError, match="below -100"):
        run_portfolio_stress_scenarios(
            {"A": 0.6, "B": 0.4}, {"invalid": {"A": -1.2, "B": 0.1}}, 10000
        )
