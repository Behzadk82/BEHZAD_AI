from __future__ import annotations

import math
import sqlite3
import json
import hashlib
from datetime import datetime, timezone


class IndicatorInputError(ValueError):
    pass


def _series(values, name="values"):
    if values is None:
        raise IndicatorInputError(f"{name} is required")
    result = []
    for value in values:
        if value is None:
            result.append(None)
            continue
        if isinstance(value, bool):
            raise IndicatorInputError(f"{name} contains boolean")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise IndicatorInputError(f"{name} contains invalid value")
        if not math.isfinite(number):
            raise IndicatorInputError(f"{name} contains non-finite value")
        result.append(number)
    if not result:
        raise IndicatorInputError(f"{name} is empty")
    return result


def _period(period, minimum=1):
    if isinstance(period, bool) or not isinstance(period, int) or period < minimum:
        raise IndicatorInputError("period must be a positive integer")
    return period


def _sma(values, period):
    out = [None] * len(values)
    for i in range(period - 1, len(values)):
        window = values[i-period+1:i+1]
        if all(x is not None for x in window):
            out[i] = sum(window) / period
    return out


def _ema(values, period):
    alpha = 2.0 / (period + 1.0)
    out = [None] * len(values)
    valid = []
    for i, value in enumerate(values):
        if value is None:
            continue
        valid.append((i, value))
        if len(valid) == period:
            seed = sum(x[1] for x in valid) / period
            out[i] = seed
            previous = seed
            break
    else:
        return out
    started = i
    for j in range(started + 1, len(values)):
        value = values[j]
        if value is None:
            continue
        previous = alpha * value + (1 - alpha) * previous
        out[j] = previous
    return out


def _wma(values, period):
    out = [None] * len(values)
    denominator = period * (period + 1) / 2
    for i in range(period - 1, len(values)):
        window = values[i-period+1:i+1]
        if all(x is not None for x in window):
            out[i] = sum((k+1)*v for k, v in enumerate(window)) / denominator
    return out


def _rma(values, period):
    out = [None] * len(values)
    seed_values = []
    previous = None
    for i, value in enumerate(values):
        if value is None:
            continue
        if previous is None:
            seed_values.append(value)
            if len(seed_values) == period:
                previous = sum(seed_values) / period
                out[i] = previous
        else:
            previous = ((previous * (period - 1)) + value) / period
            out[i] = previous
    return out


def _diff(values, lag=1):
    out = [None] * len(values)
    for i in range(lag, len(values)):
        if values[i] is not None and values[i-lag] is not None:
            out[i] = values[i] - values[i-lag]
    return out


def _rolling_std(values, period):
    out = [None] * len(values)
    for i in range(period - 1, len(values)):
        w = values[i-period+1:i+1]
        if all(x is not None for x in w):
            m = sum(w)/period
            out[i] = math.sqrt(sum((x-m)**2 for x in w)/period)
    return out


def _rolling_sum(values, period):
    out = [None] * len(values)
    for i in range(period - 1, len(values)):
        w = values[i-period+1:i+1]
        if all(x is not None for x in w):
            out[i] = sum(w)
    return out


def _rsi(close, period=14):
    changes = _diff(close)
    gains = [None if x is None else max(x, 0) for x in changes]
    losses = [None if x is None else max(-x, 0) for x in changes]
    avg_g = _rma(gains, period)
    avg_l = _rma(losses, period)
    out = [None] * len(close)
    for i, (g, l) in enumerate(zip(avg_g, avg_l)):
        if g is None or l is None:
            continue
        if l == 0:
            out[i] = 100.0 if g > 0 else 50.0
        else:
            out[i] = 100.0 - 100.0/(1.0 + g/l)
    return out


def _true_range(high, low, close):
    out = [None] * len(close)
    for i in range(len(close)):
        if high[i] is None or low[i] is None:
            continue
        if i == 0 or close[i-1] is None:
            out[i] = high[i] - low[i]
        else:
            out[i] = max(
                high[i]-low[i],
                abs(high[i]-close[i-1]),
                abs(low[i]-close[i-1])
            )
    return out


def _macd(close, fast=12, slow=26, signal=9):
    if fast >= slow:
        raise IndicatorInputError("MACD fast period must be below slow period")
    ef = _ema(close, fast)
    es = _ema(close, slow)
    line = [
        None if a is None or b is None else a-b
        for a, b in zip(ef, es)
    ]
    sig = _ema(line, signal)
    hist = [
        None if a is None or b is None else a-b
        for a, b in zip(line, sig)
    ]
    return {"macd": line, "signal": sig, "histogram": hist}


def _bollinger(close, period=20, deviations=2.0):
    middle = _sma(close, period)
    std = _rolling_std(close, period)
    upper, lower, width = [], [], []
    for m, s in zip(middle, std):
        if m is None or s is None:
            upper.append(None)
            lower.append(None)
            width.append(None)
        else:
            u, l = m + deviations*s, m - deviations*s
            upper.append(u)
            lower.append(l)
            width.append(None if m == 0 else (u-l)/abs(m))
    return {"middle": middle, "upper": upper, "lower": lower, "bandwidth": width}


def _obv(close, volume):
    if len(close) != len(volume):
        raise IndicatorInputError("close and volume lengths differ")
    out = [None] * len(close)
    running = 0.0
    for i in range(len(close)):
        if close[i] is None or volume[i] is None:
            continue
        if volume[i] < 0:
            raise IndicatorInputError("negative volume")
        if i and close[i-1] is not None:
            if close[i] > close[i-1]:
                running += volume[i]
            elif close[i] < close[i-1]:
                running -= volume[i]
        out[i] = running
    return out


def _mfi(high, low, close, volume, period=14):
    n = len(close)
    if not (len(high) == len(low) == len(volume) == n):
        raise IndicatorInputError("OHLCV lengths differ")
    flow = [None] * n
    typical = [None] * n
    for i in range(n):
        if any(x is None for x in (high[i], low[i], close[i], volume[i])):
            continue
        if volume[i] < 0:
            raise IndicatorInputError("negative volume")
        typical[i] = (high[i]+low[i]+close[i])/3
        flow[i] = typical[i]*volume[i]
    out = [None] * n
    for i in range(period, n):
        pos = neg = 0.0
        valid = True
        for j in range(i-period+1, i+1):
            if flow[j] is None or flow[j-1] is None or typical[j] is None or typical[j-1] is None:
                valid = False
                break
            if typical[j] > typical[j-1]:
                pos += flow[j]
            elif typical[j] < typical[j-1]:
                neg += flow[j]
        if not valid:
            continue
        if neg == 0:
            out[i] = 100.0 if pos else 50.0
        else:
            ratio = pos/neg
            out[i] = 100.0 - 100.0/(1.0+ratio)
    return out


def _roc(close, period=12):
    out = [None] * len(close)
    for i in range(period, len(close)):
        a, b = close[i], close[i-period]
        if a is not None and b not in (None, 0):
            out[i] = (a/b-1.0)*100.0
    return out


def _stochastic(high, low, close, period=14, smooth=3):
    k = [None] * len(close)
    for i in range(period-1, len(close)):
        h = high[i-period+1:i+1]
        l = low[i-period+1:i+1]
        if close[i] is None or any(x is None for x in h+l):
            continue
        hh, ll = max(h), min(l)
        k[i] = 50.0 if hh == ll else 100.0*(close[i]-ll)/(hh-ll)
    return {"k": k, "d": _sma(k, smooth)}


def _cci(high, low, close, period=20):
    tp = [
        None if any(x is None for x in row) else sum(row)/3
        for row in zip(high, low, close)
    ]
    mean = _sma(tp, period)
    out = [None] * len(close)
    for i in range(period-1, len(close)):
        w = tp[i-period+1:i+1]
        if mean[i] is None or any(x is None for x in w):
            continue
        md = sum(abs(x-mean[i]) for x in w)/period
        out[i] = 0.0 if md == 0 else (tp[i]-mean[i])/(0.015*md)
    return out


def _adx(high, low, close, period=14):
    n = len(close)
    plus_dm = [None]*n
    minus_dm = [None]*n
    for i in range(1, n):
        if any(x is None for x in (high[i], low[i], high[i-1], low[i-1])):
            continue
        up = high[i]-high[i-1]
        down = low[i-1]-low[i]
        plus_dm[i] = up if up > down and up > 0 else 0.0
        minus_dm[i] = down if down > up and down > 0 else 0.0
    tr = _true_range(high, low, close)
    atr = _rma(tr, period)
    p = _rma(plus_dm, period)
    m = _rma(minus_dm, period)
    plus_di, minus_di = [None]*n, [None]*n
    dx = [None]*n
    for i in range(n):
        if atr[i] in (None, 0) or p[i] is None or m[i] is None:
            continue
        plus_di[i] = 100*p[i]/atr[i]
        minus_di[i] = 100*m[i]/atr[i]
        den = plus_di[i]+minus_di[i]
        dx[i] = 0.0 if den == 0 else 100*abs(plus_di[i]-minus_di[i])/den
    return {"plus_di": plus_di, "minus_di": minus_di, "adx": _rma(dx, period)}


def _williams(high, low, close, period=14):
    out = [None]*len(close)
    for i in range(period-1, len(close)):
        h, l = high[i-period+1:i+1], low[i-period+1:i+1]
        if close[i] is None or any(x is None for x in h+l):
            continue
        hh, ll = max(h), min(l)
        out[i] = 0.0 if hh == ll else -100*(hh-close[i])/(hh-ll)
    return out


def _cmf(high, low, close, volume, period=20):
    mfv, vol = [], []
    for h, l, c, v in zip(high, low, close, volume):
        if any(x is None for x in (h,l,c,v)):
            mfv.append(None); vol.append(None)
        else:
            if v < 0:
                raise IndicatorInputError("negative volume")
            mult = 0.0 if h == l else ((c-l)-(h-c))/(h-l)
            mfv.append(mult*v); vol.append(v)
    sm = _rolling_sum(mfv, period)
    sv = _rolling_sum(vol, period)
    return [None if a is None or b in (None,0) else a/b for a,b in zip(sm,sv)]


def _vwap(high, low, close, volume):
    tpv, vols = [], []
    for h,l,c,v in zip(high,low,close,volume):
        if any(x is None for x in (h,l,c,v)):
            tpv.append(None); vols.append(None)
        else:
            if v < 0:
                raise IndicatorInputError("negative volume")
            tpv.append(((h+l+c)/3)*v); vols.append(v)
    a=b=0.0
    out=[]
    for x,v in zip(tpv,vols):
        if x is None or v is None:
            out.append(None); continue
        a += x; b += v
        out.append(None if b == 0 else a/b)
    return out


def _atr(high, low, close, period=14):
    return _rma(_true_range(high,low,close), period)


def _donchian(high, low, period=20):
    upper, lower = [None]*len(high), [None]*len(low)
    mid = [None]*len(high)
    for i in range(period-1,len(high)):
        h,l=high[i-period+1:i+1],low[i-period+1:i+1]
        if any(x is None for x in h+l):
            continue
        upper[i],lower[i]=max(h),min(l)
        mid[i]=(upper[i]+lower[i])/2
    return {"upper":upper,"lower":lower,"middle":mid}


def _zscore(values, period=20):
    mean=_sma(values,period)
    std=_rolling_std(values,period)
    return [
        None if x is None or m is None or s in (None,0) else (x-m)/s
        for x,m,s in zip(values,mean,std)
    ]


def _linear_slope(values, period=20):
    out=[None]*len(values)
    xs=list(range(period))
    xm=sum(xs)/period
    den=sum((x-xm)**2 for x in xs)
    for i in range(period-1,len(values)):
        w=values[i-period+1:i+1]
        if any(x is None for x in w):
            continue
        ym=sum(w)/period
        out[i]=sum((x-xm)*(y-ym) for x,y in zip(xs,w))/den
    return out


def _rolling_corr(a,b,period=20):
    if len(a)!=len(b):
        raise IndicatorInputError("series lengths differ")
    out=[None]*len(a)
    for i in range(period-1,len(a)):
        x=a[i-period+1:i+1]; y=b[i-period+1:i+1]
        if any(v is None for v in x+y):
            continue
        mx,my=sum(x)/period,sum(y)/period
        vx=sum((v-mx)**2 for v in x)
        vy=sum((v-my)**2 for v in y)
        if vx==0 or vy==0:
            continue
        out[i]=sum((u-mx)*(v-my) for u,v in zip(x,y))/math.sqrt(vx*vy)
    return out


def calculate(name, data, **params):
    name=name.upper().replace(" ","_").replace("-","_")
    # CODE73_CUMULATIVE_VOLUME_DELTA
    if name in {'CUMULATIVE_VOLUME_DELTA', 'CVD', 'CUMULATIVE_DELTA'}:
        from math import isfinite
        if not isinstance(data, dict):
            raise ValueError('CVD requires trade-side volume data')
        buy_raw = data.get('buy_volume', data.get('aggressive_buy_volume'))
        sell_raw = data.get('sell_volume', data.get('aggressive_sell_volume'))
        if buy_raw is None or sell_raw is None:
            raise ValueError('CVD requires actual buy_volume and sell_volume')
        def _code73_values(values, field):
            if not isinstance(values, (list, tuple)) or not values:
                raise ValueError(field + ' must be a non-empty list or tuple')
            result = []
            for item in values:
                if isinstance(item, bool):
                    raise ValueError(field + ' contains invalid value')
                try:
                    number = float(item)
                except (TypeError, ValueError):
                    raise ValueError(field + ' contains non-numeric value')
                if not isfinite(number) or number < 0:
                    raise ValueError(field + ' requires finite non-negative values')
                result.append(number)
            return result
        buy = _code73_values(buy_raw, 'buy_volume')
        sell = _code73_values(sell_raw, 'sell_volume')
        if len(buy) != len(sell):
            raise ValueError('buy_volume and sell_volume length mismatch')
        delta = [b - s for b, s in zip(buy, sell)]
        cumulative = []
        running = 0.0
        for value in delta:
            running += value
            if not isfinite(running):
                raise ValueError('CVD cumulative overflow')
            cumulative.append(running)
        return {
            'indicator': 'CUMULATIVE_VOLUME_DELTA',
            'buy_volume': buy,
            'sell_volume': sell,
            'volume_delta': delta,
            'cumulative_volume_delta': cumulative,
            'final_cumulative_delta': running,
            'observations': len(delta),
            'source': 'actual_trade_side_volume',
            'status': 'calculated',
        }

    # CODE 70: ORDER BOOK SERIES ADAPTER
    if name == "ORDER_BOOK_IMBALANCE":
        import math as _math

        _snapshot = data.get("order_book_snapshot")
        if _snapshot is None:
            _snapshot = data.get("snapshot")

        if not isinstance(_snapshot, dict):
            raise IndicatorInputError(
                "ORDER_BOOK_IMBALANCE requires a real order-book snapshot"
            )

        _bids = _snapshot.get("bids")
        _asks = _snapshot.get("asks")

        if not isinstance(_bids, (list, tuple)):
            raise IndicatorInputError("Invalid order-book bids")
        if not isinstance(_asks, (list, tuple)):
            raise IndicatorInputError("Invalid order-book asks")

        _levels = params.get("levels", 5)
        if (
            isinstance(_levels, bool)
            or not isinstance(_levels, int)
            or _levels < 1
        ):
            raise IndicatorInputError("levels must be a positive integer")

        def _book_quantity(_level):
            if isinstance(_level, dict):
                _value = _level.get("size")
                if _value is None:
                    _value = _level.get("quantity")
                if _value is None:
                    _value = _level.get("volume")
            elif isinstance(_level, (list, tuple)) and len(_level) >= 2:
                _value = _level[1]
            else:
                raise IndicatorInputError("Invalid order-book level")

            if isinstance(_value, bool):
                raise IndicatorInputError("Invalid order-book quantity")

            try:
                _value = float(_value)
            except (TypeError, ValueError):
                raise IndicatorInputError("Invalid order-book quantity")

            if not _math.isfinite(_value) or _value < 0:
                raise IndicatorInputError("Invalid order-book quantity")

            return _value

        _bid_total = sum(
            _book_quantity(x) for x in _bids[:_levels]
        )
        _ask_total = sum(
            _book_quantity(x) for x in _asks[:_levels]
        )

        try:
            from . import registry as _registry
            _function = _registry.FUNCTIONS.get(name)
        except Exception as exc:
            raise IndicatorInputError(
                "Order-book registry lookup failed"
            ) from exc

        if not callable(_function):
            raise IndicatorInputError(
                "ORDER_BOOK_IMBALANCE function unavailable"
            )

        try:
            # The registered implementation accepts buy_volume, sell_volume.
            # These one-element series are derived only from actual book levels.
            _result = _function(
                [_bid_total],
                [_ask_total],
            )
        except Exception as exc:
            raise IndicatorInputError(
                f"Order-book indicator calculation failed: {exc}"
            ) from exc

        def _validate_order_result(_value):
            if _value is None:
                return
            if isinstance(_value, bool):
                return
            if isinstance(_value, (int, float)):
                if not _math.isfinite(float(_value)):
                    raise IndicatorInputError(
                        "Order-book indicator returned non-finite value"
                    )
                return
            if isinstance(_value, dict):
                for _item in _value.values():
                    _validate_order_result(_item)
                return
            if isinstance(_value, (list, tuple)):
                for _item in _value:
                    _validate_order_result(_item)
                return

        _validate_order_result(_result)

        return {
            "indicator": _result,
            "bid_size": _bid_total,
            "ask_size": _ask_total,
            "levels": _levels,
            "bid_levels_used": min(len(_bids), _levels),
            "ask_levels_used": min(len(_asks), _levels),
            "imbalance": (
                (_bid_total - _ask_total) / (_bid_total + _ask_total)
                if (_bid_total + _ask_total) > 0
                else None
            ),
            "imbalance_status": (
                "available"
                if (_bid_total + _ask_total) > 0
                else "undefined_zero_depth"
            ),
            "source": "order_book_snapshot",
        }

    # CODE 69: SNAPSHOT-BASED ORDER BOOK
    if name == "ORDER_BOOK_IMBALANCE":
        import math as _math

        _snapshot = data.get("order_book_snapshot")
        if _snapshot is None:
            _snapshot = data.get("snapshot")

        if not isinstance(_snapshot, dict):
            raise IndicatorInputError(
                "ORDER_BOOK_IMBALANCE requires a real order-book snapshot"
            )

        _bids = _snapshot.get("bids")
        _asks = _snapshot.get("asks")

        if not isinstance(_bids, (list, tuple)):
            raise IndicatorInputError("Order-book bids must be a list")

        if not isinstance(_asks, (list, tuple)):
            raise IndicatorInputError("Order-book asks must be a list")

        _levels = params.get("levels", 5)
        if (
            isinstance(_levels, bool)
            or not isinstance(_levels, int)
            or _levels < 1
        ):
            raise IndicatorInputError("levels must be a positive integer")

        def _extract_book_size(_level):
            if isinstance(_level, dict):
                _raw = _level.get("size")
                if _raw is None:
                    _raw = _level.get("quantity")
                if _raw is None:
                    _raw = _level.get("volume")
            elif isinstance(_level, (list, tuple)) and len(_level) >= 2:
                _raw = _level[1]
            else:
                raise IndicatorInputError(
                    "Invalid order-book level structure"
                )

            if isinstance(_raw, bool):
                raise IndicatorInputError("Invalid order-book size")

            try:
                _value = float(_raw)
            except (TypeError, ValueError):
                raise IndicatorInputError("Invalid order-book size")

            if not _math.isfinite(_value) or _value < 0:
                raise IndicatorInputError("Invalid order-book size")

            return _value

        _bid_sizes = [
            _extract_book_size(x) for x in _bids[:_levels]
        ]
        _ask_sizes = [
            _extract_book_size(x) for x in _asks[:_levels]
        ]

        _bid_total = sum(_bid_sizes)
        _ask_total = sum(_ask_sizes)
        _denominator = _bid_total + _ask_total

        _imbalance = (
            (_bid_total - _ask_total) / _denominator
            if _denominator > 0
            else None
        )

        return {
            "bid_size": _bid_total,
            "ask_size": _ask_total,
            "imbalance": _imbalance,
            "levels": _levels,
            "bid_levels_used": len(_bid_sizes),
            "ask_levels_used": len(_ask_sizes),
            "source": "order_book_snapshot",
        }

    close=_series(data.get("close"),"close")
    period=_period(params.get("period",14))
    high=data.get("high")
    low=data.get("low")
    volume=data.get("volume")

    if name in ("SMA","SIMPLE_MOVING_AVERAGE"):
        return _sma(close,period)
    if name in ("EMA","EXPONENTIAL_MOVING_AVERAGE"):
        return _ema(close,period)
    if name=="WMA":
        return _wma(close,period)
    if name=="SMMA":
        return _rma(close,period)
    if name=="DEMA":
        e=_ema(close,period); e2=_ema(e,period)
        return [None if a is None or b is None else 2*a-b for a,b in zip(e,e2)]
    if name=="TEMA":
        e=_ema(close,period); e2=_ema(e,period); e3=_ema(e2,period)
        return [None if any(x is None for x in (a,b,c)) else 3*a-3*b+c for a,b,c in zip(e,e2,e3)]
    if name=="HMA":
        half=max(1,period//2); root=max(1,int(math.sqrt(period)))
        a,b=_wma(close,half),_wma(close,period)
        diff=[None if x is None or y is None else 2*x-y for x,y in zip(a,b)]
        return _wma(diff,root)
    if name=="ZLEMA":
        lag=(period-1)//2
        adjusted=[None if close[i] is None or (i>=lag and close[i-lag] is None) else close[i] if i<lag else 2*close[i]-close[i-lag] for i in range(len(close))]
        return _ema(adjusted,period)
    if name=="KAMA":
        fast,slow=2/3,2/31
        out=[None]*len(close)
        for i in range(period,len(close)):
            w=close[i-period:i+1]
            if any(x is None for x in w): continue
            change=abs(w[-1]-w[0])
            volatility=sum(abs(w[j]-w[j-1]) for j in range(1,len(w)))
            er=0 if volatility==0 else change/volatility
            sc=(er*(fast-slow)+slow)**2
            prev=out[i-1] if i and out[i-1] is not None else sum(w[:-1])/period
            out[i]=prev+sc*(w[-1]-prev)
        return out
    if name=="RSI":
        return _rsi(close,period)
    if name=="ROC":
        return _roc(close,period)
    if name=="MOMENTUM":
        return _diff(close,period)
    if name=="MACD":
        return _macd(close,params.get("fast",12),params.get("slow",26),params.get("signal",9))
    if name=="MACD_HISTOGRAM":
        return _macd(close,params.get("fast",12),params.get("slow",26),params.get("signal",9))["histogram"]
    if name in ("BOLLINGER","BOLLINGER_BANDS"):
        return _bollinger(close,period,params.get("deviations",2.0))
    if name=="BOLLINGER_BANDWIDTH":
        return _bollinger(close,period,params.get("deviations",2.0))["bandwidth"]
    if name=="STANDARD_DEVIATION":
        return _rolling_std(close,period)
    if name=="ATR":
        return _atr(_series(high,"high"),_series(low,"low"),close,period)
    if name=="NATR":
        atr=_atr(_series(high,"high"),_series(low,"low"),close,period)
        return [None if a is None or c in (None,0) else 100*a/abs(c) for a,c in zip(atr,close)]
    if name=="ADX":
        return _adx(_series(high,"high"),_series(low,"low"),close,period)
    if name=="STOCHASTIC":
        return _stochastic(_series(high,"high"),_series(low,"low"),close,period,params.get("smooth",3))
    if name=="WILLIAMS_R":
        return _williams(_series(high,"high"),_series(low,"low"),close,period)
    if name=="CCI":
        return _cci(_series(high,"high"),_series(low,"low"),close,period)
    if name=="OBV":
        return _obv(close,_series(volume,"volume"))
    if name=="MFI":
        return _mfi(_series(high,"high"),_series(low,"low"),close,_series(volume,"volume"),period)
    if name=="CMF":
        return _cmf(_series(high,"high"),_series(low,"low"),close,_series(volume,"volume"),period)
    if name=="VWAP":
        return _vwap(_series(high,"high"),_series(low,"low"),close,_series(volume,"volume"))
    if name=="DONCHIAN":
        return _donchian(_series(high,"high"),_series(low,"low"),period)
    if name=="Z_SCORE":
        return _zscore(close,period)
    if name=="LINEAR_REGRESSION_SLOPE":
        return _linear_slope(close,period)
    if name=="ROLLING_CORRELATION":
        other=_series(data.get("comparison"),"comparison")
        return _rolling_corr(close,other,period)

    raise IndicatorInputError(f"Indicator implementation not installed: {name}")


IMPLEMENTED = {
    "SMA","EMA","WMA","SMMA","DEMA","TEMA","HMA","ZLEMA","KAMA",
    "RSI","ROC","MOMENTUM","MACD","MACD_HISTOGRAM","BOLLINGER",
    "BOLLINGER_BANDS","BOLLINGER_BANDWIDTH","STANDARD_DEVIATION",
    "ATR","NATR","ADX","STOCHASTIC","WILLIAMS_R","CCI","OBV","MFI",
    "CMF","VWAP","DONCHIAN","Z_SCORE","LINEAR_REGRESSION_SLOPE",
    "ROLLING_CORRELATION"
}

def persist_result(database_path, instrument_id, indicator_name, result,
                   input_hash, parameters=None, source_ids=None):
    now=datetime.now(timezone.utc).isoformat()
    payload=json.dumps(result,ensure_ascii=False,sort_keys=True,default=str)
    digest=hashlib.sha256(payload.encode()).hexdigest()
    params=json.dumps(parameters or {},ensure_ascii=False,sort_keys=True)
    sources=json.dumps(source_ids or [],ensure_ascii=False)
    with sqlite3.connect(database_path) as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS mother_indicator_execution_results (
            result_id INTEGER PRIMARY KEY AUTOINCREMENT,
            instrument_id TEXT NOT NULL,
            indicator_name TEXT NOT NULL,
            input_hash TEXT NOT NULL,
            result_hash TEXT NOT NULL,
            parameters_json TEXT NOT NULL,
            source_ids_json TEXT NOT NULL,
            result_json TEXT NOT NULL,
            calculated_at TEXT NOT NULL
        )
        """)
        conn.execute("""
        INSERT INTO mother_indicator_execution_results
        (instrument_id,indicator_name,input_hash,result_hash,
         parameters_json,source_ids_json,result_json,calculated_at)
        VALUES (?,?,?,?,?,?,?,?)
        """,(instrument_id,indicator_name,input_hash,digest,params,sources,payload,now))
    return digest
