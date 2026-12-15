import math

def _vector(values, name, minimum=1):
    if values is None:
        raise ValueError(f"{name} is required")
    x = [float(v) for v in values]
    if len(x) < minimum or any(not math.isfinite(v) for v in x):
        raise ValueError(f"invalid {name}")
    return x

def normalize_weights(weights):
    w = _vector(weights, "weights")
    if any(v < 0 for v in w) or sum(w) <= 0:
        raise ValueError("invalid weights")
    total = sum(w)
    return [v/total for v in w]

def weighted_return(weights, asset_returns):
    w, r = normalize_weights(weights), _vector(asset_returns, "asset_returns")
    if len(w) != len(r):
        raise ValueError("length mismatch")
    return sum(a*b for a,b in zip(w,r))

def portfolio_return_series(weights, asset_return_series):
    w = normalize_weights(weights)
    if len(w) != len(asset_return_series):
        raise ValueError("asset count mismatch")
    series = [_vector(x, "asset series") for x in asset_return_series]
    if len({len(x) for x in series}) != 1:
        raise ValueError("series length mismatch")
    return [sum(w[i]*series[i][t] for i in range(len(w)))
            for t in range(len(series[0]))]

def portfolio_variance(weights, covariance_matrix):
    w = normalize_weights(weights)
    n = len(w)
    if len(covariance_matrix) != n or any(len(row) != n for row in covariance_matrix):
        raise ValueError("covariance matrix dimensions mismatch")
    m = [[float(v) for v in row] for row in covariance_matrix]
    if any(not math.isfinite(v) for row in m for v in row):
        raise ValueError("non-finite covariance")
    for i in range(n):
        for j in range(n):
            if abs(m[i][j]-m[j][i]) > 1e-8:
                raise ValueError("covariance matrix must be symmetric")
    result = sum(w[i]*m[i][j]*w[j] for i in range(n) for j in range(n))
    if result < -1e-10:
        raise ValueError("negative portfolio variance")
    return max(0.0, result)

def portfolio_volatility(weights, covariance_matrix):
    return math.sqrt(portfolio_variance(weights, covariance_matrix))

def diversification_report(weights, asset_names=None):
    w = normalize_weights(weights)
    names = asset_names or [f"asset_{i}" for i in range(len(w))]
    if len(names) != len(w):
        raise ValueError("asset_names length mismatch")
    hhi = sum(x*x for x in w)
    return {"positions": [{"asset": str(names[i]), "weight": w[i]} for i in range(len(w))],
            "hhi": hhi, "effective_positions": 1/hhi,
            "largest_weight": max(w), "active_share": None,
            "active_share_note": "Requires benchmark constituent weights."}

def rebalance_trades(current_weights, target_weights, portfolio_value):
    a, b = normalize_weights(current_weights), normalize_weights(target_weights)
    value = float(portfolio_value)
    if len(a) != len(b) or not math.isfinite(value) or value < 0:
        raise ValueError("invalid rebalance inputs")
    return [{"asset_index": i, "current_weight": a[i], "target_weight": b[i],
             "trade_value": (b[i]-a[i])*value} for i in range(len(a))]

def performance_attribution(weights, asset_returns, benchmark_return=None):
    w, r = normalize_weights(weights), _vector(asset_returns, "asset_returns")
    if len(w) != len(r):
        raise ValueError("length mismatch")
    contributions = [w[i]*r[i] for i in range(len(w))]
    total = sum(contributions)
    result = {"contributions": contributions, "portfolio_return": total}
    if benchmark_return is not None:
        b = float(benchmark_return)
        if not math.isfinite(b):
            raise ValueError("invalid benchmark")
        result.update(benchmark_return=b, active_return=total-b)
    return result

def tracking_error(portfolio_returns, benchmark_returns, periods_per_year=1):
    p, b = _vector(portfolio_returns, "portfolio_returns", 2), _vector(benchmark_returns, "benchmark_returns", 2)
    factor = float(periods_per_year)
    if len(p) != len(b) or not math.isfinite(factor) or factor <= 0:
        raise ValueError("invalid tracking error inputs")
    d = [x-y for x,y in zip(p,b)]
    mean = sum(d)/len(d)
    return math.sqrt(sum((x-mean)**2 for x in d)/(len(d)-1)*factor)

def portfolio_stress_test(weights, asset_shocks, portfolio_value):
    w, s = normalize_weights(weights), _vector(asset_shocks, "asset_shocks")
    value = float(portfolio_value)
    if len(w) != len(s) or not math.isfinite(value) or value < 0 or any(x < -1 for x in s):
        raise ValueError("invalid portfolio stress inputs")
    shock = sum(a*b for a,b in zip(w,s))
    return {"portfolio_shock": shock, "pnl": value*shock,
            "stressed_value": value*(1+shock)}
