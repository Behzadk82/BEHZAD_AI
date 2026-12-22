from __future__ import annotations
import math
class MacroInputError(ValueError): pass
def _s(x,n):
    if not isinstance(x,(list,tuple)) or len(x)<2: raise MacroInputError(f"{n} needs at least two observations")
    out=[]
    for i,v in enumerate(x):
        try: z=float(v)
        except (TypeError,ValueError): raise MacroInputError(f"{n}[{i}] must be numeric")
        if not math.isfinite(z): raise MacroInputError(f"{n}[{i}] must be finite")
        out.append(z)
    return out
def real_interest_rate(nominal_rate,inflation_rate):
    n=float(nominal_rate); i=float(inflation_rate)
    if not math.isfinite(n) or not math.isfinite(i) or i==-1: raise MacroInputError("invalid rate inputs")
    return (1+n)/(1+i)-1
def yoy_change(values,periods=12):
    x=_s(values,"values")
    if not isinstance(periods,int) or periods<1 or len(x)<=periods: raise MacroInputError("invalid periods")
    if x[-periods-1]==0: raise MacroInputError("base observation cannot be zero")
    return x[-1]/x[-periods-1]-1
def correlation(x,y):
    a=_s(x,"x"); b=_s(y,"y")
    if len(a)!=len(b): raise MacroInputError("series lengths must match")
    ma=sum(a)/len(a); mb=sum(b)/len(b); da=[v-ma for v in a]; db=[v-mb for v in b]
    den=math.sqrt(sum(v*v for v in da)*sum(v*v for v in db))
    return None if den==0 else sum(u*v for u,v in zip(da,db))/den
def rolling_correlation(x,y,window):
    a=_s(x,"x"); b=_s(y,"y")
    if len(a)!=len(b) or not isinstance(window,int) or window<2 or window>len(a): raise MacroInputError("invalid rolling window or lengths")
    return [correlation(a[i-window+1:i+1],b[i-window+1:i+1]) for i in range(window-1,len(a))]
def beta(asset_returns,benchmark_returns):
    a=_s(asset_returns,"asset_returns"); b=_s(benchmark_returns,"benchmark_returns")
    if len(a)!=len(b): raise MacroInputError("series lengths must match")
    mb=sum(b)/len(b); ma=sum(a)/len(a); var=sum((v-mb)**2 for v in b)/(len(b)-1)
    if var==0: return None
    cov=sum((u-ma)*(v-mb) for u,v in zip(a,b))/(len(a)-1)
    return cov/var

# BEHZAD_PHASE_06_MACRO_INTERMARKET_EXTENSIONS

def yield_curve_slope(long_rate, short_rate):
    """Long-minus-short yield spread; rates must use the same unit."""
    long_rate = float(long_rate)
    short_rate = float(short_rate)
    if not math.isfinite(long_rate) or not math.isfinite(short_rate):
        raise MacroInputError("rates must be finite")
    return long_rate - short_rate


def rate_differential(domestic_rate, foreign_rate):
    domestic_rate = float(domestic_rate)
    foreign_rate = float(foreign_rate)
    if not math.isfinite(domestic_rate) or not math.isfinite(foreign_rate):
        raise MacroInputError("rates must be finite")
    return domestic_rate - foreign_rate


def inflation_adjusted_return(nominal_return, inflation_rate):
    nominal = float(nominal_return)
    inflation = float(inflation_rate)
    if not math.isfinite(nominal) or not math.isfinite(inflation):
        raise MacroInputError("returns and inflation must be finite")
    if nominal <= -1 or inflation <= -1:
        raise MacroInputError("rates must be greater than -100%")
    return (1 + nominal) / (1 + inflation) - 1


def series_change(values):
    x = _s(values, "values")
    if x[0] == 0:
        raise MacroInputError("base observation cannot be zero")
    return {
        "absolute_change": x[-1] - x[0],
        "percentage_change": x[-1] / x[0] - 1,
        "observations": len(x),
    }


def intermarket_correlations(series, benchmark_key=None):
    if not isinstance(series, dict) or len(series) < 2:
        raise MacroInputError("at least two named series are required")

    clean = {}
    for name, values in series.items():
        clean[str(name)] = _s(values, str(name))

    lengths = {len(values) for values in clean.values()}
    if len(lengths) != 1:
        raise MacroInputError("all intermarket series must have equal lengths")

    names = list(clean)
    matrix = {}
    for left in names:
        matrix[left] = {}
        for right in names:
            matrix[left][right] = correlation(clean[left], clean[right])

    benchmark = {}
    if benchmark_key is not None:
        if benchmark_key not in clean:
            raise MacroInputError("benchmark_key not found")
        benchmark = {
            name: correlation(values, clean[benchmark_key])
            for name, values in clean.items()
        }

    return {
        "correlation_matrix": matrix,
        "benchmark_correlations": benchmark,
        "observations": next(iter(lengths)),
        "method": "pearson_correlation",
        "causality_claimed": False,
    }


def macro_intermarket_snapshot(indicators, series=None):
    if not isinstance(indicators, dict):
        raise MacroInputError("indicators must be a dictionary")

    available = {}
    missing = []
    for key, value in indicators.items():
        if value is None:
            missing.append(str(key))
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise MacroInputError(f"{key} must be numeric or None")
        if not math.isfinite(number):
            raise MacroInputError(f"{key} must be finite")
        available[str(key)] = number

    correlations = (
        intermarket_correlations(series)
        if series is not None else None
    )

    return {
        "stage": "06",
        "indicators": available,
        "missing_indicators": missing,
        "intermarket": correlations,
        "status": "complete" if not missing else "partial",
        "investment_signal": False,
    }


# BEHZAD_PHASE_06_MACRO_DATA_ALIGNMENT_AND_TRANSMISSION_V1

def align_macro_series(series, expected_frequency=None):
    """Align named observation rows on exact period_end keys without interpolation."""
    if not isinstance(series, dict) or len(series) < 2:
        raise MacroInputError("at least two named macro series are required")
    aligned = {}
    frequencies = set()
    for name, rows in series.items():
        if not isinstance(rows, (list, tuple)) or len(rows) < 2:
            raise MacroInputError(f"{name} needs at least two observations")
        values = {}
        frequency = None
        for row in rows:
            if not isinstance(row, dict) or not row.get("period_end"):
                raise MacroInputError(f"{name} observations require period_end and value")
            period = str(row["period_end"])
            if period in values:
                raise MacroInputError(f"{name} contains duplicate period_end {period}")
            try:
                value = float(row["value"])
            except (TypeError, ValueError):
                raise MacroInputError(f"{name} contains a non-numeric value")
            if not math.isfinite(value):
                raise MacroInputError(f"{name} contains a non-finite value")
            row_frequency = row.get("frequency")
            if row_frequency:
                if frequency is None:
                    frequency = row_frequency
                elif frequency != row_frequency:
                    raise MacroInputError(f"{name} mixes observation frequencies")
            values[period] = value
        if frequency:
            frequencies.add(frequency)
        aligned[str(name)] = values
    if expected_frequency is not None and frequencies and frequencies != {expected_frequency}:
        raise MacroInputError("series frequency does not match expected_frequency")
    if len(frequencies) > 1:
        raise MacroInputError("frequency mismatch; explicit aggregation is required")
    common = sorted(set.intersection(*(set(v) for v in aligned.values())))
    if len(common) < 2:
        raise MacroInputError("fewer than two common periods after exact alignment")
    return {
        "periods": common,
        "frequency": next(iter(frequencies)) if frequencies else expected_frequency,
        "series": {name: [values[p] for p in common] for name, values in aligned.items()},
        "dropped_periods": {
            name: sorted(set(values) - set(common)) for name, values in aligned.items()
        },
        "interpolation_applied": False,
        "forward_fill_applied": False,
    }


def lagged_correlation(leading, following, max_lag=3):
    """Positive lag k pairs leading[t] with following[t+k]; this is association, not causality."""
    x = _s(leading, "leading")
    y = _s(following, "following")
    if len(x) != len(y):
        raise MacroInputError("series lengths must match after alignment")
    if isinstance(max_lag, bool) or not isinstance(max_lag, int) or max_lag < 0:
        raise MacroInputError("max_lag must be a non-negative integer")
    if max_lag >= len(x) - 1:
        raise MacroInputError("max_lag leaves fewer than two paired observations")
    results = []
    for lag in range(max_lag + 1):
        left = x[:len(x)-lag] if lag else x
        right = y[lag:] if lag else y
        results.append({
            "lag_periods": lag,
            "correlation": correlation(left, right),
            "sample_count": len(left),
            "interpretation": "leading_series_precedes_target_by_periods" if lag else "contemporaneous",
        })
    return {
        "method": "lagged_pearson_association",
        "results": results,
        "causality_claimed": False,
        "warning": "Lagged correlation does not establish causal transmission.",
    }


def macro_shock_transmission_analysis(
    shock_series_code, target_series_code, shock_values, target_values,
    frequency, max_lag=3, capital_flow_series_code=None,
    capital_flow_values=None,
):
    """Estimate lagged associations; capital-flow values must be externally sourced."""
    transmission = lagged_correlation(shock_values, target_values, max_lag)
    flow_result = None
    if capital_flow_values is not None:
        if capital_flow_series_code is None:
            raise MacroInputError("capital_flow_series_code is required with capital_flow_values")
        if len(capital_flow_values) != len(shock_values):
            raise MacroInputError("capital-flow series must be aligned to the shock series")
        flow_result = lagged_correlation(shock_values, capital_flow_values, max_lag)
    return {
        "shock_series_code": str(shock_series_code),
        "target_series_code": str(target_series_code),
        "capital_flow_series_code": capital_flow_series_code,
        "frequency": str(frequency),
        "max_lag": max_lag,
        "sample_count": len(_s(shock_values, "shock_values")),
        "method": "lagged_pearson_association",
        "shock_to_target": transmission,
        "shock_to_capital_flow": flow_result,
        "causality_claimed": False,
        "synthetic_data_used": False,
    }


def _macro_scalar(value, field):
    if isinstance(value, bool):
        raise MacroInputError(f"{field} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise MacroInputError(f"{field} must be numeric")
    if not math.isfinite(number):
        raise MacroInputError(f"{field} must be finite")
    return number


def derive_macro_metrics(inputs):
    """Calculate transparent same-period macro spreads and balances from supplied observations."""
    if not isinstance(inputs, dict):
        raise MacroInputError("inputs must be a dictionary")
    result = {}
    if "nominal_rate" in inputs and "inflation_rate" in inputs:
        result["real_interest_rate"] = real_interest_rate(
            _macro_scalar(inputs["nominal_rate"], "nominal_rate"),
            _macro_scalar(inputs["inflation_rate"], "inflation_rate"),
        )
    if "long_bond_yield" in inputs and "short_bond_yield" in inputs:
        result["yield_curve_slope"] = yield_curve_slope(
            _macro_scalar(inputs["long_bond_yield"], "long_bond_yield"),
            _macro_scalar(inputs["short_bond_yield"], "short_bond_yield"),
        )
    if "domestic_rate" in inputs and "foreign_rate" in inputs:
        result["rate_differential"] = rate_differential(
            _macro_scalar(inputs["domestic_rate"], "domestic_rate"),
            _macro_scalar(inputs["foreign_rate"], "foreign_rate"),
        )
    if "exports" in inputs and "imports" in inputs:
        exports = _macro_scalar(inputs["exports"], "exports")
        imports = _macro_scalar(inputs["imports"], "imports")
        result["trade_balance"] = exports - imports
    if "budget_balance" in inputs and "gdp" in inputs:
        balance = _macro_scalar(inputs["budget_balance"], "budget_balance")
        gdp = _macro_scalar(inputs["gdp"], "gdp")
        if gdp == 0:
            raise MacroInputError("GDP denominator cannot be zero")
        result["budget_balance_to_gdp"] = balance / gdp
    return {
        "status": "calculated" if result else "unavailable",
        "metrics": result,
        "inputs_used": sorted(inputs),
        "assumptions": ["All inputs must refer to compatible periods, units and currency."],
        "causality_claimed": False,
    }
