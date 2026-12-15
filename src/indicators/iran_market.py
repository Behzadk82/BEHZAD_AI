"""Phase 02.10 - Iran market derived indicators.
Pure calculations only; no live provider connection.
"""
from __future__ import annotations
import math

class IranMarketInputError(ValueError):
    pass

def _series(values, name):
    try:
        out = [None if x is None else float(x) for x in values]
    except (TypeError, ValueError) as exc:
        raise IranMarketInputError(f"{name} must be numeric or null") from exc
    if any(x is not None and not math.isfinite(x) for x in out):
        raise IranMarketInputError(f"{name} contains non-finite values")
    return out

def _same(*xs):
    if len({len(x) for x in xs}) != 1:
        raise IranMarketInputError("input series must have equal length")

def price_limit_position(close, lower_limit, upper_limit):
    c, lo, hi = map(_series, (close, lower_limit, upper_limit),
                    ("close", "lower_limit", "upper_limit"))
    _same(c, lo, hi)
    out = [None] * len(c)
    for i, (x, a, b) in enumerate(zip(c, lo, hi)):
        if None in (x, a, b):
            continue
        if b < a:
            raise IranMarketInputError(f"upper limit below lower limit at {i}")
        out[i] = None if b == a else (x-a)/(b-a)
    return out

def order_book_imbalance(buy_volume, sell_volume):
    b, s = map(_series, (buy_volume, sell_volume),
               ("buy_volume", "sell_volume"))
    _same(b, s)
    out = [None] * len(b)
    for i, (x, y) in enumerate(zip(b, s)):
        if x is None or y is None:
            continue
        if x < 0 or y < 0:
            raise IranMarketInputError("queue volumes cannot be negative")
        out[i] = None if x+y == 0 else (x-y)/(x+y)
    return out

def retail_flow_imbalance(retail_buy_volume, retail_sell_volume,
                          institutional_buy_volume, institutional_sell_volume):
    rb, rs, ib, ins = map(
        _series,
        (retail_buy_volume, retail_sell_volume,
         institutional_buy_volume, institutional_sell_volume),
        ("retail_buy", "retail_sell", "institutional_buy", "institutional_sell")
    )
    _same(rb, rs, ib, ins)
    out = [None] * len(rb)
    for i, vals in enumerate(zip(rb, rs, ib, ins)):
        if any(v is None for v in vals):
            continue
        if any(v < 0 for v in vals):
            raise IranMarketInputError("trade volumes cannot be negative")
        retail = vals[0] - vals[1]
        institutional = vals[2] - vals[3]
        den = abs(retail) + abs(institutional)
        out[i] = None if den == 0 else (retail-institutional)/den
    return out

def advance_decline_line(advancers, decliners):
    a, d = map(_series, (advancers, decliners), ("advancers", "decliners"))
    _same(a, d)
    out = [None] * len(a)
    running = 0.0
    for i, (x, y) in enumerate(zip(a, d)):
        if x is None or y is None:
            continue
        if x < 0 or y < 0:
            raise IranMarketInputError("counts cannot be negative")
        running += x-y
        out[i] = running
    return out

INDICATORS = {
    "PRICE_LIMIT_POSITION": ("iran_market", "close,lower_limit,upper_limit", "none", "Close position within daily price limits"),
    "ORDER_BOOK_IMBALANCE": ("iran_market", "buy_volume,sell_volume", "none", "Bid ask queue volume imbalance"),
    "RETAIL_FLOW_IMBALANCE": ("iran_market", "retail_buy_volume,retail_sell_volume,institutional_buy_volume,institutional_sell_volume", "none", "Retail versus institutional net volume imbalance"),
    "ADVANCE_DECLINE_LINE": ("iran_market", "advancers,decliners", "none", "Cumulative advance decline line"),
}

FUNCTIONS = {
    "PRICE_LIMIT_POSITION": price_limit_position,
    "ORDER_BOOK_IMBALANCE": order_book_imbalance,
    "RETAIL_FLOW_IMBALANCE": retail_flow_imbalance,
    "ADVANCE_DECLINE_LINE": advance_decline_line,
}
