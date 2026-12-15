"""CODE98: first five missing Stage-02 indicator implementations.
Deterministic calculation only; no trading signals and no synthetic inputs.
"""
from __future__ import annotations
import math

class IndicatorInputError(ValueError):
    pass

def _values(values, name):
    if values is None:
        raise IndicatorInputError(f"{name} is required")
    try:
        out = [None if x is None else float(x) for x in values]
    except (TypeError, ValueError) as exc:
        raise IndicatorInputError(f"{name} must contain numbers or null") from exc
    if not out:
        raise IndicatorInputError(f"{name} cannot be empty")
    if any(x is not None and not math.isfinite(x) for x in out):
        raise IndicatorInputError(f"{name} contains non-finite value")
    return out

def _period(n, name="period"):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise IndicatorInputError(f"{name} must be a positive integer")

def _same(*xs):
    if len({len(x) for x in xs}) != 1:
        raise IndicatorInputError("input series lengths differ")

def _sma(x, n):
    out = [None] * len(x)
    for i in range(n - 1, len(x)):
        w = x[i-n+1:i+1]
        if all(v is not None for v in w):
            out[i] = sum(w) / n
    return out

def vortex(high, low, close, period=14):
    h, l, c = (_values(high, "high"), _values(low, "low"), _values(close, "close"))
    _same(h, l, c); _period(period)
    for i, (hi, lo) in enumerate(zip(h, l)):
        if hi is not None and lo is not None and hi < lo:
            raise IndicatorInputError(f"high below low at index {i}")
    tr = [None] * len(c); vm_plus = [None] * len(c); vm_minus = [None] * len(c)
    for i in range(1, len(c)):
        if None in (h[i], l[i], c[i-1], h[i-1], l[i-1]):
            continue
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
        vm_plus[i] = abs(h[i]-l[i-1])
        vm_minus[i] = abs(l[i]-h[i-1])
    plus = [None] * len(c); minus = [None] * len(c)
    for i in range(period, len(c)):
        a, b, t = vm_plus[i-period+1:i+1], vm_minus[i-period+1:i+1], tr[i-period+1:i+1]
        if any(v is None for v in a+b+t):
            continue
        den = sum(t)
        if den > 0:
            plus[i] = sum(a)/den
            minus[i] = sum(b)/den
    return {"vortex_plus": plus, "vortex_minus": minus}

def linear_regression_indicator(values, period=14):
    x = _values(values, "values"); _period(period)
    slope = [None] * len(x)
    intercept = [None] * len(x); r_squared = [None] * len(x)
    xs = list(range(period)); xm = (period - 1) / 2
    ssx = sum((v-xm)**2 for v in xs)
    for i in range(period-1, len(x)):
        w = x[i-period+1:i+1]
        if any(v is None for v in w):
            continue
        ym = sum(w)/period
        sl = sum((a-xm)*(b-ym) for a,b in zip(xs,w))/ssx if ssx else 0.0
        it = ym - sl*xm
        sst = sum((v-ym)**2 for v in w)
        ssr = sum((v-(it+sl*j))**2 for j,v in enumerate(w))
        slope[i] = sl; intercept[i] = it
        r_squared[i] = 1.0 if sst == 0 else max(0.0, min(1.0, 1.0-ssr/sst))
    return {"slope": slope, "intercept": intercept, "r_squared": r_squared}

def stochastic(high, low, close, k_period=14, d_period=3):
    h, l, c = (_values(high, "high"), _values(low, "low"), _values(close, "close"))
    _same(h,l,c); _period(k_period, "k_period"); _period(d_period, "d_period")
    for i,(hi,lo,cl) in enumerate(zip(h,l,c)):
        if None not in (hi,lo,cl) and (hi < lo or cl < 0):
            raise IndicatorInputError(f"invalid OHLC at index {i}")
    k = [None] * len(c)
    for i in range(k_period-1, len(c)):
        hh, ll = h[i-k_period+1:i+1], l[i-k_period+1:i+1]
        if c[i] is None or any(v is None for v in hh+ll):
            continue
        top, bottom = max(hh), min(ll)
        k[i] = 50.0 if top == bottom else 100.0*(c[i]-bottom)/(top-bottom)
    return {"k": k, "d": _sma(k, d_period)}

def relative_vigor_index(open, high, low, close, period=10, signal=4):
    o,h,l,c = (_values(open,"open"),_values(high,"high"),_values(low,"low"),_values(close,"close"))
    _same(o,h,l,c); _period(period); _period(signal,"signal")
    numerator=[None]*len(c); denominator=[None]*len(c)
    for i in range(len(c)):
        if None in (o[i],h[i],l[i],c[i]): continue
        if h[i] < l[i]: raise IndicatorInputError(f"high below low at index {i}")
        numerator[i]=c[i]-o[i]; denominator[i]=h[i]-l[i]
    num, den = _sma(numerator,period), _sma(denominator,period)
    line=[None if a is None or b in (None,0) else a/b for a,b in zip(num,den)]
    return {"rvi":line,"signal":_sma(line,signal)}

def cmo(close, period=14):
    x=_values(close,"close"); _period(period)
    gains=[None]*len(x); losses=[None]*len(x)
    for i in range(1,len(x)):
        if x[i] is None or x[i-1] is None: continue
        change=x[i]-x[i-1]; gains[i]=max(change,0.0); losses[i]=max(-change,0.0)
    up, down = _sma(gains,period), _sma(losses,period)
    out=[None]*len(x)
    for i,(a,b) in enumerate(zip(up,down)):
        if a is None or b is None: continue
        out[i]=0.0 if a+b==0 else 100.0*(a-b)/(a+b)
    return {"value":out}

INDICATORS = {
    "VORTEX": ("trend", "high,low,close", "period", "Vortex positive and negative movement ratios"),
    "LINEAR_REGRESSION_INDICATOR": ("trend", "values", "period", "Rolling linear-regression endpoint, slope, intercept and R-squared"),
    "STOCHASTIC": ("momentum", "high,low,close", "k_period,d_period", "Stochastic %K and %D"),
    "RVI": ("momentum", "open,high,low,close", "period,signal", "Relative Vigor Index and signal line"),
    "CMO": ("momentum", "close", "period", "Chande Momentum Oscillator"),
}
FUNCTIONS = {
    "VORTEX": vortex,
    "LINEAR_REGRESSION_INDICATOR": linear_regression_indicator,
    "STOCHASTIC": stochastic,
    "RVI": relative_vigor_index,
    "CMO": cmo,
}
