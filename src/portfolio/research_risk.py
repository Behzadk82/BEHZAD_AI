"""Research portfolio risk estimation, risk budgets and deterministic stress tests."""
from __future__ import annotations

import math


def _finite(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be finite numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _returns(returns):
    if not isinstance(returns, dict) or len(returns) < 2:
        raise ValueError("at least two asset return series are required")
    names = list(returns)
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("asset identifiers must be non-empty strings")
    rows = []
    for name in names:
        values = returns[name]
        if not isinstance(values, (list, tuple)) or len(values) < 2:
            raise ValueError(f"returns for {name} require at least two observations")
        rows.append([_finite(value, f"returns.{name}") for value in values])
    if len({len(row) for row in rows}) != 1:
        raise ValueError("all asset return series must be aligned")
    return names, rows


def _validate_covariance(assets, matrix, *, tolerance=1e-10):
    if not isinstance(assets, list) or len(assets) < 2 or any(
        not isinstance(asset, str) or not asset.strip() for asset in assets
    ) or len(set(assets)) != len(assets):
        raise ValueError("covariance asset identifiers must be unique non-empty strings")
    n = len(assets)
    if not isinstance(matrix, list) or len(matrix) != n or any(
        not isinstance(row, (list, tuple)) or len(row) != n for row in matrix
    ):
        raise ValueError("covariance matrix dimensions do not match assets")
    values = [[_finite(value, "covariance") for value in row] for row in matrix]
    for i in range(n):
        for j in range(n):
            if abs(values[i][j] - values[j][i]) > tolerance:
                raise ValueError("covariance matrix must be symmetric")
    # Positive-semidefinite Cholesky check with tolerance for singular matrices.
    lower = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            residual = values[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                if residual < -tolerance:
                    raise ValueError("covariance matrix must be positive semidefinite")
                lower[i][j] = math.sqrt(max(0.0, residual))
            elif lower[j][j] > tolerance:
                lower[i][j] = residual / lower[j][j]
            elif abs(residual) > tolerance:
                raise ValueError("covariance matrix must be positive semidefinite")
    return values


def estimate_covariance(returns, *, shrinkage=0.1):
    names, rows = _returns(returns)
    amount = _finite(shrinkage, "shrinkage")
    if not 0 <= amount <= 1:
        raise ValueError("shrinkage must be in [0, 1]")
    count = len(rows[0])
    means = [sum(row) / count for row in rows]
    sample = [
        [
            sum((rows[i][k] - means[i]) * (rows[j][k] - means[j]) for k in range(count)) / (count - 1)
            for j in range(len(names))
        ]
        for i in range(len(names))
    ]
    diagonal = [[sample[i][i] if i == j else 0.0 for j in range(len(names))] for i in range(len(names))]
    matrix = [
        [
            (1.0 - amount) * sample[i][j] + amount * diagonal[i][j]
            for j in range(len(names))
        ]
        for i in range(len(names))
    ]
    matrix = _validate_covariance(names, matrix)
    return {
        "assets": names,
        "matrix": matrix,
        "observations": count,
        "shrinkage": amount,
        "estimator": "diagonal_covariance_shrinkage",
        "positive_semidefinite": True,
    }


def _weights(weights, assets):
    if not isinstance(weights, dict) or set(weights) != set(assets):
        raise ValueError("weights must exactly match the covariance asset universe")
    values = {asset: _finite(weights[asset], f"weight.{asset}") for asset in assets}
    if any(value < 0 for value in values.values()):
        raise ValueError("short positions are disabled")
    if abs(sum(values.values()) - 1.0) > 1e-8:
        raise ValueError("weights must sum to 1")
    return values


def portfolio_risk_contributions(weights, covariance):
    if not isinstance(covariance, dict):
        raise ValueError("covariance must be an estimator result")
    assets = covariance.get("assets")
    if not isinstance(assets, list) or len(assets) < 2:
        raise ValueError("covariance assets are invalid")
    matrix = _validate_covariance(assets, covariance.get("matrix"))
    normalized = _weights(weights, assets)
    vector = [normalized[asset] for asset in assets]
    marginal = [sum(matrix[i][j] * vector[j] for j in range(len(assets))) for i in range(len(assets))]
    variance = sum(vector[i] * marginal[i] for i in range(len(assets)))
    if not math.isfinite(variance) or variance <= 0:
        raise ValueError("portfolio variance must be positive")
    volatility = math.sqrt(variance)
    components = [vector[i] * marginal[i] / volatility for i in range(len(assets))]
    return {
        "portfolio_variance": variance,
        "portfolio_volatility": volatility,
        "assets": [
            {
                "asset": assets[i],
                "weight": vector[i],
                "marginal_risk": marginal[i] / volatility,
                "component_risk": components[i],
                "risk_contribution_share": components[i] / volatility,
            }
            for i in range(len(assets))
        ],
        "risk_contribution_sum": sum(components),
        "risk_contribution_check": abs(sum(components) - volatility) <= 1e-8,
    }


def _project_bounded_simplex(values, lower, upper):
    if len(values) * lower > 1.0 + 1e-10 or len(values) * upper < 1.0 - 1e-10:
        raise ValueError("weight bounds are infeasible for a fully invested portfolio")
    lo, hi = min(values) - upper, max(values) - lower
    for _ in range(120):
        mid = (lo + hi) / 2.0
        projected = [min(upper, max(lower, value - mid)) for value in values]
        if sum(projected) > 1.0:
            lo = mid
        else:
            hi = mid
    result = [min(upper, max(lower, value - (lo + hi) / 2.0)) for value in values]
    residual = 1.0 - sum(result)
    if abs(residual) > 1e-8:
        for index in range(len(result)):
            capacity = upper - result[index] if residual > 0 else result[index] - lower
            delta = math.copysign(min(abs(residual), max(0.0, capacity)), residual)
            result[index] += delta
            residual -= delta
            if abs(residual) <= 1e-10:
                break
    if abs(sum(result) - 1.0) > 1e-7:
        raise ValueError("bounded simplex projection did not converge")
    return result


def solve_risk_budget_weights(
    covariance, budgets, *, min_weight=0.0, max_weight=1.0,
    max_iterations=10000, tolerance=1e-6, step=0.05,
):
    if not isinstance(covariance, dict):
        raise ValueError("covariance must be an estimator result")
    assets = covariance.get("assets")
    matrix = _validate_covariance(assets, covariance.get("matrix"))
    if not isinstance(budgets, dict) or set(budgets) != set(assets):
        raise ValueError("risk budgets must exactly match the asset universe")
    budget_values = [_finite(budgets[asset], f"budget.{asset}") for asset in assets]
    if any(value <= 0 for value in budget_values) or sum(budget_values) <= 0:
        raise ValueError("risk budgets must be strictly positive")
    total_budget = sum(budget_values)
    budget_values = [value / total_budget for value in budget_values]
    lower = _finite(min_weight, "min_weight")
    upper = _finite(max_weight, "max_weight")
    if lower < 0 or upper <= 0 or lower > upper or upper > 1:
        raise ValueError("weight bounds must satisfy 0 <= min <= max <= 1")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or not 1 <= max_iterations <= 100000:
        raise ValueError("max_iterations must be in 1..100000")
    tol = _finite(tolerance, "tolerance")
    rate = _finite(step, "step")
    if tol <= 0 or rate <= 0 or rate > 1:
        raise ValueError("tolerance must be positive and step must be in (0,1]")
    weights = _project_bounded_simplex(budget_values, lower, upper)
    converged = False
    residual = None
    for iteration in range(1, max_iterations + 1):
        vector = weights
        marginal = [sum(matrix[i][j] * vector[j] for j in range(len(assets))) for i in range(len(assets))]
        variance = sum(vector[i] * marginal[i] for i in range(len(assets)))
        if variance <= 0 or not math.isfinite(variance):
            raise ValueError("covariance does not support positive portfolio risk")
        contributions = [vector[i] * marginal[i] / variance for i in range(len(assets))]
        if any(value <= 0 or not math.isfinite(value) for value in contributions):
            raise ValueError("risk budget optimization requires positive component risk contributions")
        residual = max(abs(contributions[i] - budget_values[i]) for i in range(len(assets)))
        if residual <= tol:
            converged = True
            break
        updated = [
            weights[i] * math.exp(max(-20.0, min(20.0, -rate * math.log(contributions[i] / budget_values[i]))))
            for i in range(len(assets))
        ]
        weights = _project_bounded_simplex(updated, lower, upper)
    return {
        "weights": dict(zip(assets, weights)),
        "target_risk_budgets": dict(zip(assets, budget_values)),
        "converged": converged,
        "iterations": iteration,
        "maximum_risk_budget_error": residual,
        "status": "CONVERGED" if converged else "MAX_ITERATIONS",
        "optimization_scope": "research_only",
        "order_submission": False,
    }


def validate_portfolio_constraints(
    weights, *, groups=None, group_caps=None, max_weight=1.0,
):
    if not isinstance(weights, dict) or not weights:
        raise ValueError("weights are required")
    assets = list(weights)
    if any(not isinstance(asset, str) or not asset.strip() for asset in assets):
        raise ValueError("portfolio asset identifiers must be non-empty strings")
    normalized = _weights(weights, assets)
    cap = _finite(max_weight, "max_weight")
    if not 0 < cap <= 1:
        raise ValueError("max_weight must be in (0,1]")
    violations = [f"max_weight_exceeded:{asset}" for asset, value in normalized.items() if value > cap + 1e-10]
    group_exposure = {}
    if groups is not None or group_caps is not None:
        if not isinstance(groups, dict) or set(groups) != set(assets):
            raise ValueError("groups must map every portfolio asset")
        if not isinstance(group_caps, dict):
            raise ValueError("group_caps must be a mapping")
        for asset, group in groups.items():
            if not isinstance(group, str) or not group.strip():
                raise ValueError("group identifiers must be non-empty strings")
            group_exposure[group] = group_exposure.get(group, 0.0) + normalized[asset]
        for group, exposure in group_exposure.items():
            if group in group_caps:
                group_cap = _finite(group_caps[group], f"group_cap.{group}")
                if not 0 < group_cap <= 1:
                    raise ValueError("group caps must be in (0,1]")
                if exposure > group_cap + 1e-10:
                    violations.append(f"group_cap_exceeded:{group}")
    return {
        "status": "PASS" if not violations else "BLOCKED",
        "weights": normalized,
        "group_exposure": group_exposure,
        "violations": violations,
        "long_only": True,
        "fully_invested": True,
    }


def run_portfolio_stress_scenarios(weights, scenarios, portfolio_value):
    if not isinstance(weights, dict) or not weights:
        raise ValueError("weights are required")
    assets = list(weights)
    if any(not isinstance(asset, str) or not asset.strip() for asset in assets):
        raise ValueError("portfolio asset identifiers must be non-empty strings")
    normalized = _weights(weights, assets)
    value = _finite(portfolio_value, "portfolio_value")
    if value < 0:
        raise ValueError("portfolio_value must be non-negative")
    if not isinstance(scenarios, dict) or not scenarios:
        raise ValueError("scenarios are required")
    output = {}
    for scenario_name, shocks in scenarios.items():
        if not isinstance(scenario_name, str) or not scenario_name.strip():
            raise ValueError("scenario names must be non-empty strings")
        if not isinstance(shocks, dict) or set(shocks) != set(assets):
            raise ValueError(f"scenario {scenario_name} must contain every asset shock")
        normalized_shocks = {
            asset: _finite(shocks[asset], f"shock.{asset}") for asset in assets
        }
        if any(shock < -1 for shock in normalized_shocks.values()):
            raise ValueError("asset shocks must not be below -100%")
        contributions = {
            asset: normalized[asset] * normalized_shocks[asset]
            for asset in assets
        }
        portfolio_shock = sum(contributions.values())
        if portfolio_shock < -1:
            raise ValueError("portfolio shock must not be below -100%")
        output[scenario_name] = {
            "asset_contributions": contributions,
            "portfolio_shock": portfolio_shock,
            "pnl": value * portfolio_shock,
            "stressed_value": value * (1.0 + portfolio_shock),
        }
    return {
        "scenarios": output,
        "portfolio_value": value,
        "scope": "deterministic_research_stress",
        "real_order_execution": False,
    }


__all__ = [
    "estimate_covariance", "portfolio_risk_contributions",
    "solve_risk_budget_weights", "validate_portfolio_constraints",
    "run_portfolio_stress_scenarios",
]
