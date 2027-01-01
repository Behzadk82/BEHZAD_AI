"""Batch 23 — Iran Market Metrics (196-240)."""
import numpy as np


def _r(a, b): return float(a / b) if b > 0 else None


def buying_power_real(vb, vs): return {"value": _r(vb, vs)}
def selling_power_real(vb, vs): return {"value": _r(vs, vb)}
def avg_buy_sell_ratio(a, b): return {"value": _r(a, b)}
def real_volume_buy_sell_ratio(vb, vs): return {"value": _r(vb, vs)}
def inst_volume_buy_sell_ratio(vb, vs): return {"value": _r(vb, vs)}
def net_real_money_inflow(vb, vs, p): return {"value": (vb - vs) * p}
def net_real_money_outflow(vb, vs, p): return {"value": (vs - vb) * p}
def smart_money_inflow_real(vb, vs, p):
    n = vb - vs; return {"value": n * p if n > 0 else 0}
def smart_money_outflow_real(vb, vs, p):
    n = vs - vb; return {"value": n * p if n > 0 else 0}
def real_inst_ownership_ratio(r, i): return {"value": _r(r, i)}
def major_shareholders_change(c, p):
    return {"value": c - p, "change_pct": _r(c - p, p)}
def volume_to_monthly_avg(v, m): return {"value": _r(v, m)}
def volume_to_base_volume(v, b): return {"value": _r(v, b)}
def base_volume_fulfillment_pct(v, b): return {"value": _r(v * 100, b)}
def daily_trade_value(p, v): return {"value": p * v}
def small_trade_value(v, p): return {"value": v * p}
def value_to_monthly_avg(d, m): return {"value": _r(d, m)}
def suspicious_volume(v, a, t=3.0):
    return {"value": v, "is_suspicious": bool(a > 0 and v > t * a)}
def suspicious_trade_value(p, v, a, t=3.0):
    s = a > 0 and v > t * a
    return {"value": p * v if s else 0, "is_suspicious": bool(s)}
def buyers_sellers_ratio(nb, ns): return {"value": _r(nb, ns)}
def per_capita_trades_ratio(bt, st): return {"value": _r(bt, st)}
def active_buyers_sellers_ratio(ab, as_): return {"value": _r(ab, as_)}
def buy_queue_index(qv, tv): return {"value": _r(qv, tv)}
def sell_queue_index(qv, tv): return {"value": _r(qv, tv)}
def buy_sell_queue_power_ratio(bq, sq): return {"value": _r(bq, sq)}
def buy_queue_stability(cd, td): return {"value": _r(cd, td)}
def sell_queue_stability(cd, td): return {"value": _r(cd, td)}
def supply_demand_volume_ratio(sv, dv): return {"value": _r(sv, dv)}
def supply_demand_value_ratio(sv, dv): return {"value": _r(sv, dv)}
def order_changes(c, p):
    return {"value": c - p, "change_pct": _r(c - p, p)}
def buy_pressure_index(bv, tv): return {"value": _r(bv, tv)}
def sell_pressure_index(sv, tv): return {"value": _r(sv, tv)}
def block_trade_ratio(bv, tv): return {"value": _r(bv, tv)}
def wholesale_trade_ratio(wv, tv): return {"value": _r(wv, tv)}
def closing_to_last_price_ratio(c, l): return {"value": _r(c, l)}
def last_to_closing_gap(l, c):
    return {"value": l - c, "pct": _r((l - c) * 100, c)}
def daily_volatility_pct(h, l, c): return {"value": _r((h - l) * 100, c)}
def range_used_pct(h, l, b): return {"value": _r((h - l) * 100, b)}
def consecutive_pos_neg_days(closes):
    c = np.asarray(closes, dtype=float)
    pos = neg = 0
    for i in range(1, len(c)):
        if c[i] > c[i - 1]: pos += 1; neg = 0
        elif c[i] < c[i - 1]: neg += 1; pos = 0
        else: pos = neg = 0
    return {"consecutive_pos": pos, "consecutive_neg": neg}
def return_vs_total_index(sr, ir): return {"value": _r(sr, ir)}
def return_vs_equal_index(sr, er): return {"value": _r(sr, er)}
def relative_strength_vs_industry(sr, ir): return {"value": sr - ir}
def relative_strength_industry_vs_market(ir, mr): return {"value": ir - mr}
def turnover_to_free_float(t, f): return {"value": _r(t, f)}
def trade_value_to_market_cap(t, m): return {"value": _r(t, m)}
