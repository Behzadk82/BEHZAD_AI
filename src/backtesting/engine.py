"""Long-only next-bar research backtest; no brokerage or exchange execution."""
from __future__ import annotations

import math
import hashlib
import json
from datetime import datetime, timezone

from .execution_model import estimate_research_cost


def _aware(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be timezone-aware ISO-8601")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{name} is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} timezone is required")
    return parsed.astimezone(timezone.utc)


def _finite(value, name, *, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be finite numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite numeric") from exc
    if not math.isfinite(number) or (positive and number <= 0):
        raise ValueError(f"{name} must be finite and {'positive' if positive else 'valid'}")
    return number


def _weights(value, universe):
    if not isinstance(value, dict) or set(value) != set(universe):
        raise ValueError("signal weights must exactly match the instrument universe")
    weights = {key: _finite(item, f"weight.{key}") for key, item in value.items()}
    if any(item < 0 for item in weights.values()):
        raise ValueError("short positions are disabled in this research backtest")
    if abs(sum(weights.values()) - 1.0) > 1e-8:
        raise ValueError("target weights must sum to 1")
    return weights


def run_research_backtest(
    bars, signals, *, initial_nav=1_000_000.0,
    fee_bps=0.0, slippage_bps=0.0, impact_bps=0.0,
    price_basis="raw", adjustment_method=None,
    adjustment_source_reference=None, periods_per_year=252,
):
    if not isinstance(bars, list) or not isinstance(signals, list):
        raise ValueError("bars and signals must be lists")
    if len(bars) < 3:
        raise ValueError("at least three synchronized bars are required")
    if price_basis not in {"raw", "adjusted"}:
        raise ValueError("price_basis must be raw or adjusted")
    if price_basis == "adjusted" and (
        not isinstance(adjustment_method, str) or not adjustment_method.strip()
        or not isinstance(adjustment_source_reference, str) or not adjustment_source_reference.strip()
    ):
        raise ValueError("adjusted prices require explicit adjustment method and source reference")
    nav0 = _finite(initial_nav, "initial_nav", positive=True)
    periods = _finite(periods_per_year, "periods_per_year", positive=True)

    instruments = set()
    time_map = {}
    seen = set()
    for index, bar in enumerate(bars):
        if not isinstance(bar, dict):
            raise ValueError(f"bars[{index}] must be a mapping")
        instrument = bar.get("instrument_id")
        if not isinstance(instrument, str) or not instrument.strip():
            raise ValueError(f"bars[{index}] stable instrument identity is required")
        if not isinstance(bar.get("source_id"), str) or not bar["source_id"].strip():
            raise ValueError(f"bars[{index}] source_id is required")
        if bar.get("price_basis") != price_basis:
            raise ValueError("all bars must use the declared price_basis")
        stamp = _aware(bar.get("timestamp"), f"bars[{index}].timestamp")
        key = (instrument, stamp)
        if key in seen:
            raise ValueError("duplicate instrument/timestamp bar")
        seen.add(key)
        instruments.add(instrument)
        opened = _finite(bar.get("open"), f"bars[{index}].open", positive=True)
        _finite(bar.get("close", opened), f"bars[{index}].close", positive=True)
        time_map.setdefault(stamp, {})[instrument] = opened
    universe = sorted(instruments)
    times = sorted(time_map)
    if len(times) < 3:
        raise ValueError("at least three unique bar timestamps are required")
    for stamp in times:
        if set(time_map[stamp]) != set(universe):
            raise ValueError("bar timestamps must have complete instrument coverage")

    if price_basis == "adjusted":
        for bar in bars:
            if bar.get("adjustment_method") != adjustment_method:
                raise ValueError("bar adjustment method does not match declared method")
            if bar.get("adjustment_source_reference") != adjustment_source_reference:
                raise ValueError("bar adjustment source does not match declared source")

    signal_map = {}
    for index, signal in enumerate(signals):
        if not isinstance(signal, dict):
            raise ValueError(f"signals[{index}] must be a mapping")
        signal_at = _aware(signal.get("signal_at"), f"signals[{index}].signal_at")
        if signal_at not in times:
            raise ValueError("signal_at must match an available market bar timestamp")
        if signal_at in times[-2:]:
            raise ValueError("signal has no complete next-bar return interval")
        if signal_at in signal_map:
            raise ValueError("duplicate signal timestamp")
        signal_map[signal_at] = _weights(signal.get("weights"), universe)

    nav = nav0
    current_weights = {instrument: 0.0 for instrument in universe}
    equity_curve = [{"timestamp": times[0].isoformat(), "nav": nav0}]
    returns, trades = [], []
    total_costs = 0.0
    for index in range(1, len(times) - 1):
        signal_time = times[index - 1]
        execution_time = times[index]
        target = signal_map.get(signal_time)
        if target is not None:
            turnover = sum(abs(target[name] - current_weights[name]) for name in universe)
            cost = estimate_research_cost(
                notional=nav, turnover=turnover,
                fee_bps=fee_bps, slippage_bps=slippage_bps,
                impact_bps=impact_bps,
            )
            nav -= cost["cost_amount"]
            total_costs += cost["cost_amount"]
            trades.append({
                "signal_at": signal_time.isoformat(),
                "executed_at": execution_time.isoformat(),
                "turnover": turnover,
                "cost": cost,
                "target_weights": dict(target),
                "simulation_only": True,
                "order_submitted": False,
            })
            current_weights = dict(target)
        period_return = 0.0
        for instrument in universe:
            start_price = time_map[execution_time][instrument]
            end_price = time_map[times[index + 1]][instrument]
            asset_return = end_price / start_price - 1.0
            period_return += current_weights[instrument] * asset_return
        if period_return <= -1:
            raise ValueError("portfolio return would reduce NAV to zero or below")
        previous_nav = nav
        nav *= 1.0 + period_return
        returns.append(nav / (equity_curve[-1]["nav"]) - 1.0)
        equity_curve.append({"timestamp": times[index + 1].isoformat(), "nav": nav})
        if not math.isfinite(nav) or nav <= 0:
            raise ValueError("simulated NAV became invalid")

    try:
        manifest = {
            "bars": bars,
            "signals": signals,
            "parameters": {
                "initial_nav": nav0, "fee_bps": fee_bps,
                "slippage_bps": slippage_bps, "impact_bps": impact_bps,
                "price_basis": price_basis,
                "adjustment_method": adjustment_method,
                "adjustment_source_reference": adjustment_source_reference,
                "periods_per_year": periods,
            },
        }
        manifest_json = json.dumps(
            manifest, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("backtest inputs must be finite JSON data") from exc
    input_manifest_hash = hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()
    source_ids = sorted({bar["source_id"] for bar in bars})
    total_return = nav / nav0 - 1.0
    peak = nav0
    max_drawdown = 0.0
    for item in equity_curve:
        peak = max(peak, item["nav"])
        if peak > 0:
            max_drawdown = max(max_drawdown, 1.0 - item["nav"] / peak)
    annualized_return = (nav / nav0) ** (periods / len(returns)) - 1.0 if returns else 0.0
    mean_return = sum(returns) / len(returns) if returns else 0.0
    variance = sum((item - mean_return) ** 2 for item in returns) / (len(returns) - 1) if len(returns) > 1 else 0.0
    annualized_volatility = math.sqrt(max(0.0, variance)) * math.sqrt(periods)
    return {
        "status": "COMPLETED_RESEARCH_SIMULATION",
        "instrument_universe": universe,
        "source_ids": source_ids,
        "input_manifest_hash": input_manifest_hash,
        "bar_count_per_instrument": len(times),
        "period_count": len(returns),
        "initial_nav": nav0,
        "final_nav": nav,
        "total_return": total_return,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "maximum_drawdown": max_drawdown,
        "total_transaction_costs": total_costs,
        "trade_count": len(trades),
        "equity_curve": equity_curve,
        "period_returns": returns,
        "trades": trades,
        "price_basis": price_basis,
        "periods_per_year": periods,
        "adjustment_method": adjustment_method if price_basis == "adjusted" else None,
        "execution_timing": "signal_on_bar_t_execute_at_next_bar_open",
        "lookahead_guard": True,
        "order_submission": False,
        "brokerage_connection": False,
    }


__all__ = ["run_research_backtest"]
