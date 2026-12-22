"""Stage 02 Iran-market indicators, batch 3. Pure source-grounded calculations."""
from __future__ import annotations
import math

class IranIndicatorBatch3InputError(ValueError):
    pass

def _series(values, name, *, nonnegative=False, integer=False):
    try:
        out = []
        for value in values:
            if value is None:
                out.append(None)
                continue
            number = float(value)
            if not math.isfinite(number):
                raise IranIndicatorBatch3InputError(f"{name} contains non-finite value")
            if nonnegative and number < 0:
                raise IranIndicatorBatch3InputError(f"{name} cannot be negative")
            if integer and not number.is_integer():
                raise IranIndicatorBatch3InputError(f"{name} must contain whole counts")
            out.append(int(number) if integer else number)
        return out
    except TypeError as exc:
        raise IranIndicatorBatch3InputError(f"{name} must be an iterable series") from exc
    except (ValueError, OverflowError) as exc:
        if isinstance(exc, IranIndicatorBatch3InputError):
            raise
        raise IranIndicatorBatch3InputError(f"{name} must be numeric or null") from exc

def _aligned(*series):
    if len({len(x) for x in series}) != 1:
        raise IranIndicatorBatch3InputError("input series lengths must match")

def turnover_to_market_cap_ratio(turnover_value, market_cap):
    """Turnover value / market capitalization; both must use the same currency unit."""
    turnover = _series(turnover_value, "turnover_value", nonnegative=True)
    cap = _series(market_cap, "market_cap", nonnegative=True)
    _aligned(turnover, cap)
    return [None if a is None or b is None or b == 0 else a / b
            for a, b in zip(turnover, cap)]

def suspicious_volume_flag(volume, average_volume, threshold=3.0):
    """Return 1.0 when volume / average_volume >= threshold; otherwise 0.0.

    This is a configurable statistical threshold flag, not a trading signal.
    Average volume must be computed from a source-backed, prior-period series.
    """
    try:
        threshold = float(threshold)
    except (TypeError, ValueError, OverflowError) as exc:
        raise IranIndicatorBatch3InputError("threshold must be numeric") from exc
    if not math.isfinite(threshold) or threshold <= 0:
        raise IranIndicatorBatch3InputError("threshold must be finite and greater than zero")
    current = _series(volume, "volume", nonnegative=True)
    average = _series(average_volume, "average_volume", nonnegative=True)
    _aligned(current, average)
    return [None if v is None or a is None or a == 0 else
            (1.0 if v / a >= threshold else 0.0)
            for v, a in zip(current, average)]

def volume_to_monthly_average_ratio(volume, monthly_average_volume):
    """Current volume / provider-calculated monthly average volume."""
    current = _series(volume, "volume", nonnegative=True)
    average = _series(monthly_average_volume, "monthly_average_volume", nonnegative=True)
    _aligned(current, average)
    return [None if v is None or a is None or a == 0 else v / a
            for v, a in zip(current, average)]

def active_buyer_code_count(buyer_code_count):
    """Pass through source-reported count of distinct active buyer codes."""
    return _series(buyer_code_count, "buyer_code_count", nonnegative=True, integer=True)

def active_seller_code_count(seller_code_count):
    """Pass through source-reported count of distinct active seller codes."""
    return _series(seller_code_count, "seller_code_count", nonnegative=True, integer=True)

INDICATORS = {
    "IRAN_TURNOVER_TO_MARKET_CAP_RATIO": ("iran_market", "turnover_value,market_cap", "none", "Turnover value divided by market capitalization in the same currency unit"),
    "IRAN_SUSPICIOUS_VOLUME_FLAG": ("iran_market", "volume,average_volume", "threshold=3.0", "Configurable volume-to-average threshold flag; not a trading signal"),
    "IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO": ("iran_market", "volume,monthly_average_volume", "none", "Current volume divided by source-calculated monthly average volume"),
    "IRAN_ACTIVE_BUYER_CODE_COUNT": ("iran_market", "buyer_code_count", "none", "Source-reported distinct active buyer-code count"),
    "IRAN_ACTIVE_SELLER_CODE_COUNT": ("iran_market", "seller_code_count", "none", "Source-reported distinct active seller-code count"),
}
FUNCTIONS = {
    "IRAN_TURNOVER_TO_MARKET_CAP_RATIO": turnover_to_market_cap_ratio,
    "IRAN_SUSPICIOUS_VOLUME_FLAG": suspicious_volume_flag,
    "IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO": volume_to_monthly_average_ratio,
    "IRAN_ACTIVE_BUYER_CODE_COUNT": active_buyer_code_count,
    "IRAN_ACTIVE_SELLER_CODE_COUNT": active_seller_code_count,
}
