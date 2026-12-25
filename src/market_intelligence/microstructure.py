"""Market microstructure tools. Inputs must be real data."""

from collections import defaultdict
from math import isfinite


def _finite_number(value, name="value"):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _positive(x, name="value"):
    number = _finite_number(x, name)
    if number <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return number


def _book_side(levels):
    result = []
    for level in levels:
        price = _finite_number(level[0], "book price")
        size = _finite_number(level[1], "book size")
        if price <= 0 or size < 0:
            raise ValueError("invalid order book level")
        result.append((price, size))
    return result


def validate_order_book(bids, asks):
    b, a = _book_side(bids), _book_side(asks)

    if not b or not a:
        raise ValueError("both sides are required")

    if any(b[i][0] <= b[i+1][0] for i in range(len(b)-1)):
        raise ValueError("bids must be sorted descending")

    if any(a[i][0] >= a[i+1][0] for i in range(len(a)-1)):
        raise ValueError("asks must be sorted ascending")

    if b[0][0] >= a[0][0]:
        raise ValueError("crossed or locked order book")

    return {"bids": b, "asks": a, "valid": True}


def best_bid_ask(bids, asks):
    book = validate_order_book(bids, asks)
    return {
        "bid": book["bids"][0][0],
        "ask": book["asks"][0][0]
    }


def bid_ask_spread(bids, asks, relative=False):
    q = best_bid_ask(bids, asks)
    spread = q["ask"] - q["bid"]
    mid = (q["ask"] + q["bid"]) / 2
    return spread / mid if relative else spread


def midpoint_price(bids, asks):
    q = best_bid_ask(bids, asks)
    return (q["ask"] + q["bid"]) / 2


def microprice(bids, asks):
    book = validate_order_book(bids, asks)
    bp, bs = book["bids"][0]
    ap, ass = book["asks"][0]
    total = bs + ass

    if total == 0:
        return None

    return (ap * bs + bp * ass) / total


def depth_by_side(levels, levels_count=None):
    side = _book_side(levels)

    if levels_count is not None:
        if isinstance(levels_count, bool) or not isinstance(levels_count, int) or levels_count < 1:
            raise ValueError("levels_count must be a positive integer")
        side = side[:levels_count]

    return sum(size for _, size in side)


def order_book_imbalance(bids, asks, levels_count=None):
    book = validate_order_book(bids, asks)
    bd = depth_by_side(book["bids"], levels_count)
    ad = depth_by_side(book["asks"], levels_count)
    total = bd + ad

    return None if total == 0 else (bd - ad) / total


def weighted_depth(levels, reference_price, side="bid"):
    ref = _positive(reference_price, "reference_price")

    if side not in ("bid", "ask"):
        raise ValueError("side must be bid or ask")

    values = _book_side(levels)

    return sum(
        size / (1 + abs(price-ref)/ref)
        for price, size in values
    )


def trade_imbalance(trades):
    buy = sell = unknown = 0.0

    for trade in trades:
        qty = _finite_number(trade["quantity"], "trade quantity")
        if qty < 0:
            raise ValueError("invalid trade quantity")

        side = str(trade.get("side", "unknown")).lower()

        if side in ("buy", "b", "buyer_initiated"):
            buy += qty
        elif side in ("sell", "s", "seller_initiated"):
            sell += qty
        else:
            unknown += qty

    total = buy + sell

    return {
        "buy_volume": buy,
        "sell_volume": sell,
        "unknown_volume": unknown,
        "imbalance": None if total == 0 else (buy-sell)/total
    }


def volume_imbalance(buy_volume, sell_volume):
    b, s = _finite_number(buy_volume, "buy_volume"), _finite_number(sell_volume, "sell_volume")

    if min(b, s) < 0:
        raise ValueError("invalid volumes")

    total = b + s
    return None if total == 0 else (b-s)/total


def vwap(trades):
    numerator = denominator = 0.0

    for trade in trades:
        p = _positive(trade["price"], "price")
        q = _finite_number(trade["quantity"], "trade quantity")
        if q < 0:
            raise ValueError("invalid quantity")

        numerator += p*q
        denominator += q

    return None if denominator == 0 else numerator/denominator


def twap(observations):
    if not observations:
        raise ValueError("observations required")

    prices = [
        _positive(x["price"], "price")
        for x in observations
    ]

    return sum(prices)/len(prices)


def execution_shortfall(
    reference_price, execution_prices, quantities, side="buy"
):
    ref = _positive(reference_price, "reference_price")

    if len(execution_prices) != len(quantities) or not execution_prices:
        raise ValueError("matching non-empty arrays required")

    if side not in ("buy", "sell"):
        raise ValueError("side must be buy or sell")

    qs = [_finite_number(q, "execution quantity") for q in quantities]

    if any(q < 0 for q in qs):
        raise ValueError("invalid quantities")

    total = sum(qs)

    if total <= 0:
        raise ValueError("positive total quantity required")

    avg = sum(
        _positive(p, "execution_price") * q
        for p, q in zip(execution_prices, qs)
    ) / total

    cost = avg-ref if side == "buy" else ref-avg

    return {
        "average_execution_price": avg,
        "shortfall": cost,
        "shortfall_bps": cost/ref*10000
    }


def slippage(reference_price, execution_price, side="buy"):
    ref = _positive(reference_price)
    exe = _positive(execution_price)

    if side not in ("buy", "sell"):
        raise ValueError("side must be buy or sell")

    delta = exe-ref if side == "buy" else ref-exe

    return {
        "absolute": delta,
        "bps": delta/ref*10000
    }


def participation_rate(order_quantity, market_volume):
    q, v = _finite_number(order_quantity, "order_quantity"), _finite_number(market_volume, "market_volume")

    if q < 0 or v <= 0:
        raise ValueError("invalid quantity or market volume")

    return q/v


def market_impact(reference_price, execution_price, side="buy"):
    return slippage(reference_price, execution_price, side)


def volume_profile(trades, bin_size):
    size = _positive(bin_size, "bin_size")
    profile = defaultdict(float)

    for trade in trades:
        price = _positive(trade["price"])
        qty = _finite_number(trade["quantity"], "trade quantity")
        if qty < 0:
            raise ValueError("invalid quantity")

        bucket = int(price/size)
        profile[bucket*size] += qty

    return dict(sorted(profile.items()))


def point_of_control(profile):
    if not profile:
        return None

    return max(profile.items(), key=lambda x: x[1])[0]


def market_profile(observations, bin_size):
    profile = volume_profile(observations, bin_size)

    return {
        "profile": profile,
        "point_of_control": point_of_control(profile),
        "total_volume": sum(profile.values())
    }


def auction_imbalance(buy_quantity, sell_quantity):
    return volume_imbalance(buy_quantity, sell_quantity)


def liquidity_summary(bids, asks, levels=5):
    book = validate_order_book(bids, asks)
    q = best_bid_ask(book["bids"], book["asks"])

    return {
        "best_bid": q["bid"],
        "best_ask": q["ask"],
        "spread": q["ask"]-q["bid"],
        "relative_spread": bid_ask_spread(bids, asks, True),
        "midpoint": midpoint_price(bids, asks),
        "microprice": microprice(bids, asks),
        "bid_depth": depth_by_side(book["bids"], levels),
        "ask_depth": depth_by_side(book["asks"], levels),
        "imbalance": order_book_imbalance(bids, asks, levels)
    }


def hidden_liquidity_status(has_order_level_feed):
    return {
        "available": bool(has_order_level_feed),
        "result": None,
        "reason": (
            "Requires suitable order-level feed. "
            "Cannot be inferred reliably from daily OHLCV data."
        )
    }

# BEHZAD_PHASE_10_MICROSTRUCTURE_EXTENSIONS

def order_flow_summary(trades):
    buy = sell = unknown = 0.0
    count = 0
    for trade in trades:
        quantity = _finite_number(trade["quantity"], "trade quantity")
        price = _positive(trade["price"], "trade price")
        if quantity < 0:
            raise ValueError("invalid trade quantity")
        side = str(trade.get("side", "unknown")).lower()
        if side in ("buy", "b", "buyer_initiated"):
            buy += quantity
        elif side in ("sell", "s", "seller_initiated"):
            sell += quantity
        else:
            unknown += quantity
        count += 1

    classified = buy + sell
    total = classified + unknown
    return {
        "buy_quantity": buy,
        "sell_quantity": sell,
        "unknown_quantity": unknown,
        "total_quantity": total,
        "classified_quantity": classified,
        "imbalance": None if classified == 0 else (buy - sell) / classified,
        "classification_coverage": None if total == 0 else classified / total,
        "trade_count": count,
        "source_requirement": "timestamped trade records with aggressor side",
    }


def book_pressure_by_level(bids, asks, level_groups=(1, 3, 5, 10)):
    book = validate_order_book(bids, asks)
    result = {}
    for count in level_groups:
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("level groups must be positive integers")
        bid_depth = depth_by_side(book["bids"], count)
        ask_depth = depth_by_side(book["asks"], count)
        total = bid_depth + ask_depth
        result[str(count)] = {
            "bid_depth": bid_depth,
            "ask_depth": ask_depth,
            "imbalance": None if total == 0 else (bid_depth - ask_depth) / total,
        }
    return result


def order_book_quality(bids, asks):
    book = validate_order_book(bids, asks)
    best = best_bid_ask(book["bids"], book["asks"])
    bid_depth = sum(size for _, size in book["bids"])
    ask_depth = sum(size for _, size in book["asks"])
    mid = (best["bid"] + best["ask"]) / 2
    return {
        "valid": True,
        "best_bid": best["bid"],
        "best_ask": best["ask"],
        "spread": best["ask"] - best["bid"],
        "relative_spread": (best["ask"] - best["bid"]) / mid,
        "bid_levels": len(book["bids"]),
        "ask_levels": len(book["asks"]),
        "bid_depth": bid_depth,
        "ask_depth": ask_depth,
        "depth_imbalance": (
            None if bid_depth + ask_depth == 0
            else (bid_depth - ask_depth) / (bid_depth + ask_depth)
        ),
        "feed_timestamp_validation": "must be performed by the data adapter",
    }


def liquidity_feature_availability(
    has_order_book, has_timestamped_trades, has_order_level_feed
):
    return {
        "order_book_metrics": bool(has_order_book),
        "trade_flow_metrics": bool(has_timestamped_trades),
        "order_level_metrics": bool(has_order_level_feed),
        "hidden_liquidity": {
            "available": False,
            "value": None,
            "reason": (
                "Requires suitable order-level event history and a validated "
                "detection method; ordinary OHLCV is insufficient."
            ),
        },
    }


def iceberg_detection_status(has_order_level_feed, has_order_event_history=False):
    available = bool(has_order_level_feed and has_order_event_history)
    return {
        "available": available,
        "result": None,
        "reason": (
            "Order-level event history is required. Availability of a feed "
            "does not by itself establish iceberg orders."
        ),
        "automated_detection_implemented": False,
    }


def execution_quality_report(
    reference_price, execution_prices, quantities,
    side="buy", market_volume=None
):
    result = execution_shortfall(
        reference_price, execution_prices, quantities, side
    )
    total_quantity = sum(_finite_number(q, "execution quantity") for q in quantities)
    result["executed_quantity"] = total_quantity
    result["participation_rate"] = (
        participation_rate(total_quantity, market_volume)
        if market_volume is not None else None
    )
    result["market_volume_provided"] = market_volume is not None
    return result

# Duration-weighted TWAP. The legacy `twap` above remains an explicitly
# unweighted arithmetic mean for backwards compatibility.
def time_weighted_twap(observations, window_start, window_end):
    from datetime import datetime

    def parse(value, field):
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, str):
            try:
                dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"invalid {field}") from exc
        else:
            raise ValueError(f"{field} must be an ISO timestamp")
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError(f"{field} must include a timezone")
        return dt

    start = parse(window_start, "window_start")
    end = parse(window_end, "window_end")
    if end <= start:
        raise ValueError("window_end must be after window_start")
    if not observations:
        raise ValueError("observations required")

    points = []
    for item in observations:
        if "timestamp" not in item or "price" not in item:
            raise ValueError("each observation requires timestamp and price")
        points.append((parse(item["timestamp"], "timestamp"), _positive(item["price"], "price")))
    points.sort(key=lambda x: x[0])
    if any(points[i][0] == points[i + 1][0] for i in range(len(points) - 1)):
        raise ValueError("duplicate observation timestamps")
    if points[0][0] > start:
        raise ValueError("an observation at or before window_start is required")

    weighted = 0.0
    covered = 0.0
    for index, (stamp, price) in enumerate(points):
        next_stamp = points[index + 1][0] if index + 1 < len(points) else end
        left = max(stamp, start)
        right = min(next_stamp, end)
        seconds = max(0.0, (right - left).total_seconds())
        weighted += price * seconds
        covered += seconds
    duration = (end - start).total_seconds()
    if abs(covered - duration) > 1e-6:
        raise ValueError("observations do not cover the complete TWAP window")
    return {
        "twap": weighted / duration,
        "duration_seconds": duration,
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "method": "piecewise_constant_duration_weighted",
    }
