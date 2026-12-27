
"""Price-action analysis. Descriptive analytics only; never emits buy/sell signals."""
from __future__ import annotations
import math

class TechnicalAnalysisInputError(ValueError):
    pass

def _series(values, name):
    if not isinstance(values, (list, tuple)) or not values:
        raise TechnicalAnalysisInputError(f"{name} must be a non-empty list")
    out=[]
    for i, value in enumerate(values):
        try: x=float(value)
        except (TypeError, ValueError): raise TechnicalAnalysisInputError(f"{name}[{i}] is not numeric")
        if not math.isfinite(x): raise TechnicalAnalysisInputError(f"{name}[{i}] is not finite")
        out.append(x)
    return out

def validate_ohlcv(open_, high, low, close, volume=None):
    o,h,l,c=(_series(v,n) for v,n in ((open_,"open"),(high,"high"),(low,"low"),(close,"close")))
    if not (len(o)==len(h)==len(l)==len(c)):
        raise TechnicalAnalysisInputError("OHLC arrays must have equal length")
    for i,(a,b,d,e) in enumerate(zip(o,h,l,c)):
        if b < max(a,d,e) or d > min(a,b,e):
            raise TechnicalAnalysisInputError(f"invalid OHLC candle at index {i}")
    if volume is not None:
        v=_series(volume,"volume")
        if len(v)!=len(c): raise TechnicalAnalysisInputError("volume length must match OHLC")
        if any(x<0 for x in v): raise TechnicalAnalysisInputError("volume cannot be negative")
        return o,h,l,c,v
    return o,h,l,c,None

def _pivots(values, left=2, right=2, kind="high"):
    if not isinstance(left,int) or not isinstance(right,int) or left<1 or right<1:
        raise TechnicalAnalysisInputError("pivot left/right must be positive integers")
    out=[]
    for i in range(left,len(values)-right):
        w=values[i-left:i+right+1]; x=values[i]
        if kind=="high" and x==max(w) and w.count(x)==1: out.append({"index":i,"price":x})
        if kind=="low" and x==min(w) and w.count(x)==1: out.append({"index":i,"price":x})
    return out

def swing_points(high, low, left=2, right=2):
    h=_series(high,"high"); l=_series(low,"low")
    if len(h)!=len(l): raise TechnicalAnalysisInputError("high and low lengths differ")
    return {"swing_highs":_pivots(h,left,right,"high"),"swing_lows":_pivots(l,left,right,"low")}

def market_structure(high, low, left=2, right=2):
    piv=swing_points(high,low,left,right)
    def label(points, direction):
        out=[]
        for j,p in enumerate(points):
            if j==0: tag="initial"
            else:
                prev=points[j-1]["price"]
                tag=("HH" if p["price"]>prev else "LH" if p["price"]<prev else "EH") if direction=="high" else ("HL" if p["price"]>prev else "LL" if p["price"]<prev else "EL")
            out.append({**p,"label":tag})
        return out
    highs=label(piv["swing_highs"],"high"); lows=label(piv["swing_lows"],"low")
    recent=(highs[-2:] if len(highs)>=2 else [])+(lows[-2:] if len(lows)>=2 else [])
    recent.sort(key=lambda x:x["index"])
    if len(highs)>=2 and len(lows)>=2:
        up=highs[-1]["price"]>highs[-2]["price"] and lows[-1]["price"]>lows[-2]["price"]
        down=highs[-1]["price"]<highs[-2]["price"] and lows[-1]["price"]<lows[-2]["price"]
        bias="up_structure" if up else "down_structure" if down else "mixed_structure"
    else: bias="insufficient_swings"
    return {"swing_highs":highs,"swing_lows":lows,"recent_swings":recent,"structure":bias}

def candlestick_patterns(open_, high, low, close):
    o,h,l,c,_=validate_ohlcv(open_,high,low,close)
    out=[]
    for i,(a,b,d,e) in enumerate(zip(o,h,l,c)):
        body=abs(e-a); rng=b-d
        if rng==0: continue
        upper=b-max(a,e); lower=min(a,e)-d
        if body/rng<=0.1: out.append({"index":i,"pattern":"doji"})
        if lower>=2*max(body,1e-15) and upper<=body*0.5 and e>=a:
            out.append({"index":i,"pattern":"hammer_shape"})
        if upper>=2*max(body,1e-15) and lower<=body*0.5 and e<=a:
            out.append({"index":i,"pattern":"shooting_star_shape"})
        if i:
            po,pc=o[i-1],c[i-1]
            if pc<po and e>a and a<=pc and e>=po:
                out.append({"index":i,"pattern":"bullish_engulfing"})
            elif pc>po and e<a and a>=pc and e<=po:
                out.append({"index":i,"pattern":"bearish_engulfing"})
    return out

def break_of_structure(close, high, low, left=2, right=2):
    c=_series(close,"close")
    piv=swing_points(high,low,left,right)
    events=[]
    last_high=last_low=None
    hi_by={p["index"]:p["price"] for p in piv["swing_highs"]}
    lo_by={p["index"]:p["price"] for p in piv["swing_lows"]}
    for i,x in enumerate(c):
        # A swing level only becomes usable once `right` later candles have
        # confirmed it. Activating it at its own index would let the detector
        # compare a close against a level that was not yet knowable (look-ahead).
        confirm_index=i-right
        if confirm_index in hi_by: last_high=hi_by[confirm_index]
        if confirm_index in lo_by: last_low=lo_by[confirm_index]
        if last_high is not None and x>last_high:
            events.append({"index":i,"event":"upward_level_break","reference":last_high})
            last_high=None
        elif last_low is not None and x<last_low:
            events.append({"index":i,"event":"downward_level_break","reference":last_low})
            last_low=None
    return events

def fibonacci_levels(swing_low, swing_high, ratios=(0.236,0.382,0.5,0.618,0.786)):
    lo=float(swing_low); hi=float(swing_high)
    if not math.isfinite(lo) or not math.isfinite(hi) or hi<=lo:
        raise TechnicalAnalysisInputError("swing_high must be finite and greater than swing_low")
    rs=tuple(float(x) for x in ratios)
    if any(not math.isfinite(x) or x<=0 or x>=1 for x in rs):
        raise TechnicalAnalysisInputError("retracement ratios must be between 0 and 1")
    return {f"{r:g}":hi-(hi-lo)*r for r in rs}

def price_gaps(open_, high, low, close):
    o,h,l,c,_=validate_ohlcv(open_,high,low,close)
    out=[]
    for i in range(1,len(c)):
        if l[i]>h[i-1]:
            out.append({"index":i,"type":"up_gap","lower":h[i-1],"upper":l[i],"size":l[i]-h[i-1]})
        elif h[i]<l[i-1]:
            out.append({"index":i,"type":"down_gap","lower":h[i],"upper":l[i-1],"size":l[i-1]-h[i]})
    return out


# BEHZAD_PHASE_03_1_TREND_PRICE_ACTION

def _validate_trend_windows(short_window, medium_window, long_window):
    values = (short_window, medium_window, long_window)
    if any(not isinstance(x, int) or isinstance(x, bool) or x < 2
           for x in values):
        raise TechnicalAnalysisInputError(
            "trend windows must be integers >= 2"
        )
    if not short_window < medium_window < long_window:
        raise TechnicalAnalysisInputError(
            "trend windows must satisfy short < medium < long"
        )


def _rolling_sma(values, period):
    out = [None] * len(values)
    running = 0.0

    for i, value in enumerate(values):
        running += value
        if i >= period:
            running -= values[i - period]
        if i >= period - 1:
            out[i] = running / period

    return out


def _trend_snapshot(close, period):
    averages = _rolling_sma(close, period)
    current_average = averages[-1]

    if current_average is None:
        return {
            "period": period,
            "status": "insufficient_history",
            "last_close": close[-1],
            "moving_average": None,
            "slope": None,
            "direction": "unknown",
        }

    previous_average = averages[-2] if len(averages) >= 2 else None
    slope = (
        current_average - previous_average
        if previous_average is not None
        else None
    )

    last_close = close[-1]

    if slope is None:
        direction = (
            "bullish" if last_close > current_average
            else "bearish" if last_close < current_average
            else "neutral"
        )
    elif last_close > current_average and slope > 0:
        direction = "bullish"
    elif last_close < current_average and slope < 0:
        direction = "bearish"
    elif last_close == current_average or slope == 0:
        direction = "neutral"
    else:
        direction = "mixed"

    return {
        "period": period,
        "status": "calculated",
        "last_close": last_close,
        "moving_average": current_average,
        "slope": slope,
        "direction": direction,
    }


def trend_analysis(
    close,
    short_window=20,
    medium_window=50,
    long_window=200,
):
    """
    Deterministic short-, medium- and long-term trend classification.

    Direction is based on the last close relative to its SMA and,
    when available, the change in that SMA versus the prior observation.
    """
    values = _series(close, "close")
    _validate_trend_windows(
        short_window, medium_window, long_window
    )

    horizons = {
        "short_term": _trend_snapshot(values, short_window),
        "medium_term": _trend_snapshot(values, medium_window),
        "long_term": _trend_snapshot(values, long_window),
    }

    available = [
        item["direction"]
        for item in horizons.values()
        if item["status"] == "calculated"
    ]

    if not available:
        overall = "insufficient_history"
    elif all(x == "bullish" for x in available):
        overall = "bullish"
    elif all(x == "bearish" for x in available):
        overall = "bearish"
    elif all(x == "neutral" for x in available):
        overall = "neutral"
    else:
        overall = "mixed"

    return {
        "method": "SMA_position_and_slope",
        "horizons": horizons,
        "overall_direction": overall,
        "data_points": len(values),
    }


def price_action_context(open_, high, low, close):
    """
    Descriptive OHLC candle context. It does not generate trade signals.
    """
    o, h, l, c, _ = validate_ohlcv(
        open_, high, low, close
    )

    result = []

    for i, (op, hi, lo, cl) in enumerate(zip(o, h, l, c)):
        candle_range = hi - lo
        body = abs(cl - op)
        upper_wick = hi - max(op, cl)
        lower_wick = min(op, cl) - lo

        if candle_range == 0:
            close_position = 0.5
            body_ratio = 0.0
            upper_ratio = 0.0
            lower_ratio = 0.0
        else:
            close_position = (cl - lo) / candle_range
            body_ratio = body / candle_range
            upper_ratio = upper_wick / candle_range
            lower_ratio = lower_wick / candle_range

        if cl > op:
            direction = "bullish"
        elif cl < op:
            direction = "bearish"
        else:
            direction = "unchanged"

        previous_range = (
            h[i - 1] - l[i - 1] if i > 0 else None
        )

        result.append({
            "index": i,
            "direction": direction,
            "body": body,
            "range": candle_range,
            "body_ratio": body_ratio,
            "upper_wick_ratio": upper_ratio,
            "lower_wick_ratio": lower_ratio,
            "close_position": close_position,
            "range_vs_previous": (
                candle_range / previous_range
                if previous_range is not None and previous_range > 0
                else None
            ),
        })

    return result


def multi_timeframe_analysis(
    timeframes,
    short_window=20,
    medium_window=50,
    long_window=200,
):
    """
    Analyze explicitly supplied timeframe datasets.

    Expected form:
    {
        "daily": {"close": [...], "high": [...], "low": [...]},
        "weekly": {"close": [...], "high": [...], "low": [...]}
    }

    No resampling or synthetic timeframe construction is performed.
    """
    if not isinstance(timeframes, dict) or not timeframes:
        raise TechnicalAnalysisInputError(
            "timeframes must be a non-empty dictionary"
        )

    _validate_trend_windows(
        short_window, medium_window, long_window
    )

    output = {}

    for name, dataset in timeframes.items():
        if not isinstance(name, str) or not name.strip():
            raise TechnicalAnalysisInputError(
                "timeframe names must be non-empty strings"
            )
        if not isinstance(dataset, dict) or "close" not in dataset:
            raise TechnicalAnalysisInputError(
                f"timeframe {name} must contain close"
            )

        close = _series(dataset["close"], f"{name}.close")
        item = {
            "data_points": len(close),
            "trend": trend_analysis(
                close,
                short_window,
                medium_window,
                long_window,
            ),
        }

        if "high" in dataset and "low" in dataset:
            high = _series(dataset["high"], f"{name}.high")
            low = _series(dataset["low"], f"{name}.low")
            if len(high) != len(close) or len(low) != len(close):
                raise TechnicalAnalysisInputError(
                    f"timeframe {name}: high/low/close lengths differ"
                )
            item["market_structure"] = market_structure(
                high, low
            )

        output[name] = item

    directions = [
        item["trend"]["overall_direction"]
        for item in output.values()
        if item["trend"]["overall_direction"] != "insufficient_history"
    ]

    if not directions:
        alignment = "insufficient_history"
    elif all(x == "bullish" for x in directions):
        alignment = "bullish_alignment"
    elif all(x == "bearish" for x in directions):
        alignment = "bearish_alignment"
    elif len(set(directions)) == 1:
        alignment = "neutral_alignment"
    else:
        alignment = "timeframe_conflict"

    return {
        "timeframes": output,
        "alignment": alignment,
        "resampled": False,
    }


def relative_chart_strength(asset_close, benchmark_close):
    """
    Relative chart strength = asset close / benchmark close.

    Both series must be supplied on the same aligned observation schedule.
    """
    asset = _series(asset_close, "asset_close")
    benchmark = _series(benchmark_close, "benchmark_close")

    if len(asset) != len(benchmark):
        raise TechnicalAnalysisInputError(
            "asset and benchmark lengths differ"
        )

    if any(x <= 0 for x in asset + benchmark):
        raise TechnicalAnalysisInputError(
            "relative strength prices must be positive"
        )

    ratios = [
        a / b for a, b in zip(asset, benchmark)
    ]

    base = ratios[0]
    indexed = [value / base * 100.0 for value in ratios]

    relative_change = (
        (ratios[-1] / ratios[0] - 1.0) * 100.0
        if ratios[0] != 0 else None
    )

    return {
        "method": "asset_close_divided_by_benchmark_close",
        "ratio": ratios,
        "indexed_to_100": indexed,
        "relative_change_pct": relative_change,
        "direction": (
            "outperforming" if relative_change > 0
            else "underperforming" if relative_change < 0
            else "unchanged"
        ),
        "observations": len(ratios),
        "alignment_assumed": "caller_supplied",
    }


def analyze_price_action(open_,high,low,close,volume=None,left=2,right=2,timeframes=None,benchmark_close=None,short_window=20,medium_window=50,long_window=200,comparison_series=None):
    o,h,l,c,v=validate_ohlcv(open_,high,low,close,volume)
    result={
      "trend_analysis":trend_analysis(
          c,short_window,medium_window,long_window
      ),
      "price_action_context":price_action_context(o,h,l,c),
      "market_structure":market_structure(h,l,left,right),
      "candlestick_patterns":candlestick_patterns(o,h,l,c),
      "breaks":break_of_structure(c,h,l,left,right),
      "gaps":price_gaps(o,h,l,c),
      "data_points":len(c),
      "volume_available":v is not None,
      "trading_signal":False
    }

    if timeframes is not None:
        result["multi_timeframe_analysis"] = multi_timeframe_analysis(
            timeframes,short_window,medium_window,long_window
        )

    if benchmark_close is not None:
        result["relative_chart_strength"] = relative_chart_strength(
            c,benchmark_close
        )

    result["chart_patterns"] = chart_pattern_analysis(h, l, left, right)
    result["candlestick_analysis"] = candlestick_analysis(o, h, l, c)
    result["elliott_wave_analysis"] = elliott_wave_analysis(h, l, left, right)
    result["harmonic_pattern_analysis"] = harmonic_pattern_analysis(h, l, left, right)
    result["support_resistance"] = support_resistance_analysis(
        h, l, c, left, right
    )
    result["breakout_analysis"] = breakout_analysis(
        c, result["support_resistance"]["zones"]
    )
    result["false_breakout_analysis"] = false_breakout_analysis(
        c, result["breakout_analysis"]["events"]
    )
    result["pullback_analysis"] = pullback_analysis(
        h, l, c, result["breakout_analysis"]["events"]
    )
    result["fibonacci_analysis"] = fibonacci_analysis(h, l, left, right)
    result["gann_analysis"] = gann_analysis(c)
    result["andrews_pitchfork"] = andrews_pitchfork_analysis(
        h, l, left, right
    )
    result["price_channels"] = price_channel_analysis(h, l, c)
    result["market_structure_events"] = phase_034_structure_events(
        h, l, c, left, right
    )
    result["supply_demand_zones"] = phase_034_supply_demand_zones(
        h, l, c, left, right
    )
    result["fair_value_gaps"] = phase_034_fair_value_gaps(
        o, h, l, c
    )
    result["liquidity_analysis"] = phase_034_liquidity_analysis(
        h, l, c, left, right
    )
    result["order_blocks"] = phase_034_order_blocks(
        o, h, l, c,
        result["market_structure_events"]
    )

    result["volume_price_analysis"] = (
        phase_035_volume_price_analysis(o, h, l, c, v)
    )
    result["price_cycles"] = phase_035_price_cycles(c, left, right)

    if comparison_series is None:
        result["divergence_analysis"] = {
            "status": "unavailable",
            "reason": "comparison_series_not_provided",
            "events": [],
            "trading_signal": False,
        }
        result["convergence_analysis"] = {
            "status": "unavailable",
            "reason": "comparison_series_not_provided",
            "events": [],
            "trading_signal": False,
        }
    else:
        result["divergence_analysis"] = (
            phase_035_divergence_analysis(
                c, comparison_series, left, right
            )
        )
        result["convergence_analysis"] = (
            phase_035_convergence_analysis(
                c, comparison_series, left, right
            )
        )

    result["technical_execution_tasks"] = phase_036_execution_tasks(result, c, v)
    return result




# BEHZAD_PHASE_03_4_MARKET_STRUCTURE_AND_LIQUIDITY

def phase_034_structure_events(high, low, close, left=2, right=2):
    """Confirmed pivot BOS and CHoCH analysis."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")

    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError(
            "high, low and close lengths differ"
        )

    piv = swing_points(h, l, left, right)

    highs = {
        p["index"] + right: p["price"]
        for p in piv["swing_highs"]
    }
    lows = {
        p["index"] + right: p["price"]
        for p in piv["swing_lows"]
    }

    last_high = None
    last_low = None
    broken_high = None
    broken_low = None
    trend = "unknown"
    events = []

    for idx, price in enumerate(c):

        if idx in highs:
            last_high = highs[idx]

        if idx in lows:
            last_low = lows[idx]

        previous = c[idx - 1] if idx else price

        if last_high is not None and last_high != broken_high:
            if previous <= last_high < price:

                event = "CHoCH" if trend == "down" else "BOS"

                events.append({
                    "index": idx,
                    "direction": "upward",
                    "event": event,
                    "level": last_high,
                    "confirmation": "close_above_confirmed_swing_high"
                })

                trend = "up"
                broken_high = last_high

        if last_low is not None and last_low != broken_low:
            if previous >= last_low > price:

                event = "CHoCH" if trend == "up" else "BOS"

                events.append({
                    "index": idx,
                    "direction": "downward",
                    "event": event,
                    "level": last_low,
                    "confirmation": "close_below_confirmed_swing_low"
                })

                trend = "down"
                broken_low = last_low

    return {
        "status": "calculated" if events else "no_structure_break_detected",
        "events": events,
        "final_bias": trend,
        "pivot_confirmation_delay": right,
        "trading_signal": False
    }


def phase_034_supply_demand_zones(high, low, close, left=2, right=2):
    """Supply and demand zones based on confirmed swing candles."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")

    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError(
            "high, low and close lengths differ"
        )

    piv = swing_points(h, l, left, right)
    zones = []

    for p in piv["swing_highs"]:
        idx = p["index"]

        zones.append({
            "type": "supply",
            "index": idx,
            "lower": l[idx],
            "upper": h[idx],
            "status": (
                "revisited"
                if any(x >= l[idx] for x in c[idx + 1:])
                else "unrevisited"
            ),
            "method": "confirmed_swing_high_candle_range"
        })

    for p in piv["swing_lows"]:
        idx = p["index"]

        zones.append({
            "type": "demand",
            "index": idx,
            "lower": l[idx],
            "upper": h[idx],
            "status": (
                "revisited"
                if any(x <= h[idx] for x in c[idx + 1:])
                else "unrevisited"
            ),
            "method": "confirmed_swing_low_candle_range"
        })

    zones.sort(key=lambda x: x["index"])

    return {
        "status": "calculated" if zones else "insufficient_swings",
        "zones": zones,
        "trading_signal": False
    }


def phase_034_fair_value_gaps(open_, high, low, close):
    """Three-candle Fair Value Gap detection."""
    o, h, l, c, _ = validate_ohlcv(
        open_, high, low, close
    )

    gaps = []

    for idx in range(2, len(c)):

        if l[idx] > h[idx - 2]:
            gaps.append({
                "index": idx,
                "type": "bullish",
                "lower": h[idx - 2],
                "upper": l[idx],
                "size": l[idx] - h[idx - 2],
                "method": "three_candle_gap"
            })

        elif h[idx] < l[idx - 2]:
            gaps.append({
                "index": idx,
                "type": "bearish",
                "lower": h[idx],
                "upper": l[idx - 2],
                "size": l[idx - 2] - h[idx],
                "method": "three_candle_gap"
            })

    return {
        "status": "calculated" if gaps else "no_gap_detected",
        "gaps": gaps,
        "trading_signal": False
    }


def phase_034_liquidity_analysis(
    high, low, close,
    left=2, right=2,
    tolerance_pct=0.005
):
    """Price-based liquidity pools and wick sweeps."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")

    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError(
            "high, low and close lengths differ"
        )

    try:
        tolerance = float(tolerance_pct)
    except (TypeError, ValueError):
        raise TechnicalAnalysisInputError(
            "tolerance_pct must be numeric"
        )

    if not math.isfinite(tolerance) or tolerance < 0 or tolerance >= 1:
        raise TechnicalAnalysisInputError(
            "tolerance_pct must be in [0, 1)"
        )

    piv = swing_points(h, l, left, right)

    def build_pools(points, pool_type):
        groups = []

        for point in points:
            matched = None

            for group in groups:
                center = sum(
                    x["price"] for x in group
                ) / len(group)

                if abs(point["price"] - center) <= (
                    max(abs(center), 1e-12) * tolerance
                ):
                    matched = group
                    break

            if matched is None:
                groups.append([point])
            else:
                matched.append(point)

        output = []

        for group in groups:
            level = sum(
                x["price"] for x in group
            ) / len(group)

            output.append({
                "type": pool_type,
                "level": level,
                "touch_count": len(group),
                "indices": [
                    x["index"] for x in group
                ],
                "status": (
                    "equal_highs_or_lows"
                    if len(group) > 1
                    else "single_swing_level"
                )
            })

        return output

    buy_pools = build_pools(
        piv["swing_highs"],
        "buy_side_above_highs"
    )

    sell_pools = build_pools(
        piv["swing_lows"],
        "sell_side_below_lows"
    )

    sweeps = []

    for pool in buy_pools:
        level = pool["level"]

        for idx in range(pool["indices"][-1] + 1, len(c)):
            if h[idx] > level and c[idx] < level:
                sweeps.append({
                    "index": idx,
                    "type": "buy_side_liquidity_sweep",
                    "level": level,
                    "confirmation": "wick_above_close_below"
                })
                break

    for pool in sell_pools:
        level = pool["level"]

        for idx in range(pool["indices"][-1] + 1, len(c)):
            if l[idx] < level and c[idx] > level:
                sweeps.append({
                    "index": idx,
                    "type": "sell_side_liquidity_sweep",
                    "level": level,
                    "confirmation": "wick_below_close_above"
                })
                break

    return {
        "status": (
            "calculated"
            if buy_pools or sell_pools
            else "insufficient_swings"
        ),
        "buy_side_liquidity": buy_pools,
        "sell_side_liquidity": sell_pools,
        "sweeps": sorted(
            sweeps,
            key=lambda x: x["index"]
        ),
        "scope": "OHLC_PRICE_BASED_NOT_ORDER_BOOK_LIQUIDITY",
        "trading_signal": False
    }


def phase_034_order_blocks(
    open_, high, low, close,
    structure_events,
    lookback=10
):
    """Heuristic last opposite candle preceding BOS/CHoCH."""
    o, h, l, c, _ = validate_ohlcv(
        open_, high, low, close
    )

    if not isinstance(lookback, int) or lookback < 1:
        raise TechnicalAnalysisInputError(
            "lookback must be a positive integer"
        )

    if not isinstance(structure_events, dict):
        raise TechnicalAnalysisInputError(
            "structure_events must be a dictionary"
        )

    blocks = []

    for event in structure_events.get("events", []):
        idx = event.get("index")
        direction = event.get("direction")

        if not isinstance(idx, int) or idx < 0 or idx >= len(c):
            continue

        start = max(0, idx - lookback)
        candidate = None

        for j in range(idx - 1, start - 1, -1):
            bearish = c[j] < o[j]
            bullish = c[j] > o[j]

            if (
                direction == "upward" and bearish
            ) or (
                direction == "downward" and bullish
            ):
                candidate = j
                break

        if candidate is not None:
            blocks.append({
                "index": candidate,
                "related_event_index": idx,
                "type": (
                    "bullish_order_block"
                    if direction == "upward"
                    else "bearish_order_block"
                ),
                "lower": l[candidate],
                "upper": h[candidate],
                "method": (
                    "last_opposite_candle_before_structure_break"
                ),
                "status": "heuristic_candidate_not_verified_order_flow"
            })

    return {
        "status": (
            "calculated"
            if blocks
            else "no_candidate_detected"
        ),
        "blocks": blocks,
        "trading_signal": False
    }


# BEHZAD_PHASE_03_2_PATTERNS_CANDLES_WAVES_HARMONICS

def _safe_ratio(a, b):
    return abs(a) / abs(b) if b else None


def _pivot_sequence(high, low, left=2, right=2):
    points = []
    for p in swing_points(high, low, left, right)["swing_highs"]:
        points.append({**p, "kind": "high"})
    for p in swing_points(high, low, left, right)["swing_lows"]:
        points.append({**p, "kind": "low"})
    points.sort(key=lambda x: x["index"])

    # Consecutive pivots of the same type are reduced to the more extreme one.
    out = []
    for p in points:
        if out and out[-1]["kind"] == p["kind"]:
            if ((p["kind"] == "high" and p["price"] > out[-1]["price"])
                or (p["kind"] == "low" and p["price"] < out[-1]["price"])):
                out[-1] = p
        else:
            out.append(p)
    return out


def chart_pattern_analysis(high, low, left=2, right=2, tolerance=0.03):
    h = _series(high, "high")
    l = _series(low, "low")
    if len(h) != len(l):
        raise TechnicalAnalysisInputError("high and low lengths differ")
    if not isinstance(tolerance, (int, float)) or not 0 < tolerance < 0.25:
        raise TechnicalAnalysisInputError("tolerance must be between 0 and 0.25")

    piv = swing_points(h, l, left, right)
    highs, lows = piv["swing_highs"], piv["swing_lows"]
    found = []

    def similar(a, b):
        scale = max(abs(a), abs(b), 1e-12)
        return abs(a - b) / scale <= tolerance

    if len(highs) >= 2:
        a, b = highs[-2:]
        if similar(a["price"], b["price"]):
            between = [x["price"] for x in lows if a["index"] < x["index"] < b["index"]]
            if between:
                found.append({
                    "pattern": "double_top",
                    "status": "candidate",
                    "points": [a, b],
                    "neckline": min(between),
                    "tolerance": tolerance,
                })

    if len(lows) >= 2:
        a, b = lows[-2:]
        if similar(a["price"], b["price"]):
            between = [x["price"] for x in highs if a["index"] < x["index"] < b["index"]]
            if between:
                found.append({
                    "pattern": "double_bottom",
                    "status": "candidate",
                    "points": [a, b],
                    "neckline": max(between),
                    "tolerance": tolerance,
                })

    if len(highs) >= 3:
        a, b, c = highs[-3:]
        if (b["price"] > a["price"] and b["price"] > c["price"]
            and similar(a["price"], c["price"])):
            found.append({
                "pattern": "head_and_shoulders",
                "status": "candidate",
                "points": [a, b, c],
                "tolerance": tolerance,
            })

    if len(lows) >= 3:
        a, b, c = lows[-3:]
        if (b["price"] < a["price"] and b["price"] < c["price"]
            and similar(a["price"], c["price"])):
            found.append({
                "pattern": "inverse_head_and_shoulders",
                "status": "candidate",
                "points": [a, b, c],
                "tolerance": tolerance,
            })

    # Converging trend boundaries: a geometric candidate, not a confirmed breakout.
    if len(highs) >= 3 and len(lows) >= 3:
        hs, ls = highs[-3:], lows[-3:]
        high_slope = (hs[-1]["price"] - hs[0]["price"]) / max(
            hs[-1]["index"] - hs[0]["index"], 1
        )
        low_slope = (ls[-1]["price"] - ls[0]["price"]) / max(
            ls[-1]["index"] - ls[0]["index"], 1
        )
        if high_slope < 0 < low_slope:
            found.append({
                "pattern": "symmetrical_triangle",
                "status": "candidate",
                "upper_slope": high_slope,
                "lower_slope": low_slope,
                "points": {"highs": hs, "lows": ls},
            })
        elif abs(high_slope) <= tolerance * max(abs(hs[-1]["price"]), 1e-12) / max(len(h), 1) and low_slope > 0:
            found.append({
                "pattern": "ascending_triangle",
                "status": "candidate",
                "upper_slope": high_slope,
                "lower_slope": low_slope,
                "points": {"highs": hs, "lows": ls},
            })
        elif abs(low_slope) <= tolerance * max(abs(ls[-1]["price"]), 1e-12) / max(len(l), 1) and high_slope < 0:
            found.append({
                "pattern": "descending_triangle",
                "status": "candidate",
                "upper_slope": high_slope,
                "lower_slope": low_slope,
                "points": {"highs": hs, "lows": ls},
            })

    return {
        "patterns": found,
        "swing_high_count": len(highs),
        "swing_low_count": len(lows),
        "status": "calculated" if found else (
            "no_candidate_detected" if len(highs) + len(lows) >= 4
            else "insufficient_data"
        ),
        "method": "pivot_geometry",
        "trading_signal": False,
    }


def candlestick_analysis(open_, high, low, close):
    o, h, l, c, _ = validate_ohlcv(open_, high, low, close)
    patterns = []
    candles = []

    for i, (op, hi, lo, cl) in enumerate(zip(o, h, l, c)):
        rng = hi - lo
        body = abs(cl - op)
        upper = hi - max(op, cl)
        lower = min(op, cl) - lo
        body_ratio = body / rng if rng else 0.0
        upper_ratio = upper / rng if rng else 0.0
        lower_ratio = lower / rng if rng else 0.0
        direction = "bullish" if cl > op else "bearish" if cl < op else "neutral"

        item = {
            "index": i,
            "direction": direction,
            "body_ratio": body_ratio,
            "upper_wick_ratio": upper_ratio,
            "lower_wick_ratio": lower_ratio,
        }
        candles.append(item)

        def add(name):
            patterns.append({"index": i, "pattern": name, "scope": "single_candle"})

        if rng > 0:
            if body_ratio <= 0.10:
                add("doji")
            if body_ratio <= 0.30 and upper_ratio >= 0.30 and lower_ratio >= 0.30:
                add("spinning_top")
            if body_ratio >= 0.90 and upper_ratio <= 0.05 and lower_ratio <= 0.05:
                add("marubozu")
            if lower >= 2 * max(body, 1e-15) and upper <= max(body * 0.5, 1e-15):
                add("hammer_shape" if i == 0 or c[i-1] >= c[i] else "hanging_man_shape")
            if upper >= 2 * max(body, 1e-15) and lower <= max(body * 0.5, 1e-15):
                add("shooting_star_shape" if i == 0 or c[i-1] <= c[i] else "inverted_hammer_shape")

        if i >= 1:
            po, pc = o[i-1], c[i-1]
            if pc < po and cl > op and op <= pc and cl >= po:
                patterns.append({"index": i, "pattern": "bullish_engulfing", "scope": "two_candles"})
            elif pc > po and cl < op and op >= pc and cl <= po:
                patterns.append({"index": i, "pattern": "bearish_engulfing", "scope": "two_candles"})

            prev_mid = (po + pc) / 2
            if pc < po and cl > op and op < pc and cl > prev_mid and cl < po:
                patterns.append({"index": i, "pattern": "piercing_line", "scope": "two_candles"})
            if pc > po and cl < op and op > pc and cl < prev_mid and cl > po:
                patterns.append({"index": i, "pattern": "dark_cloud_cover", "scope": "two_candles"})

        if i >= 2:
            a_bear = c[i-2] < o[i-2]
            b_small = abs(c[i-1] - o[i-1]) <= (h[i-1] - l[i-1]) * 0.30
            c_bull = cl > op
            if a_bear and b_small and c_bull and cl > (o[i-2] + c[i-2]) / 2:
                patterns.append({"index": i, "pattern": "morning_star", "scope": "three_candles"})
            a_bull = c[i-2] > o[i-2]
            c_bear = cl < op
            if a_bull and b_small and c_bear and cl < (o[i-2] + c[i-2]) / 2:
                patterns.append({"index": i, "pattern": "evening_star", "scope": "three_candles"})

            if c[i-2] > o[i-2] and c[i-1] > o[i-1] and cl > op:
                if c[i-1] > c[i-2] and cl > c[i-1]:
                    patterns.append({"index": i, "pattern": "three_white_soldiers_candidate", "scope": "three_candles"})
            if c[i-2] < o[i-2] and c[i-1] < o[i-1] and cl < op:
                if c[i-1] < c[i-2] and cl < c[i-1]:
                    patterns.append({"index": i, "pattern": "three_black_crows_candidate", "scope": "three_candles"})

    return {
        "patterns": patterns,
        "candles": candles,
        "data_points": len(c),
        "status": "calculated",
        "trading_signal": False,
    }


def elliott_wave_analysis(high, low, left=2, right=2):
    h = _series(high, "high")
    l = _series(low, "low")
    if len(h) != len(l):
        raise TechnicalAnalysisInputError("high and low lengths differ")

    pivots = _pivot_sequence(h, l, left, right)
    if len(pivots) < 6:
        return {
            "status": "insufficient_data",
            "candidate": None,
            "pivot_count": len(pivots),
            "limitations": ["six alternating pivots are required for a five-wave candidate"],
        }

    p = pivots[-6:]
    kinds = [x["kind"] for x in p]
    bullish = kinds == ["low", "high", "low", "high", "low", "high"]
    bearish = kinds == ["high", "low", "high", "low", "high", "low"]

    if not (bullish or bearish):
        return {
            "status": "no_valid_alternating_sequence",
            "candidate": None,
            "pivot_count": len(pivots),
            "limitations": ["latest six pivots do not alternate in a directional impulse sequence"],
        }

    prices = [x["price"] for x in p]
    if bullish:
        w1 = prices[1] - prices[0]
        w2 = prices[1] - prices[2]
        w3 = prices[3] - prices[2]
        w4 = prices[3] - prices[4]
        w5 = prices[5] - prices[4]
        rule2 = prices[2] > prices[0]
        rule4 = prices[4] > prices[1]
    else:
        w1 = prices[0] - prices[1]
        w2 = prices[2] - prices[1]
        w3 = prices[2] - prices[3]
        w4 = prices[4] - prices[3]
        w5 = prices[4] - prices[5]
        rule2 = prices[2] < prices[0]
        rule4 = prices[4] < prices[1]

    positive = min(w1, w2, w3, w4, w5) > 0
    rule3 = positive and w3 >= min(w1, w5)
    valid = positive and rule2 and rule3 and rule4

    return {
        "status": "candidate_valid" if valid else "candidate_invalid",
        "candidate": {
            "type": "five_wave_impulse",
            "direction": "bullish" if bullish else "bearish",
            "pivots": p,
            "wave_lengths": {"wave_1": w1, "wave_2": w2, "wave_3": w3, "wave_4": w4, "wave_5": w5},
            "rules": {
                "wave_2_does_not_exceed_origin": rule2,
                "wave_3_not_shortest": rule3,
                "wave_4_does_not_overlap_wave_1": rule4,
            },
            "invalidation": "Re-evaluate the count if price violates the wave-1 origin or wave-1 territory constraints.",
            "confidence": "heuristic_candidate_only",
        },
        "pivot_count": len(pivots),
        "limitations": [
            "automatic wave degree identification is not provided",
            "alternate counts may exist",
            "this is not a deterministic forecast",
        ],
        "trading_signal": False,
    }


def harmonic_pattern_analysis(high, low, left=2, right=2, tolerance=0.08):
    h = _series(high, "high")
    l = _series(low, "low")
    if len(h) != len(l):
        raise TechnicalAnalysisInputError("high and low lengths differ")
    if not isinstance(tolerance, (int, float)) or not 0 < tolerance < 0.30:
        raise TechnicalAnalysisInputError("tolerance must be between 0 and 0.30")

    pivots = _pivot_sequence(h, l, left, right)
    if len(pivots) < 5:
        return {
            "status": "insufficient_data",
            "patterns": [],
            "pivot_count": len(pivots),
        }

    x, a, b, c, d = pivots[-5:]
    xa = abs(a["price"] - x["price"])
    ab = abs(b["price"] - a["price"])
    bc = abs(c["price"] - b["price"])
    cd = abs(d["price"] - c["price"])
    ad = abs(d["price"] - a["price"])

    if min(xa, ab, bc, cd) <= 0:
        return {"status": "invalid_pivot_geometry", "patterns": [], "pivot_count": len(pivots)}

    ratios = {
        "AB_XA": ab / xa,
        "BC_AB": bc / ab,
        "CD_BC": cd / bc,
        "AD_XA": ad / xa,
    }

    specs = {
        "gartley": {"AB_XA": (0.618, 0.08), "BC_AB": (0.382, 0.886), "CD_BC": (1.272, 1.618), "AD_XA": (0.786, 0.08)},
        "bat": {"AB_XA": (0.382, 0.50), "BC_AB": (0.382, 0.886), "CD_BC": (1.618, 2.618), "AD_XA": (0.886, 0.08)},
        "butterfly": {"AB_XA": (0.786, 0.08), "BC_AB": (0.382, 0.886), "CD_BC": (1.618, 2.618), "AD_XA": (1.272, 0.10)},
        "crab": {"AB_XA": (0.382, 0.618), "BC_AB": (0.382, 0.886), "CD_BC": (2.24, 3.618), "AD_XA": (1.618, 0.10)},
    }

    matches = []
    for name, spec in specs.items():
        checks = {}
        for key, (target, band) in spec.items():
            allowed = max(band, tolerance) if band < 1 else band
            checks[key] = abs(ratios[key] - target) <= allowed
        if all(checks.values()):
            matches.append({
                "pattern": name,
                "status": "candidate",
                "direction": "bullish" if d["kind"] == "low" else "bearish",
                "points": {"X": x, "A": a, "B": b, "C": c, "D": d},
                "ratios": ratios,
                "ratio_checks": checks,
                "tolerance": tolerance,
                "completion": "D pivot detected; confirmation is not implied",
            })

    return {
        "status": "candidate_detected" if matches else "no_harmonic_candidate_detected",
        "patterns": matches,
        "ratios": ratios,
        "pivot_count": len(pivots),
        "trading_signal": False,
    }



# BEHZAD_PHASE_03_3_LEVELS_GEOMETRY

def support_resistance_analysis(
    high, low, close, left=2, right=2, tolerance=0.015
):
    """Cluster confirmed swing pivots into descriptive support/resistance zones."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError("high/low/close lengths differ")
    if not isinstance(tolerance, (int, float)) or not 0 < tolerance < 0.25:
        raise TechnicalAnalysisInputError("tolerance must be between 0 and 0.25")

    pivots = []
    for p in swing_points(h, l, left, right)["swing_highs"]:
        pivots.append({**p, "pivot_type": "resistance"})
    for p in swing_points(h, l, left, right)["swing_lows"]:
        pivots.append({**p, "pivot_type": "support"})
    pivots.sort(key=lambda x: x["index"])

    zones = []
    for pivot in pivots:
        match = None
        for zone in zones:
            scale = max(abs(zone["center"]), abs(pivot["price"]), 1e-12)
            if abs(zone["center"] - pivot["price"]) / scale <= tolerance:
                match = zone
                break
        if match is None:
            zones.append({
                "lower": pivot["price"],
                "upper": pivot["price"],
                "center": pivot["price"],
                "touches": 1,
                "indices": [pivot["index"]],
                "pivot_types": [pivot["pivot_type"]],
            })
        else:
            match["lower"] = min(match["lower"], pivot["price"])
            match["upper"] = max(match["upper"], pivot["price"])
            match["touches"] += 1
            match["indices"].append(pivot["index"])
            match["pivot_types"].append(pivot["pivot_type"])
            match["center"] = (match["lower"] + match["upper"]) / 2

    for zone in zones:
        if c[-1] > zone["upper"]:
            zone["relative_position"] = "price_above_zone"
            zone["current_role"] = "potential_support"
        elif c[-1] < zone["lower"]:
            zone["relative_position"] = "price_below_zone"
            zone["current_role"] = "potential_resistance"
        else:
            zone["relative_position"] = "price_inside_zone"
            zone["current_role"] = "active_test"
        zone["strength_touches"] = zone["touches"]

    zones.sort(key=lambda x: x["center"])
    return {
        "status": "calculated" if zones else "insufficient_pivots",
        "zones": zones,
        "pivot_count": len(pivots),
        "tolerance": tolerance,
        "method": "confirmed_pivot_clustering",
        "limitations": [
            "zones are estimates derived from historical pivots",
            "pivot confirmation requires right-side observations",
            "zone strength is based on touch count only",
        ],
    }


def breakout_analysis(close, zones):
    """Detect close-based crossings of supplied support/resistance zones."""
    c = _series(close, "close")
    if not isinstance(zones, list):
        raise TechnicalAnalysisInputError("zones must be a list")
    events = []
    for zone in zones:
        if not isinstance(zone, dict) or not all(
            k in zone for k in ("lower", "upper", "center")
        ):
            raise TechnicalAnalysisInputError("invalid support/resistance zone")
        lower, upper, center = (
            float(zone["lower"]), float(zone["upper"]), float(zone["center"])
        )
        if lower > upper or not all(
            __import__("math").isfinite(x) for x in (lower, upper, center)
        ):
            raise TechnicalAnalysisInputError("invalid zone boundaries")
        for i in range(1, len(c)):
            if c[i - 1] <= center and c[i] > upper:
                events.append({
                    "index": i, "direction": "upward",
                    "level": center, "zone_lower": lower,
                    "zone_upper": upper, "close": c[i],
                    "event": "upward_breakout",
                })
            elif c[i - 1] >= center and c[i] < lower:
                events.append({
                    "index": i, "direction": "downward",
                    "level": center, "zone_lower": lower,
                    "zone_upper": upper, "close": c[i],
                    "event": "downward_breakout",
                })
    events.sort(key=lambda x: x["index"])
    return {
        "status": "calculated",
        "events": events,
        "method": "close_crossing_zone_boundary",
        "trading_signal": False,
    }


def false_breakout_analysis(close, breakout_events, confirmation_window=3):
    """Flag a breakout as failed only when price closes back through its level."""
    c = _series(close, "close")
    if not isinstance(confirmation_window, int) or confirmation_window < 1:
        raise TechnicalAnalysisInputError("confirmation_window must be >= 1")
    if not isinstance(breakout_events, list):
        raise TechnicalAnalysisInputError("breakout_events must be a list")

    results = []
    for event in breakout_events:
        i = event.get("index")
        direction = event.get("direction")
        level = float(event.get("level"))
        if not isinstance(i, int) or i < 0 or i >= len(c):
            raise TechnicalAnalysisInputError("breakout index is out of range")
        if direction not in ("upward", "downward"):
            raise TechnicalAnalysisInputError("invalid breakout direction")

        end = min(len(c), i + confirmation_window + 1)
        failed_at = None
        for j in range(i + 1, end):
            if direction == "upward" and c[j] < level:
                failed_at = j
                break
            if direction == "downward" and c[j] > level:
                failed_at = j
                break

        results.append({
            "breakout_index": i,
            "direction": direction,
            "level": level,
            "status": "false_breakout" if failed_at is not None
                      else "not_failed_within_window",
            "failure_index": failed_at,
            "confirmation_window": confirmation_window,
        })
    return {"results": results, "method": "subsequent_close_reversal"}


def pullback_analysis(
    high, low, close, breakout_events, tolerance=0.02, window=10
):
    """Identify retests after a breakout; distinguish a touch from a confirmed hold."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError("high/low/close lengths differ")
    if not isinstance(tolerance, (int, float)) or not 0 < tolerance < 0.25:
        raise TechnicalAnalysisInputError("tolerance must be between 0 and 0.25")
    if not isinstance(window, int) or window < 1:
        raise TechnicalAnalysisInputError("window must be >= 1")

    results = []
    for event in breakout_events:
        start = event.get("index")
        direction = event.get("direction")
        level = float(event.get("level"))
        if not isinstance(start, int) or start < 0 or start >= len(c):
            raise TechnicalAnalysisInputError("breakout index is out of range")
        if direction not in ("upward", "downward"):
            raise TechnicalAnalysisInputError("invalid breakout direction")

        band = abs(level) * tolerance
        end = min(len(c), start + window + 1)
        retest = None
        confirmed = None
        for j in range(start + 1, end):
            touched = l[j] <= level + band if direction == "upward" \
                      else h[j] >= level - band
            if not touched:
                continue
            retest = j
            if direction == "upward" and c[j] > level:
                confirmed = j
            elif direction == "downward" and c[j] < level:
                confirmed = j
            break

        results.append({
            "breakout_index": start,
            "direction": direction,
            "level": level,
            "retest_index": retest,
            "confirmation_index": confirmed,
            "status": "confirmed_retest" if confirmed is not None
                      else "retest_candidate" if retest is not None
                      else "no_retest_detected",
            "window": window,
            "tolerance": tolerance,
        })
    return {"results": results, "method": "post_breakout_level_retest"}


def fibonacci_analysis(high, low, left=2, right=2):
    """Calculate retracement levels from the latest chronological swing pair."""
    h = _series(high, "high")
    l = _series(low, "low")
    if len(h) != len(l):
        raise TechnicalAnalysisInputError("high and low lengths differ")
    pivots = []
    for p in swing_points(h, l, left, right)["swing_highs"]:
        pivots.append({**p, "kind": "high"})
    for p in swing_points(h, l, left, right)["swing_lows"]:
        pivots.append({**p, "kind": "low"})
    pivots.sort(key=lambda x: x["index"])

    pair = None
    for a, b in zip(pivots, pivots[1:]):
        if a["kind"] != b["kind"]:
            pair = (a, b)

    if pair is None:
        return {
            "status": "insufficient_swing_pair",
            "levels": {},
            "method": "latest_alternating_confirmed_swings",
        }

    a, b = pair
    swing_low = min(a["price"], b["price"])
    swing_high = max(a["price"], b["price"])
    if swing_high <= swing_low:
        return {"status": "invalid_swing_range", "levels": {}}

    ratios = (0.236, 0.382, 0.5, 0.618, 0.786)
    if a["kind"] == "low" and b["kind"] == "high":
        direction = "upward_swing"
        levels = {
            f"{r:g}": swing_high - (swing_high - swing_low) * r
            for r in ratios
        }
    else:
        direction = "downward_swing"
        levels = {
            f"{r:g}": swing_low + (swing_high - swing_low) * r
            for r in ratios
        }

    return {
        "status": "calculated",
        "direction": direction,
        "swing_start": a,
        "swing_end": b,
        "swing_low": swing_low,
        "swing_high": swing_high,
        "levels": levels,
        "method": "latest_alternating_confirmed_swings",
    }


def gann_analysis(
    close, anchor_index=0, anchor_price=None,
    price_per_bar=1.0, angles=(0.25, 0.5, 1.0, 2.0, 4.0)
):
    """
    Return geometric Gann-style angle lines.
    price_per_bar is an explicit user-supplied scale, not an inferred market fact.
    """
    c = _series(close, "close")
    if not isinstance(anchor_index, int) or not 0 <= anchor_index < len(c):
        raise TechnicalAnalysisInputError("anchor_index is out of range")
    if anchor_price is None:
        anchor_price = c[anchor_index]
    anchor_price = float(anchor_price)
    price_per_bar = float(price_per_bar)
    if not __import__("math").isfinite(anchor_price) or not __import__("math").isfinite(price_per_bar) or price_per_bar <= 0:
        raise TechnicalAnalysisInputError("Gann anchor and scale must be finite; scale must be positive")

    ratios = tuple(float(x) for x in angles)
    if not ratios or any(
        not __import__("math").isfinite(x) or x <= 0 for x in ratios
    ):
        raise TechnicalAnalysisInputError("Gann angles must be positive finite values")

    lines = {}
    for ratio in ratios:
        slope = price_per_bar * ratio
        lines[f"1x{1/ratio:g}"] = {
            "slope_price_per_bar": slope,
            "values": [
                anchor_price + slope * (i - anchor_index)
                for i in range(len(c))
            ],
        }
    return {
        "status": "calculated",
        "anchor_index": anchor_index,
        "anchor_price": anchor_price,
        "price_per_bar": price_per_bar,
        "angles": lines,
        "scale_is_assumption": True,
        "limitations": [
            "angle geometry depends on chart scale and price/time units",
            "no universal Gann scale is inferred from OHLC data",
        ],
    }


def andrews_pitchfork_analysis(high, low, left=2, right=2):
    """Construct a median line and two parallels from the latest 3 alternating pivots."""
    h = _series(high, "high")
    l = _series(low, "low")
    if len(h) != len(l):
        raise TechnicalAnalysisInputError("high and low lengths differ")
    pivots = []
    for p in swing_points(h, l, left, right)["swing_highs"]:
        pivots.append({**p, "kind": "high"})
    for p in swing_points(h, l, left, right)["swing_lows"]:
        pivots.append({**p, "kind": "low"})
    pivots.sort(key=lambda x: x["index"])

    alternating = []
    for p in pivots:
        if not alternating or alternating[-1]["kind"] != p["kind"]:
            alternating.append(p)
        elif p["kind"] == "high" and p["price"] > alternating[-1]["price"]:
            alternating[-1] = p
        elif p["kind"] == "low" and p["price"] < alternating[-1]["price"]:
            alternating[-1] = p

    if len(alternating) < 3:
        return {
            "status": "insufficient_pivots",
            "pivot_count": len(alternating),
            "pitchfork": None,
        }

    p0, p1, p2 = alternating[-3:]
    mid_x = (p1["index"] + p2["index"]) / 2
    mid_y = (p1["price"] + p2["price"]) / 2
    dx = mid_x - p0["index"]
    if dx == 0:
        return {"status": "invalid_geometry", "pitchfork": None}

    slope = (mid_y - p0["price"]) / dx
    intercept = p0["price"] - slope * p0["index"]
    parallel_intercepts = {
        "upper_parallel": p1["price"] - slope * p1["index"],
        "lower_parallel": p2["price"] - slope * p2["index"],
    }
    return {
        "status": "calculated",
        "pitchfork": {
            "pivots": [p0, p1, p2],
            "median_line": {"slope": slope, "intercept": intercept},
            "upper_parallel": {
                "slope": slope, "intercept": parallel_intercepts["upper_parallel"]
            },
            "lower_parallel": {
                "slope": slope, "intercept": parallel_intercepts["lower_parallel"]
            },
        },
        "method": "three_alternating_pivots",
    }


def price_channel_analysis(high, low, close, period=20):
    """Rolling high/low price channel; no future observations are used."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError("high/low/close lengths differ")
    if not isinstance(period, int) or isinstance(period, bool) or period < 2:
        raise TechnicalAnalysisInputError("period must be an integer >= 2")

    rows = []
    for i in range(len(c)):
        if i + 1 < period:
            rows.append({
                "index": i, "status": "insufficient_history",
                "upper": None, "lower": None, "midpoint": None,
                "width": None, "close_position": None,
            })
            continue
        start = i - period + 1
        upper = max(h[start:i+1])
        lower = min(l[start:i+1])
        width = upper - lower
        rows.append({
            "index": i,
            "status": "calculated",
            "upper": upper,
            "lower": lower,
            "midpoint": (upper + lower) / 2,
            "width": width,
            "close_position": (c[i] - lower) / width if width else 0.5,
            "outside_channel": (
                "above" if c[i] > upper else "below" if c[i] < lower else "inside"
            ),
        })
    return {
        "status": "calculated",
        "period": period,
        "values": rows,
        "method": "rolling_high_low_channel",
    }





# BEHZAD_PHASE_03_5_VOLUME_DIVERGENCE_CYCLES

def phase_035_volume_price_analysis(
    open_, high, low, close, volume=None, baseline_period=5
):
    o, h, l, c, v = validate_ohlcv(
        open_, high, low, close, volume
    )

    if (
        not isinstance(baseline_period, int)
        or isinstance(baseline_period, bool)
        or baseline_period < 2
    ):
        raise TechnicalAnalysisInputError(
            "baseline_period must be an integer >= 2"
        )

    if v is None:
        return {
            "status": "unavailable",
            "reason": "volume_data_not_provided",
            "data_points": len(c),
            "observations": [],
            "trading_signal": False,
        }

    observations = []

    for i in range(len(c)):
        spread = h[i] - l[i]
        body = c[i] - o[i]
        previous = v[max(0, i-baseline_period):i]

        if not previous:
            observations.append({
                "index": i,
                "status": "insufficient_volume_history",
                "volume": v[i],
                "relative_volume": None,
                "price_spread": spread,
                "interpretation": "not_assessed",
            })
            continue

        baseline = sum(previous) / len(previous)
        relative = v[i] / baseline if baseline > 0 else None

        if relative is None:
            interpretation = "zero_volume_baseline"
        elif relative >= 1.5:
            interpretation = "volume_expansion"
        elif relative <= 0.5:
            interpretation = "volume_contraction"
        else:
            interpretation = "ordinary_relative_volume"

        observations.append({
            "index": i,
            "status": "calculated",
            "volume": v[i],
            "baseline_volume": baseline,
            "relative_volume": relative,
            "price_spread": spread,
            "body_size": abs(body),
            "price_direction": (
                "up" if body > 0 else
                "down" if body < 0 else "neutral"
            ),
            "interpretation": interpretation,
        })

    return {
        "status": "calculated",
        "method": "rolling_previous_volume_baseline",
        "baseline_period": baseline_period,
        "data_points": len(c),
        "observations": observations,
        "trading_signal": False,
    }


def phase_035_divergence_analysis(
    price, comparison_series, left=2, right=2
):
    p = _series(price, "price")
    x = _series(comparison_series, "comparison_series")

    if len(p) != len(x):
        raise TechnicalAnalysisInputError(
            "price and comparison_series lengths must match"
        )

    lows = _pivots(p, left, right, "low")
    highs = _pivots(p, left, right, "high")

    events = []

    def compare(points, kind):
        pairs = [
            (item["index"], item["price"], x[item["index"]])
            for item in points
        ]

        for a, b in zip(pairs, pairs[1:]):
            dp = b[1] - a[1]
            dx = b[2] - a[2]

            if kind == "low":
                if dp < 0 and dx > 0:
                    label = "regular_bullish_divergence"
                elif dp > 0 and dx < 0:
                    label = "hidden_bullish_divergence"
                else:
                    continue
            else:
                if dp > 0 and dx < 0:
                    label = "regular_bearish_divergence"
                elif dp < 0 and dx > 0:
                    label = "hidden_bearish_divergence"
                else:
                    continue

            events.append({
                "type": label,
                "pivot_type": kind,
                "previous_index": a[0],
                "current_index": b[0],
                "previous_price": a[1],
                "current_price": b[1],
                "previous_comparison": a[2],
                "current_comparison": b[2],
            })

    compare(lows, "low")
    compare(highs, "high")
    events.sort(key=lambda item: item["current_index"])

    enough = len(lows) >= 2 or len(highs) >= 2

    return {
        "status": (
            "calculated" if events else
            "no_divergence_detected" if enough else
            "insufficient_data"
        ),
        "comparison_source": "user_supplied_series",
        "pivot_count": len(lows) + len(highs),
        "events": events,
        "trading_signal": False,
    }


def phase_035_convergence_analysis(
    price, comparison_series, left=2, right=2
):
    p = _series(price, "price")
    x = _series(comparison_series, "comparison_series")

    if len(p) != len(x):
        raise TechnicalAnalysisInputError(
            "price and comparison_series lengths must match"
        )

    lows = _pivots(p, left, right, "low")
    highs = _pivots(p, left, right, "high")
    events = []

    for kind, points in (("low", lows), ("high", highs)):
        pairs = [
            (item["index"], item["price"], x[item["index"]])
            for item in points
        ]

        for a, b in zip(pairs, pairs[1:]):
            dp = b[1] - a[1]
            dx = b[2] - a[2]

            if dp == 0 or dx == 0:
                relation = "flat_or_unchanged"
            elif (dp > 0) == (dx > 0):
                relation = "convergent_movement"
            else:
                relation = "divergent_movement"

            events.append({
                "pivot_type": kind,
                "previous_index": a[0],
                "current_index": b[0],
                "price_change": dp,
                "comparison_change": dx,
                "relation": relation,
            })

    events.sort(key=lambda item: item["current_index"])

    assessed = [
        e for e in events
        if e["relation"] != "flat_or_unchanged"
    ]

    return {
        "status": "calculated" if assessed else "insufficient_data",
        "comparison_source": "user_supplied_series",
        "convergent_count": sum(
            e["relation"] == "convergent_movement"
            for e in assessed
        ),
        "divergent_count": sum(
            e["relation"] == "divergent_movement"
            for e in assessed
        ),
        "events": events,
        "trading_signal": False,
    }


def phase_035_price_cycles(close, left=2, right=2):
    c = _series(close, "close")
    troughs = _pivots(c, left, right, "low")
    indices = [p["index"] for p in troughs]
    intervals = [
        indices[i] - indices[i-1]
        for i in range(1, len(indices))
    ]

    if len(intervals) < 2:
        return {
            "status": "insufficient_cycle_history",
            "data_points": len(c),
            "trough_count": len(indices),
            "troughs": troughs,
            "cycle_intervals": intervals,
            "median_cycle_length": None,
            "trading_signal": False,
        }

    ordered = sorted(intervals)
    middle = len(ordered) // 2

    median = (
        float(ordered[middle])
        if len(ordered) % 2
        else (ordered[middle-1] + ordered[middle]) / 2.0
    )

    mean = sum(intervals) / len(intervals)

    return {
        "status": "calculated",
        "method": "confirmed_local_trough_intervals",
        "data_points": len(c),
        "trough_count": len(indices),
        "troughs": troughs,
        "cycle_intervals": intervals,
        "median_cycle_length": median,
        "mean_cycle_length": mean,
        "mean_absolute_interval_deviation": (
            sum(abs(x-median) for x in intervals) / len(intervals)
        ),
        "limitations": [
            "Historical intervals do not guarantee future periodicity.",
            "Right-side pivot confirmation introduces detection delay.",
            "Cycle length is measured in observations, not calendar time.",
            "No deterministic price forecast is produced.",
        ],
        "trading_signal": False,
    }

# BEHZAD_PHASE_03_6_EXECUTION_TASKS


# BEHZAD_PHASE_03_6_EXECUTION_TASKS

def phase_036_execution_tasks(
    analysis,
    close,
    volume=None,
    indicator_results=None
):
    """
    Consolidated execution checklist for technical analysis.
    Descriptive and evidence-based; never emits trading signals.
    """
    c = _series(close, "close")

    if not isinstance(analysis, dict):
        raise TechnicalAnalysisInputError(
            "analysis must be a dictionary"
        )

    if volume is not None:
        v = _series(volume, "volume")
        if len(v) != len(c):
            raise TechnicalAnalysisInputError(
                "volume length must match close"
            )
        if any(value < 0 for value in v):
            raise TechnicalAnalysisInputError(
                "volume cannot be negative"
            )

    if indicator_results is not None and not isinstance(
        indicator_results, dict
    ):
        raise TechnicalAnalysisInputError(
            "indicator_results must be a dictionary or None"
        )

    tasks = []

    def add(number, name, status, source, evidence=None, limitation=None):
        item = {
            "task": number,
            "name": name,
            "status": status,
            "source": source,
            "evidence": evidence,
        }
        if limitation:
            item["limitation"] = limitation
        tasks.append(item)

    def source_status(value, key="status"):
        if value is None:
            return "unavailable"
        if isinstance(value, dict):
            return value.get(key, "available")
        return "available"

    # 1. Main, medium-term and short-term trend
    trend = analysis.get("trend_analysis")
    add(
        1,
        "primary_medium_short_term_trend",
        source_status(trend),
        "trend_analysis",
        trend,
        "Trend classification depends on available price history."
    )

    # 2. Support and resistance
    zones = analysis.get("support_resistance")
    add(
        2,
        "support_and_resistance",
        source_status(zones),
        "support_resistance",
        zones
    )

    # 3. Trend change
    structure_events = analysis.get("market_structure_events")
    change_events = []
    if isinstance(structure_events, dict):
        change_events = [
            event for event in structure_events.get("events", [])
            if isinstance(event, dict)
            and str(event.get("event", "")).upper() in (
                "CHOCH", "CHANGE_OF_CHARACTER",
                "TREND_CHANGE", "STRUCTURE_CHANGE"
            )
        ]

    add(
        3,
        "trend_change_detection",
        (
            "detected" if change_events else
            "not_detected"
            if isinstance(structure_events, dict)
            else "unavailable"
        ),
        "market_structure_events",
        change_events
    )

    # 4. Chart and candlestick patterns
    patterns = {
        "chart_patterns": analysis.get("chart_patterns"),
        "candlestick_analysis": analysis.get("candlestick_analysis"),
        "candlestick_patterns": analysis.get("candlestick_patterns"),
        "elliott_wave_analysis": analysis.get("elliott_wave_analysis"),
        "harmonic_pattern_analysis": analysis.get("harmonic_pattern_analysis"),
    }
    pattern_available = any(value is not None for value in patterns.values())
    add(
        4,
        "price_and_candlestick_patterns",
        "available" if pattern_available else "unavailable",
        "pattern_analysis_outputs",
        patterns
    )

    # 5. Volume analysis
    vpa = analysis.get("volume_price_analysis")
    add(
        5,
        "volume_analysis",
        source_status(vpa),
        "volume_price_analysis",
        vpa,
        "Real volume data is required; OHLC alone is insufficient."
    )

    # 6. Indicator calculations
    indicators = indicator_results
    add(
        6,
        "indicator_calculations",
        "available" if indicators is not None else "unavailable",
        "explicit_indicator_results",
        indicators,
        "No indicator values are fabricated when results are not supplied."
    )

    # 7. Divergence
    divergence = analysis.get("divergence_analysis")
    add(
        7,
        "divergence_analysis",
        source_status(divergence),
        "divergence_analysis",
        divergence,
        "Requires an explicitly supplied comparison series."
    )

    # 8. Trend strength and momentum
    momentum = None
    if isinstance(indicators, dict):
        momentum = indicators.get("momentum")
    trend_strength = {
        "trend_analysis": trend,
        "momentum": momentum,
    }
    strength_status = (
        "available" if trend is not None and momentum is not None
        else "partial" if trend is not None or momentum is not None
        else "unavailable"
    )
    add(
        8,
        "trend_strength_and_momentum",
        strength_status,
        "trend_analysis_and_indicator_results",
        trend_strength
    )

    # 9. Volatility: population standard deviation of close-to-close returns
    returns = []
    for previous, current in zip(c, c[1:]):
        if previous != 0:
            returns.append((current / previous) - 1.0)

    if len(returns) >= 2:
        average = sum(returns) / len(returns)
        variance = sum(
            (value - average) ** 2 for value in returns
        ) / len(returns)
        volatility = {
            "method": "population_stddev_of_close_returns",
            "observations": len(returns),
            "value": math.sqrt(variance),
            "unit": "decimal_return_per_observation",
        }
        volatility_status = "calculated"
    else:
        volatility = None
        volatility_status = "insufficient_data"

    add(
        9,
        "price_volatility",
        volatility_status,
        "close_series",
        volatility,
        "This is descriptive realized volatility, not an implied-volatility measure."
    )

    # 10. Breakouts and failed breakouts
    breakout = {
        "breakouts": analysis.get("breakout_analysis"),
        "false_breakouts": analysis.get("false_breakout_analysis"),
    }
    breakout_status = (
        "available"
        if any(value is not None for value in breakout.values())
        else "unavailable"
    )
    add(
        10,
        "breakouts_and_failed_breakouts",
        breakout_status,
        "breakout_analysis_and_false_breakout_analysis",
        breakout
    )

    # 11. Multi-timeframe analysis
    multi = analysis.get("multi_timeframe_analysis")
    add(
        11,
        "multi_timeframe_analysis",
        source_status(multi),
        "explicit_timeframe_inputs",
        multi,
        "No timeframe is synthetically resampled."
    )

    # 12. Price gaps and market structure
    gaps_structure = {
        "gaps": analysis.get("gaps"),
        "market_structure": analysis.get("market_structure"),
        "market_structure_events": structure_events,
        "fair_value_gaps": analysis.get("fair_value_gaps"),
        "liquidity_analysis": analysis.get("liquidity_analysis"),
    }
    gaps_status = (
        "available"
        if any(value is not None for value in gaps_structure.values())
        else "unavailable"
    )
    add(
        12,
        "price_gaps_and_market_structure",
        gaps_status,
        "price_action_and_phase_03_4_outputs",
        gaps_structure
    )

    # 13. Distance from moving averages
    distances = None
    if isinstance(indicators, dict):
        distances = indicators.get("moving_average_distances")
    add(
        13,
        "distance_from_moving_averages",
        "available" if distances is not None else "unavailable",
        "explicit_moving_average_distance_results",
        distances,
        "Requires explicit moving-average values or distance calculations."
    )

    # 14. Price behavior around important zones
    zone_behavior = analysis.get("price_zone_behavior")
    add(
        14,
        "price_behavior_at_important_zones",
        "available" if zone_behavior is not None else "unavailable",
        "explicit_price_zone_behavior",
        zone_behavior,
        "Support/resistance zones alone do not prove a reaction or retest."
    )

    # 15. Overbought and oversold
    overbought = None
    if isinstance(indicators, dict):
        overbought = indicators.get("overbought_oversold")
    add(
        15,
        "overbought_oversold_assessment",
        "available" if overbought is not None else "unavailable",
        "explicit_indicator_results",
        overbought,
        "No fixed threshold is assumed without an indicator result."
    )

    # 16. Indicator convergence
    convergence = analysis.get("convergence_analysis")
    add(
        16,
        "indicator_convergence",
        source_status(convergence),
        "convergence_analysis",
        convergence
    )

    # 17. Conflicting signals
    conflicts = None
    if isinstance(indicators, dict):
        conflicts = indicators.get("conflicting_signals")
    add(
        17,
        "conflicting_signal_review",
        "available" if conflicts is not None else "not_assessed",
        "explicit_conflict_analysis",
        conflicts,
        "Conflicts are not inferred from unrelated or missing indicators."
    )

    # 18. Evidence and reasoning record
    evidence = []
    for task in tasks:
        evidence.append({
            "task": task["task"],
            "name": task["name"],
            "status": task["status"],
            "source": task["source"],
            "evidence_present": task["evidence"] is not None,
        })

    add(
        18,
        "analysis_evidence_and_reasoning_log",
        "recorded",
        "phase_03_6_task_results",
        evidence
    )

    return {
        "status": "calculated",
        "task_count": len(tasks),
        "completed_or_assessed": sum(
            item["status"] in (
                "available", "calculated", "detected",
                "not_detected", "recorded"
            )
            for item in tasks
        ),
        "unavailable_or_partial": sum(
            item["status"] in (
                "unavailable", "partial", "not_assessed",
                "insufficient_data"
            )
            for item in tasks
        ),
        "tasks": tasks,
        "trading_signal": False,
    }
