
from __future__ import annotations

from datetime import datetime, timezone
import math
import sqlite3
import json
import hashlib


class MarketCalculationError(ValueError):
    pass


def _series(values, name):
    if not isinstance(values, (list, tuple)) or not values:
        raise MarketCalculationError(name + " must be a non-empty sequence")
    result = []
    for value in values:
        if value is None or isinstance(value, bool):
            raise MarketCalculationError(name + " contains missing or invalid values")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise MarketCalculationError(name + " contains a non-numeric value")
        if not math.isfinite(number):
            raise MarketCalculationError(name + " contains a non-finite value")
        result.append(number)
    return result


def _period(period, minimum=1):
    if isinstance(period, bool) or not isinstance(period, int) or period < minimum:
        raise MarketCalculationError("invalid period")
    return period


def sma(values, period):
    x = _series(values, "values")
    p = _period(period)
    return [
        None if i + 1 < p else sum(x[i-p+1:i+1]) / p
        for i in range(len(x))
    ]


def ema(values, period):
    x = _series(values, "values")
    p = _period(period)
    alpha = 2.0 / (p + 1.0)
    out = [None] * len(x)
    if len(x) < p:
        return out
    seed = sum(x[:p]) / p
    out[p-1] = seed
    previous = seed
    for i in range(p, len(x)):
        previous = alpha * x[i] + (1.0-alpha) * previous
        out[i] = previous
    return out


def rsi(values, period=14):
    x = _series(values, "values")
    p = _period(period)
    out = [None] * len(x)
    if len(x) <= p:
        return out
    gains = [max(x[i]-x[i-1], 0.0) for i in range(1, len(x))]
    losses = [max(x[i-1]-x[i], 0.0) for i in range(1, len(x))]
    avg_gain = sum(gains[:p]) / p
    avg_loss = sum(losses[:p]) / p

    def value(g, l):
        if g == 0 and l == 0:
            return 50.0
        if l == 0:
            return 100.0
        if g == 0:
            return 0.0
        return 100.0 - 100.0 / (1.0 + g/l)

    out[p] = value(avg_gain, avg_loss)
    for i in range(p+1, len(x)):
        j = i-1
        avg_gain = ((avg_gain*(p-1)) + gains[j]) / p
        avg_loss = ((avg_loss*(p-1)) + losses[j]) / p
        out[i] = value(avg_gain, avg_loss)
    return out


def true_range(high, low, close):
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise MarketCalculationError("OHLC lengths differ")
    out = []
    for i in range(len(c)):
        if h[i] < l[i]:
            raise MarketCalculationError("high is below low")
        if i == 0:
            out.append(h[i]-l[i])
        else:
            out.append(max(
                h[i]-l[i],
                abs(h[i]-c[i-1]),
                abs(l[i]-c[i-1])
            ))
    return out


def atr(high, low, close, period=14):
    tr = true_range(high, low, close)
    p = _period(period)
    out = [None] * len(tr)
    if len(tr) < p:
        return out
    current = sum(tr[:p]) / p
    out[p-1] = current
    for i in range(p, len(tr)):
        current = ((current*(p-1)) + tr[i]) / p
        out[i] = current
    return out


def macd(values, fast=12, slow=26, signal=9):
    if fast >= slow:
        raise MarketCalculationError("fast period must be smaller than slow")
    x = _series(values, "values")
    fast_line = ema(x, _period(fast))
    slow_line = ema(x, _period(slow))
    line = [
        None if a is None or b is None else a-b
        for a, b in zip(fast_line, slow_line)
    ]
    valid = [v for v in line if v is not None]
    signal_valid = ema(valid, _period(signal)) if valid else []
    signal_line = [None] * len(line)
    cursor = 0
    for i, value in enumerate(line):
        if value is not None:
            signal_line[i] = signal_valid[cursor]
            cursor += 1
    histogram = [
        None if a is None or b is None else a-b
        for a, b in zip(line, signal_line)
    ]
    return {"macd": line, "signal": signal_line, "histogram": histogram}


def bollinger_bands(values, period=20, deviations=2.0):
    x = _series(values, "values")
    p = _period(period)
    d = float(deviations)
    if not math.isfinite(d) or d <= 0:
        raise MarketCalculationError("deviations must be positive and finite")
    middle = [None] * len(x)
    upper = [None] * len(x)
    lower = [None] * len(x)
    for i in range(p-1, len(x)):
        window = x[i-p+1:i+1]
        mean = sum(window)/p
        variance = sum((v-mean)**2 for v in window)/p
        sd = math.sqrt(variance)
        middle[i] = mean
        upper[i] = mean+d*sd
        lower[i] = mean-d*sd
    return {"middle": middle, "upper": upper, "lower": lower}


def obv(close, volume):
    c = _series(close, "close")
    v = _series(volume, "volume")
    if len(c) != len(v):
        raise MarketCalculationError("close and volume lengths differ")
    if any(n < 0 for n in v):
        raise MarketCalculationError("volume cannot be negative")
    out = [0.0]
    for i in range(1, len(c)):
        out.append(
            out[-1]+v[i] if c[i] > c[i-1]
            else out[-1]-v[i] if c[i] < c[i-1]
            else out[-1]
        )
    return out


def calculate_indicator(name, inputs, parameters=None):
    parameters = parameters or {}
    key = str(name).strip().upper()
    if not isinstance(inputs, dict):
        raise MarketCalculationError("inputs must be a dictionary")

    if key in ("SMA", "SIMPLE_MOVING_AVERAGE"):
        result = sma(inputs["close"], parameters.get("period", 20))
    elif key in ("EMA", "EXPONENTIAL_MOVING_AVERAGE"):
        result = ema(inputs["close"], parameters.get("period", 20))
    elif key == "RSI":
        result = rsi(inputs["close"], parameters.get("period", 14))
    elif key == "ATR":
        result = atr(
            inputs["high"], inputs["low"], inputs["close"],
            parameters.get("period", 14)
        )
    elif key == "MACD":
        result = macd(
            inputs["close"],
            parameters.get("fast", 12),
            parameters.get("slow", 26),
            parameters.get("signal", 9)
        )
    elif key in ("BB", "BOLLINGER", "BOLLINGER_BANDS"):
        result = bollinger_bands(
            inputs["close"],
            parameters.get("period", 20),
            parameters.get("deviations", 2.0)
        )
    elif key == "OBV":
        result = obv(inputs["close"], inputs["volume"])
    else:
        raise MarketCalculationError("indicator is not implemented: " + key)

    return {
        "indicator": key,
        "parameters": dict(parameters),
        "result": result,
        "calculated_at": datetime.now(timezone.utc).isoformat(),
        "trading_signal": False,
    }


def load_instrument_ohlcv(database_path, instrument_id, limit=500):
    if not instrument_id:
        raise MarketCalculationError("instrument_id is required")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise MarketCalculationError("limit must be a positive integer")

    conn = sqlite3.connect(str(database_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT observed_at, payload_json, payload_hash
            FROM market_observations
            WHERE instrument_id = ?
              AND observation_type = 'daily_history'
            ORDER BY observed_at DESC
            LIMIT ?
            """,
            (str(instrument_id), limit)
        ).fetchall()
    finally:
        conn.close()

    parsed = []
    for row in rows:
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue

        def get(*keys):
            for key in keys:
                if payload.get(key) is not None:
                    return payload[key]
            return None

        date = get("date", "dEven", "datetime", "time") or row["observed_at"]
        close = get("pClosing", "close", "closing_price", "Close")
        high = get("priceMax", "high", "High")
        low = get("priceMin", "low", "Low")
        volume = get("qTotTran5J", "volume", "Volume")
        open_ = get("priceFirst", "open", "Open")

        if None in (close, high, low, volume, open_):
            continue
        parsed.append({
            "date": date,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "source_hash": row["payload_hash"],
        })

    parsed.reverse()
    return {
        "instrument_id": str(instrument_id),
        "records": parsed,
        "record_count": len(parsed),
        "source": "market_observations",
        "database": "central_sqlite",
    }


def calculate_for_instrument(database_path, instrument_id, indicator, parameters=None, limit=500):
    history = load_instrument_ohlcv(database_path, instrument_id, limit)
    records = history["records"]
    if not records:
        raise MarketCalculationError(
            "No complete daily OHLCV records available for instrument"
        )

    inputs = {
        key: [row[key] for row in records]
        for key in ("open", "high", "low", "close", "volume")
    }
    output = calculate_indicator(indicator, inputs, parameters)
    output["instrument_id"] = str(instrument_id)
    output["source_record_count"] = len(records)
    output["source_hash"] = hashlib.sha256(
        "".join(row["source_hash"] or "" for row in records).encode()
    ).hexdigest()
    output["source"] = "central_sqlite_market_observations"
    return output
