"""Stage 02.10 Iran-market indicators, batch 4. Source-grounded pure calculations."""
from __future__ import annotations
import math

class IranIndicatorBatch4InputError(ValueError):
    pass

def _series(values, name, *, nonnegative=False, integer=False):
    try:
        out=[]
        for value in values:
            if value is None:
                out.append(None); continue
            number=float(value)
            if not math.isfinite(number):
                raise IranIndicatorBatch4InputError(f"{name} contains non-finite value")
            if nonnegative and number < 0:
                raise IranIndicatorBatch4InputError(f"{name} cannot be negative")
            if integer and not number.is_integer():
                raise IranIndicatorBatch4InputError(f"{name} must contain whole counts")
            out.append(int(number) if integer else number)
        return out
    except TypeError as exc:
        raise IranIndicatorBatch4InputError(f"{name} must be an iterable series") from exc
    except (ValueError, OverflowError) as exc:
        if isinstance(exc, IranIndicatorBatch4InputError): raise
        raise IranIndicatorBatch4InputError(f"{name} must be numeric or null") from exc

def _aligned(*items):
    if len({len(x) for x in items}) != 1:
        raise IranIndicatorBatch4InputError("input series lengths must match")

def queue_buy_sell_state(buy_queue_volume, sell_queue_volume):
    """Return source-reported buy/sell queue volumes and normalized imbalance.

    Positive imbalance means buy queue dominance; negative means sell queue dominance.
    Inputs must be synchronized order-book snapshots, not OHLCV-derived estimates.
    """
    buy=_series(buy_queue_volume,"buy_queue_volume",nonnegative=True)
    sell=_series(sell_queue_volume,"sell_queue_volume",nonnegative=True)
    _aligned(buy,sell)
    imbalance=[]; state=[]
    for b,s in zip(buy,sell):
        if b is None or s is None:
            imbalance.append(None); state.append(None)
        elif b+s == 0:
            imbalance.append(None); state.append("empty")
        else:
            imbalance.append((b-s)/(b+s))
            state.append("buy_queue" if b>s else "sell_queue" if s>b else "balanced")
    return {"buy_queue_volume":buy,"sell_queue_volume":sell,
            "queue_imbalance":imbalance,"queue_state":state}

def buy_sell_order_volume_ratio(buy_order_volume, sell_order_volume):
    """Ratio of source-reported submitted buy-order volume to sell-order volume."""
    buy=_series(buy_order_volume,"buy_order_volume",nonnegative=True)
    sell=_series(sell_order_volume,"sell_order_volume",nonnegative=True)
    _aligned(buy,sell)
    return [None if b is None or s is None or s==0 else b/s for b,s in zip(buy,sell)]

def retail_institutional_ownership_change(retail_buy_volume, retail_sell_volume,
                                          institutional_buy_volume, institutional_sell_volume):
    """Net buy/sell volume by retail and institutional classes, in source share units."""
    rb=_series(retail_buy_volume,"retail_buy_volume",nonnegative=True)
    rs=_series(retail_sell_volume,"retail_sell_volume",nonnegative=True)
    ib=_series(institutional_buy_volume,"institutional_buy_volume",nonnegative=True)
    ins=_series(institutional_sell_volume,"institutional_sell_volume",nonnegative=True)
    _aligned(rb,rs,ib,ins)
    retail=[]; institutional=[]
    for a,b,c,d in zip(rb,rs,ib,ins):
        if any(v is None for v in (a,b,c,d)):
            retail.append(None); institutional.append(None)
        else:
            retail.append(a-b); institutional.append(c-d)
    return {"retail_net_change":retail,"institutional_net_change":institutional}

def order_power_ratio(buy_trade_value, buy_trade_count, sell_trade_value, sell_trade_count):
    """Average buy trade value divided by average sell trade value.

    Values and counts must refer to the same synchronized interval and investor universe.
    """
    bv=_series(buy_trade_value,"buy_trade_value",nonnegative=True)
    bc=_series(buy_trade_count,"buy_trade_count",nonnegative=True,integer=True)
    sv=_series(sell_trade_value,"sell_trade_value",nonnegative=True)
    sc=_series(sell_trade_count,"sell_trade_count",nonnegative=True,integer=True)
    _aligned(bv,bc,sv,sc)
    out=[]
    for a,n,b,m in zip(bv,bc,sv,sc):
        if any(v is None for v in (a,n,b,m)) or n==0 or m==0 or b==0:
            out.append(None)
        else:
            out.append((a/n)/(b/m))
    return out

def block_trade_value(source_block_trade_value):
    """Validated pass-through of provider-reported block-trade value; no estimation."""
    return _series(source_block_trade_value,"source_block_trade_value",nonnegative=True)

INDICATORS={
 "IRAN_BUY_SELL_QUEUE_STATE":("iran_market","buy_queue_volume,sell_queue_volume","none","Source-reported queue volumes, normalized imbalance and queue-side state; requires real order-book snapshots"),
 "IRAN_BUY_SELL_ORDER_VOLUME_RATIO":("iran_market","buy_order_volume,sell_order_volume","none","Source-reported submitted buy-order volume divided by sell-order volume"),
 "IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE":("iran_market","retail_buy_volume,retail_sell_volume,institutional_buy_volume,institutional_sell_volume","none","Retail and institutional net traded-volume change from source-reported classifications"),
 "IRAN_ORDER_POWER_RATIO":("iran_market","buy_trade_value,buy_trade_count,sell_trade_value,sell_trade_count","none","Average buy trade value divided by average sell trade value for aligned source intervals"),
 "IRAN_BLOCK_TRADE_VALUE":("iran_market","source_block_trade_value","none","Source-reported block-trade value; no inferred or synthetic values"),
}
FUNCTIONS={
 "IRAN_BUY_SELL_QUEUE_STATE":queue_buy_sell_state,
 "IRAN_BUY_SELL_ORDER_VOLUME_RATIO":buy_sell_order_volume_ratio,
 "IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE":retail_institutional_ownership_change,
 "IRAN_ORDER_POWER_RATIO":order_power_ratio,
 "IRAN_BLOCK_TRADE_VALUE":block_trade_value,
}
