"""Portfolio benchmark, CAPM, factor and active-share analytics."""
from __future__ import annotations

from collections.abc import Mapping
from math import isfinite, sqrt


def _finite(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _series(values, name):
    if isinstance(values, (str, bytes)) or not hasattr(values, "__iter__"):
        raise ValueError(f"{name} must be a numeric sequence")
    try:
        materialized = list(values)
    except TypeError as exc:
        raise ValueError(f"{name} must be a numeric sequence") from exc
    return [_finite(value, name) for value in materialized]


def _paired(a, b):
    left, right = _series(a, "left series"), _series(b, "right series")
    if len(left) != len(right) or len(left) < 3:
        raise ValueError("aligned series with >=3 observations required")
    return left, right


def _weights(weights, name):
    if not isinstance(weights, Mapping) or not weights:
        raise ValueError(f"{name} weights are required")
    normalized = {key: _finite(value, f"{name}.{key}") for key, value in weights.items()}
    if any(value < 0 for value in normalized.values()):
        raise ValueError(f"{name} weights must be non-negative")
    if abs(sum(normalized.values()) - 1.0) > 1e-6:
        raise ValueError(f"{name} weights must sum to 1")
    return normalized


def capm_beta(asset_returns, market_returns):
    asset, market = _paired(asset_returns, market_returns)
    asset_mean = sum(asset) / len(asset)
    market_mean = sum(market) / len(market)
    market_variance = sum((value - market_mean) ** 2 for value in market) / (len(market) - 1)
    if market_variance == 0:
        raise ValueError("market variance is zero")
    covariance = sum(
        (asset[index] - asset_mean) * (market[index] - market_mean)
        for index in range(len(asset))
    ) / (len(asset) - 1)
    return covariance / market_variance


def active_share(portfolio_weights, benchmark_weights):
    portfolio = _weights(portfolio_weights, "portfolio")
    benchmark = _weights(benchmark_weights, "benchmark")
    if set(portfolio) != set(benchmark):
        raise ValueError("portfolio and benchmark universes must match")
    return 0.5 * sum(abs(portfolio[key] - benchmark[key]) for key in portfolio)


def tracking_error(portfolio_returns, benchmark_returns, periods_per_year=252):
    portfolio, benchmark = _paired(portfolio_returns, benchmark_returns)
    periods = _finite(periods_per_year, "periods_per_year")
    if periods <= 0:
        raise ValueError("periods_per_year must be positive")
    differences = [portfolio[index] - benchmark[index] for index in range(len(portfolio))]
    average = sum(differences) / len(differences)
    variance = sum((value - average) ** 2 for value in differences) / (len(differences) - 1)
    return sqrt(variance) * sqrt(periods)


def _solve(matrix, vector):
    size = len(matrix)
    augmented = [list(map(float, matrix[index])) + [float(vector[index])] for index in range(size)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            raise ValueError("singular factor design matrix")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        augmented[column] = [value / scale for value in augmented[column]]
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [
                augmented[row][index] - factor * augmented[column][index]
                for index in range(size + 1)
            ]
    return [augmented[index][-1] for index in range(size)]


def fama_french_three_factor(asset_excess, market_excess, smb, hml):
    series = [
        _series(asset_excess, "asset_excess"),
        _series(market_excess, "market_excess"),
        _series(smb, "smb"),
        _series(hml, "hml"),
    ]
    lengths = {len(item) for item in series}
    if len(lengths) != 1 or next(iter(lengths)) < 5:
        raise ValueError("four aligned factor series with >=5 observations required")
    y = series[0]
    columns = [[1.0] * len(y), series[1], series[2], series[3]]
    design = list(zip(*columns))
    xtx = [[sum(row[i] * row[j] for row in design) for j in range(4)] for i in range(4)]
    xty = [sum(design[t][i] * y[t] for t in range(len(y))) for i in range(4)]
    beta = _solve(xtx, xty)
    fitted = [sum(design[t][j] * beta[j] for j in range(4)) for t in range(len(y))]
    residual = [y[t] - fitted[t] for t in range(len(y))]
    return {
        "alpha": beta[0], "market_beta": beta[1], "smb_beta": beta[2],
        "hml_beta": beta[3], "observations": len(y),
        "residual_std_error": sqrt(sum(value * value for value in residual) / (len(y) - 4)),
        "status": "ESTIMATED_OLS",
    }


def factor_style_allocation(weights, asset_exposures):
    normalized_weights = _weights(weights, "portfolio")
    if not isinstance(asset_exposures, Mapping) or set(normalized_weights) != set(asset_exposures):
        raise ValueError("weights and exposure assets must match")
    normalized_exposures = {}
    for asset, exposures in asset_exposures.items():
        if not isinstance(exposures, Mapping):
            raise ValueError(f"exposures for {asset} must be a mapping")
        normalized_exposures[asset] = {
            factor: _finite(value, f"{asset}.{factor}")
            for factor, value in exposures.items()
        }
    factors = set().union(*(set(values) for values in normalized_exposures.values()))
    return {
        factor: sum(
            normalized_weights[asset] * normalized_exposures[asset].get(factor, 0.0)
            for asset in normalized_weights
        )
        for factor in sorted(factors)
    }
