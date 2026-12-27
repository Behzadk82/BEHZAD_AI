import math

def _finite(value, name):
    if isinstance(value, bool):
        raise TypeError(f"{name} must be numeric")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value

def calculate_returns(prices):
    p = [_finite(x, "price") for x in prices]
    if len(p) < 2 or any(x <= 0 for x in p):
        raise ValueError("At least two positive prices required")
    return [p[i] / p[i-1] - 1 for i in range(1, len(p))]

def maximum_drawdown(equity):
    values = [_finite(x, "equity") for x in equity]
    if not values or values[0] <= 0 or any(x < 0 for x in values):
        raise ValueError("Equity must start positive and stay non-negative")
    peak, worst = values[0], 0.0
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return abs(worst)

def performance_metrics(returns, periods_per_year=252):
    r = [_finite(x, "return") for x in returns]
    if not r:
        raise ValueError("Returns cannot be empty")
    if any(x < -1 for x in r):
        raise ValueError("Returns cannot be below -100%")
    if isinstance(periods_per_year, bool) or not isinstance(periods_per_year, int) or periods_per_year <= 0:
        raise ValueError("Invalid periods_per_year")
    equity = [1.0]
    for x in r:
        equity.append(equity[-1] * (1 + x))
    mean = sum(r) / len(r)
    variance = sum((x-mean)**2 for x in r) / len(r)
    gains = sum(x for x in r if x > 0)
    losses = abs(sum(x for x in r if x < 0))
    drawdown = maximum_drawdown(equity)
    total = equity[-1] - 1
    return {
        "observations": len(r),
        "total_return": total,
        "annualized_return": equity[-1] ** (periods_per_year / len(r)) - 1 if equity[-1] > 0 else None,
        "annualized_volatility": math.sqrt(variance * periods_per_year),
        "sharpe_ratio": mean / math.sqrt(variance) * math.sqrt(periods_per_year) if variance else None,
        "win_rate": sum(x > 0 for x in r) / len(r),
        "profit_factor": gains / losses if losses else (None if gains == 0 else float("inf")),
        "expectancy": mean,
        "maximum_drawdown": drawdown,
        "recovery_factor": total / drawdown if drawdown else None
    }

def run_backtest(prices, signals, fee_bps=0, slippage_bps=0, periods_per_year=252):
    p = [_finite(x, "price") for x in prices]
    s = [_finite(x, "signal") for x in signals]
    if len(p) != len(s) or len(p) < 2 or any(x <= 0 for x in p):
        raise ValueError("Equal-length positive prices and signals required")
    if any(x < -1 or x > 1 for x in s):
        raise ValueError("Signals must be between -1 and 1")
    fee = _finite(fee_bps, "fee_bps") / 10000
    slip = _finite(slippage_bps, "slippage_bps") / 10000
    if fee < 0 or slip < 0:
        raise ValueError("Costs cannot be negative")
    market = calculate_returns(p)
    strategy, turnover, previous = [], [], 0.0
    for i, ret in enumerate(market):
        position = s[i]
        traded = abs(position - previous)
        strategy.append(position * ret - traded * (fee + slip))
        turnover.append(traded)
        previous = position
    result = performance_metrics(strategy, periods_per_year)
    result.update({
        "total_turnover": sum(turnover),
        "average_turnover": sum(turnover) / len(turnover),
        "fee_bps": fee_bps,
        "slippage_bps": slippage_bps,
        "signal_timing": "signal[i] applies to return from price[i] to price[i+1]"
    })
    return result

def walk_forward_splits(length, train_size, test_size, step=None):
    if any(isinstance(x, bool) or not isinstance(x, int) or x < 1 for x in (length, train_size, test_size)):
        raise ValueError("Sizes must be positive integers")
    step = test_size if step is None else step
    if isinstance(step, bool) or not isinstance(step, int) or step < 1:
        raise ValueError("step must be positive")
    result, start = [], 0
    while start + train_size + test_size <= length:
        end = start + train_size
        result.append({"train": (start, end), "test": (end, end + test_size)})
        start += step
    return result

def benchmark_comparison(strategy_returns, benchmark_returns):
    a = [_finite(x, "strategy_return") for x in strategy_returns]
    b = [_finite(x, "benchmark_return") for x in benchmark_returns]
    if not a or len(a) != len(b):
        raise ValueError("Nonempty equal-length series required")
    active = [x-y for x, y in zip(a, b)]
    mean = sum(active) / len(active)
    variance = sum((x-mean)**2 for x in active) / len(active)
    return {
        "strategy_total_return": math.prod(1+x for x in a)-1,
        "benchmark_total_return": math.prod(1+x for x in b)-1,
        "active_return_sum": sum(active),
        "tracking_error": math.sqrt(variance * 252),
        "information_ratio": mean / math.sqrt(variance) * math.sqrt(252) if variance else None
    }
