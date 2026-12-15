import math

def _f(value, name):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite")
    return x

def _cdf(x):
    return 0.5*(1+math.erf(x/math.sqrt(2)))

def black_scholes_price(spot, strike, time_to_expiry, risk_free_rate,
                        volatility, option_type="call", dividend_yield=0.0):
    s,k,t,r,v,q = [_f(x,n) for x,n in [
        (spot,"spot"),(strike,"strike"),(time_to_expiry,"time"),
        (risk_free_rate,"rate"),(volatility,"volatility"),(dividend_yield,"dividend")]]
    kind = str(option_type).lower()
    if s <= 0 or k <= 0 or t < 0 or v < 0 or kind not in ("call","put"):
        raise ValueError("invalid option inputs")
    if t == 0:
        return max(0,s-k) if kind == "call" else max(0,k-s)
    if v == 0:
        a,b = s*math.exp(-q*t),k*math.exp(-r*t)
        return max(0,a-b) if kind == "call" else max(0,b-a)
    root = math.sqrt(t)
    d1 = (math.log(s/k)+(r-q+v*v/2)*t)/(v*root)
    d2 = d1-v*root
    if kind == "call":
        return s*math.exp(-q*t)*_cdf(d1)-k*math.exp(-r*t)*_cdf(d2)
    return k*math.exp(-r*t)*_cdf(-d2)-s*math.exp(-q*t)*_cdf(-d1)

def put_call_parity(call_price, put_price, spot, strike, risk_free_rate,
                    time_to_expiry, dividend_yield=0.0):
    c,p,s,k,r,t,q = [_f(x,n) for x,n in [
        (call_price,"call"),(put_price,"put"),(spot,"spot"),(strike,"strike"),
        (risk_free_rate,"rate"),(time_to_expiry,"time"),(dividend_yield,"dividend")]]
    if min(c,p,s,k) < 0 or s == 0 or k == 0 or t < 0:
        raise ValueError("invalid parity inputs")
    theoretical = s*math.exp(-q*t)-k*math.exp(-r*t)
    return {"call_minus_put": c-p, "theoretical_difference": theoretical,
            "parity_residual": c-p-theoretical}

def option_greeks(spot, strike, time_to_expiry, risk_free_rate,
                  volatility, option_type="call", dividend_yield=0.0):
    s,k,t,r,v,q = [_f(x,n) for x,n in [
        (spot,"spot"),(strike,"strike"),(time_to_expiry,"time"),
        (risk_free_rate,"rate"),(volatility,"volatility"),(dividend_yield,"dividend")]]
    kind = str(option_type).lower()
    if s <= 0 or k <= 0 or t <= 0 or v <= 0 or kind not in ("call","put"):
        raise ValueError("Greeks require positive spot, strike, time and volatility")
    root = math.sqrt(t)
    d1 = (math.log(s/k)+(r-q+v*v/2)*t)/(v*root)
    d2 = d1-v*root
    pdf = math.exp(-d1*d1/2)/math.sqrt(2*math.pi)
    delta = math.exp(-q*t)*_cdf(d1)
    if kind == "put":
        delta -= math.exp(-q*t)
    gamma = math.exp(-q*t)*pdf/(s*v*root)
    vega = s*math.exp(-q*t)*pdf*root/100
    if kind == "call":
        theta = (-s*math.exp(-q*t)*pdf*v/(2*root)-r*k*math.exp(-r*t)*_cdf(d2)+q*s*math.exp(-q*t)*_cdf(d1))/365
        rho = k*t*math.exp(-r*t)*_cdf(d2)/100
    else:
        theta = (-s*math.exp(-q*t)*pdf*v/(2*root)+r*k*math.exp(-r*t)*_cdf(-d2)-q*s*math.exp(-q*t)*_cdf(-d1))/365
        rho = -k*t*math.exp(-r*t)*_cdf(-d2)/100
    return {"delta":delta,"gamma":gamma,"theta_per_day":theta,"vega_per_1pct":vega,"rho_per_1pct":rho}

def implied_volatility(market_price, spot, strike, time_to_expiry,
                       risk_free_rate, option_type="call", dividend_yield=0.0,
                       tolerance=1e-8, max_iterations=200):
    target = _f(market_price,"market_price")
    if target < 0:
        raise ValueError("market price cannot be negative")
    low, high = 1e-8, 5.0
    pl = black_scholes_price(spot,strike,time_to_expiry,risk_free_rate,low,option_type,dividend_yield)
    ph = black_scholes_price(spot,strike,time_to_expiry,risk_free_rate,high,option_type,dividend_yield)
    if target < pl-tolerance or target > ph+tolerance:
        raise ValueError("market price outside model bounds")
    for _ in range(int(max_iterations)):
        mid = (low+high)/2
        price = black_scholes_price(spot,strike,time_to_expiry,risk_free_rate,mid,option_type,dividend_yield)
        if abs(price-target) <= tolerance:
            return mid
        if price < target:
            low = mid
        else:
            high = mid
    return (low+high)/2

def futures_basis(futures_price, spot_price):
    f,s = _f(futures_price,"futures"),_f(spot_price,"spot")
    if s <= 0:
        raise ValueError("spot must be positive")
    return {"absolute_basis":f-s,"percentage_basis":(f-s)/s}

def futures_curve_classification(prices):
    x = [_f(v,"price") for v in prices]
    if len(x) < 2:
        raise ValueError("at least two prices required")
    if any(v <= 0 for v in x):
        state = "invalid_nonpositive_prices"
    elif all(x[i] <= x[i+1] for i in range(len(x)-1)):
        state = "contango"
    elif all(x[i] >= x[i+1] for i in range(len(x)-1)):
        state = "backwardation"
    else:
        state = "mixed"
    return {"classification":state,"prices":x}

def volatility_skew(strikes, implied_vols):
    k,v = [_f(x,"strike") for x in strikes],[_f(x,"volatility") for x in implied_vols]
    if len(k) != len(v) or len(k) < 2 or any(x <= 0 for x in k+v):
        raise ValueError("invalid volatility surface points")
    return [{"strike":a,"implied_volatility":b} for a,b in sorted(zip(k,v))]

def hedging_units(portfolio_delta, contract_delta, contract_multiplier=1):
    p,d,m = _f(portfolio_delta,"portfolio delta"),_f(contract_delta,"contract delta"),_f(contract_multiplier,"multiplier")
    if d == 0 or m <= 0:
        raise ValueError("invalid hedge contract")
    return -p/(d*m)
