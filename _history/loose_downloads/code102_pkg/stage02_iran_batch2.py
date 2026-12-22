"""Stage 02 Iran-market indicators, batch 2. Pure, source-grounded calculations."""
from __future__ import annotations
import math

class IranIndicatorBatch2InputError(ValueError):
    pass

def _series(values, name, *, nonnegative=False):
    try:
        result = []
        for value in values:
            if value is None:
                result.append(None)
                continue
            number = float(value)
            if not math.isfinite(number):
                raise IranIndicatorBatch2InputError(f"{name} contains non-finite value")
            if nonnegative and number < 0:
                raise IranIndicatorBatch2InputError(f"{name} cannot be negative")
            result.append(number)
        return result
    except TypeError as exc:
        raise IranIndicatorBatch2InputError(f"{name} must be an iterable series") from exc
    except (ValueError, OverflowError) as exc:
        if isinstance(exc, IranIndicatorBatch2InputError):
            raise
        raise IranIndicatorBatch2InputError(f"{name} must be numeric or null") from exc

def _aligned(*values):
    if len({len(x) for x in values}) != 1:
        raise IranIndicatorBatch2InputError("input series lengths must match")

def _signed_net(buy, sell):
    return [None if b is None or s is None else b - s for b, s in zip(buy, sell)]

def retail_buy_sell_volume_ratio(retail_buy_volume, retail_sell_volume):
    """Retail buy volume divided by retail sell volume; null on missing/zero denominator."""
    buy = _series(retail_buy_volume, "retail_buy_volume", nonnegative=True)
    sell = _series(retail_sell_volume, "retail_sell_volume", nonnegative=True)
    _aligned(buy, sell)
    return [None if b is None or s is None or s == 0 else b / s for b, s in zip(buy, sell)]

def retail_money_inflow(retail_buy_value, retail_sell_value):
    """Positive net retail buying value; zero when net flow is neutral/outgoing."""
    buy = _series(retail_buy_value, "retail_buy_value", nonnegative=True)
    sell = _series(retail_sell_value, "retail_sell_value", nonnegative=True)
    _aligned(buy, sell)
    return [None if x is None else max(x, 0.0) for x in _signed_net(buy, sell)]

def retail_money_outflow(retail_buy_value, retail_sell_value):
    """Positive net retail selling value; zero when net flow is neutral/incoming."""
    buy = _series(retail_buy_value, "retail_buy_value", nonnegative=True)
    sell = _series(retail_sell_value, "retail_sell_value", nonnegative=True)
    _aligned(buy, sell)
    return [None if x is None else max(-x, 0.0) for x in _signed_net(buy, sell)]

def retail_net_cash_flow(retail_buy_value, retail_sell_value):
    """Signed retail net cash flow: buy value minus sell value."""
    buy = _series(retail_buy_value, "retail_buy_value", nonnegative=True)
    sell = _series(retail_sell_value, "retail_sell_value", nonnegative=True)
    _aligned(buy, sell)
    return _signed_net(buy, sell)

def retail_small_trade_value(turnover_value, block_trade_value):
    """Small/retail-market turnover value = total turnover less block-trade value."""
    total = _series(turnover_value, "turnover_value", nonnegative=True)
    block = _series(block_trade_value, "block_trade_value", nonnegative=True)
    _aligned(total, block)
    for i, (t, b) in enumerate(zip(total, block)):
        if t is not None and b is not None and b > t:
            raise IranIndicatorBatch2InputError(f"block_trade_value exceeds turnover_value at index {i}")
    return [None if t is None or b is None else t - b for t, b in zip(total, block)]

INDICATORS = {
    "IRAN_RETAIL_BUY_SELL_VOLUME_RATIO": ("iran_market", "retail_buy_volume,retail_sell_volume", "none", "Retail buy volume divided by retail sell volume"),
    "IRAN_RETAIL_MONEY_INFLOW": ("iran_market", "retail_buy_value,retail_sell_value", "none", "Positive net retail buying value"),
    "IRAN_RETAIL_MONEY_OUTFLOW": ("iran_market", "retail_buy_value,retail_sell_value", "none", "Positive net retail selling value"),
    "IRAN_RETAIL_NET_CASH_FLOW": ("iran_market", "retail_buy_value,retail_sell_value", "none", "Signed retail net cash flow"),
    "IRAN_SMALL_TRADE_TURNOVER_VALUE": ("iran_market", "turnover_value,block_trade_value", "none", "Total turnover less identified block-trade value"),
}
FUNCTIONS = {
    "IRAN_RETAIL_BUY_SELL_VOLUME_RATIO": retail_buy_sell_volume_ratio,
    "IRAN_RETAIL_MONEY_INFLOW": retail_money_inflow,
    "IRAN_RETAIL_MONEY_OUTFLOW": retail_money_outflow,
    "IRAN_RETAIL_NET_CASH_FLOW": retail_net_cash_flow,
    "IRAN_SMALL_TRADE_TURNOVER_VALUE": retail_small_trade_value,
}
