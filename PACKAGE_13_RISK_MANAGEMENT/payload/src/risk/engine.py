import math

def _values(values, name, minimum=1):
    if values is None:
        raise ValueError(f"{name} is required")
    result = [float(x) for x in values]
    if len(result) < minimum or any(not math.isfinite(x) for x in result):
        raise ValueError(f"invalid {name}")
    return result

def volatility(returns, periods_per_year=1):
    x = _values(returns, "returns", 2)
    p = float(periods_per_year)
    if not math.isfinite(p) or p <= 0:
        raise ValueError("periods_per_year must be positive")
    mean = sum(x)/len(x)
    variance = sum((v-mean)**2 for v in x)/(len(x)-1)
    return math.sqrt(variance), math.sqrt(variance*p)

def drawdown_series(equity):
    x = _values(equity, "equity")
    peak, result = x[0], []
    for value in x:
        peak = max(peak, value)
        result.append(value/peak-1 if peak > 0 else None)
    return result

def maximum_drawdown(equity):
    values = [x for x in drawdown_series(equity) if x is not None]
    return abs(min(values)) if values else None

def historical_var(returns, confidence=0.95):
    x = sorted(_values(returns, "returns"))
    c = float(confidence)
    if not 0 < c < 1:
        raise ValueError("confidence must be between 0 and 1")
    pos = (1-c)*(len(x)-1)
    lo, hi = math.floor(pos), math.ceil(pos)
    q = x[lo] + (x[hi]-x[lo])*(pos-lo)
    return max(0.0, -q)

def historical_expected_shortfall(returns, confidence=0.95):
    x = sorted(_values(returns, "returns"))
    c = float(confidence)
    if not 0 < c < 1:
        raise ValueError("confidence must be between 0 and 1")
    remaining = (1-c)*len(x)
    total, mass = 0.0, remaining
    for value in x:
        weight = min(1.0, remaining)
        total += value*weight
        remaining -= weight
        if remaining <= 1e-12:
            break
    return max(0.0, -total/mass)

def stress_test(portfolio_value, shocks):
    value = float(portfolio_value)
    if not math.isfinite(value) or value < 0 or not isinstance(shocks, dict) or not shocks:
        raise ValueError("invalid stress inputs")
    result = {}
    for name, shock in shocks.items():
        shock = float(shock)
        if not math.isfinite(shock) or shock < -1:
            raise ValueError(f"invalid shock: {name}")
        result[str(name)] = {"shock": shock, "pnl": value*shock,
                             "stressed_value": value*(1+shock)}
    return result

def concentration(weights):
    x = _values(weights, "weights")
    if any(v < 0 for v in x) or sum(x) <= 0:
        raise ValueError("invalid weights")
    total = sum(x)
    w = [v/total for v in x]
    hhi = sum(v*v for v in w)
    return {"weights": w, "hhi": hhi,
            "effective_positions": 1/hhi, "largest_weight": max(w)}

def risk_report(returns, equity=None, confidence=0.95, periods_per_year=1):
    x = _values(returns, "returns", 2)
    period_vol, annual_vol = volatility(x, periods_per_year)
    result = {"observations": len(x), "volatility_period": period_vol,
              "volatility_annualized": annual_vol,
              "historical_var": historical_var(x, confidence),
              "historical_expected_shortfall": historical_expected_shortfall(x, confidence)}
    if equity is not None:
        result["maximum_drawdown"] = maximum_drawdown(equity)
    return result
