"""Stage 02.10 Iran-market indicators, batch 5. Source-grounded pure calculations."""
from __future__ import annotations
import math


class IranIndicatorBatch5InputError(ValueError):
    """Raised when source data are invalid or cannot be aligned."""


def _series(values, name, *, nonnegative=False, integer=False):
    try:
        out = []
        for value in values:
            if value is None:
                out.append(None)
                continue
            number = float(value)
            if not math.isfinite(number):
                raise IranIndicatorBatch5InputError(f"{name} contains non-finite value")
            if nonnegative and number < 0:
                raise IranIndicatorBatch5InputError(f"{name} cannot be negative")
            if integer and not number.is_integer():
                raise IranIndicatorBatch5InputError(f"{name} must contain whole counts")
            out.append(int(number) if integer else number)
        return out
    except TypeError as exc:
        raise IranIndicatorBatch5InputError(f"{name} must be an iterable series") from exc
    except (ValueError, OverflowError) as exc:
        if isinstance(exc, IranIndicatorBatch5InputError):
            raise
        raise IranIndicatorBatch5InputError(f"{name} must be numeric or null") from exc


def _aligned(*items):
    if len({len(item) for item in items}) != 1:
        raise IranIndicatorBatch5InputError("input series lengths must match")


def free_float_change(previous_free_float_shares, current_free_float_shares):
    """Absolute and percentage change in provider-reported free-float shares."""
    previous = _series(previous_free_float_shares, "previous_free_float_shares", nonnegative=True)
    current = _series(current_free_float_shares, "current_free_float_shares", nonnegative=True)
    _aligned(previous, current)
    absolute, percent = [], []
    for old, new in zip(previous, current):
        if old is None or new is None:
            absolute.append(None)
            percent.append(None)
        else:
            delta = new - old
            absolute.append(delta)
            percent.append(None if old == 0 else (delta / old) * 100.0)
    return {"free_float_change_shares": absolute, "free_float_change_percent": percent}


def volume_to_free_float_ratio(traded_volume, free_float_shares):
    """Turnover ratio: source-reported traded shares divided by free-float shares."""
    volume = _series(traded_volume, "traded_volume", nonnegative=True)
    free_float = _series(free_float_shares, "free_float_shares", nonnegative=True)
    _aligned(volume, free_float)
    return [None if v is None or f is None or f == 0 else v / f for v, f in zip(volume, free_float)]


def dividend_adjusted_return(close_prices, cash_dividends_per_share, previous_close=None):
    """Simple total return per period: (current close - prior close + cash DPS) / prior close.

    close_prices and cash_dividends_per_share must use the same currency/share basis and
    corporate-action convention. The first result is null unless previous_close is given.
    Do not pass dividend-adjusted prices together with dividends (that double counts DPS).
    """
    closes = _series(close_prices, "close_prices", nonnegative=True)
    dividends = _series(cash_dividends_per_share, "cash_dividends_per_share", nonnegative=True)
    _aligned(closes, dividends)
    prior = None
    if previous_close is not None:
        prior_values = _series([previous_close], "previous_close", nonnegative=True)
        prior = prior_values[0]
    result = []
    for close, dividend in zip(closes, dividends):
        if close is None or dividend is None or prior is None or prior == 0:
            result.append(None)
        else:
            result.append((close - prior + dividend) / prior)
        prior = close
    return result


def equal_weight_index_return(constituent_returns):
    """Arithmetic mean of constituent period returns with fixed equal weights.

    Input is {symbol: return_series}; a period is null if any constituent return is null.
    This avoids silently changing the constituent universe or weights when data are missing.
    Returns are decimal fractions (e.g. 0.01 = 1%).
    """
    if not isinstance(constituent_returns, dict) or not constituent_returns:
        raise IranIndicatorBatch5InputError("constituent_returns must be a non-empty symbol-to-series mapping")
    normalized = {}
    for symbol, values in constituent_returns.items():
        if not isinstance(symbol, str) or not symbol.strip():
            raise IranIndicatorBatch5InputError("constituent symbols must be non-empty strings")
        normalized[symbol] = _series(values, f"returns[{symbol}]")
    _aligned(*normalized.values())
    count = len(normalized)
    length = len(next(iter(normalized.values())))
    result = []
    for i in range(length):
        values = [series[i] for series in normalized.values()]
        result.append(None if any(value is None for value in values) else sum(values) / count)
    return {"equal_weight_return": result, "constituent_count": [count] * length}


def rolling_symbol_index_correlation(symbol_returns, index_returns, window=20):
    """Pearson rolling correlation of aligned symbol and total-index returns."""
    symbol = _series(symbol_returns, "symbol_returns")
    index = _series(index_returns, "index_returns")
    _aligned(symbol, index)
    try:
        period = int(window)
    except (TypeError, ValueError, OverflowError) as exc:
        raise IranIndicatorBatch5InputError("window must be an integer >= 2") from exc
    if isinstance(window, bool) or period != window or period < 2:
        raise IranIndicatorBatch5InputError("window must be an integer >= 2")
    output = [None] * len(symbol)
    for end in range(period - 1, len(symbol)):
        xs = symbol[end - period + 1:end + 1]
        ys = index[end - period + 1:end + 1]
        if any(value is None for value in xs + ys):
            continue
        mean_x = sum(xs) / period
        mean_y = sum(ys) / period
        dx = [value - mean_x for value in xs]
        dy = [value - mean_y for value in ys]
        ssx = sum(value * value for value in dx)
        ssy = sum(value * value for value in dy)
        if ssx == 0 or ssy == 0:
            continue
        covariance = sum(x * y for x, y in zip(dx, dy))
        output[end] = covariance / math.sqrt(ssx * ssy)
    return output


INDICATORS = {
    "IRAN_FREE_FLOAT_CHANGE": ("iran_market", "previous_free_float_shares,current_free_float_shares", "none", "Absolute and percentage change in source-reported free-float shares"),
    "IRAN_VOLUME_TO_FREE_FLOAT_RATIO": ("iran_market", "traded_volume,free_float_shares", "none", "Source-reported traded volume divided by free-float shares"),
    "IRAN_DIVIDEND_ADJUSTED_RETURN": ("iran_market", "close_prices,cash_dividends_per_share,previous_close", "none", "Total return including cash DPS on a consistent corporate-action basis"),
    "IRAN_EQUAL_WEIGHT_INDEX_RETURN": ("iran_market", "constituent_returns", "none", "Equal-weight arithmetic mean of constituent returns with fixed constituent set"),
    "IRAN_SYMBOL_INDEX_ROLLING_CORRELATION": ("iran_market", "symbol_returns,index_returns", "window=20", "Rolling Pearson correlation of aligned symbol and total-index returns"),
}
FUNCTIONS = {
    "IRAN_FREE_FLOAT_CHANGE": free_float_change,
    "IRAN_VOLUME_TO_FREE_FLOAT_RATIO": volume_to_free_float_ratio,
    "IRAN_DIVIDEND_ADJUSTED_RETURN": dividend_adjusted_return,
    "IRAN_EQUAL_WEIGHT_INDEX_RETURN": equal_weight_index_return,
    "IRAN_SYMBOL_INDEX_ROLLING_CORRELATION": rolling_symbol_index_correlation,
}
