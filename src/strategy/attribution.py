"""Strategy/model attribution using next-bar-held weights and supplied asset returns."""
from __future__ import annotations

import math
from datetime import datetime, timezone


def attribute_strategy_returns(weight_snapshots, period_returns, *, lineage=None):
    if not isinstance(weight_snapshots, list) or not isinstance(period_returns, list):
        raise ValueError("weight_snapshots and period_returns must be lists")
    if lineage is not None and not isinstance(lineage, dict):
        raise ValueError("lineage must be a mapping")
    lineage = lineage or {}
    normalized_snapshots = []
    for item in weight_snapshots:
        if not isinstance(item, dict) or not isinstance(item.get("signal_at"), str):
            raise ValueError("each weight snapshot requires a signal_at timestamp")
        stamp = datetime.fromisoformat(item["signal_at"].replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("weight snapshot signal_at timezone is required")
        weights = item.get("weights")
        if not isinstance(weights, dict) or not weights:
            raise ValueError("weight snapshot weights are required")
        values = list(weights.values())
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0 for value in values):
            raise ValueError("snapshot weights must be finite and non-negative")
        if abs(sum(values) - 1.0) > 1e-8:
            raise ValueError("snapshot weights must sum to 1")
        normalized_snapshots.append(({**item, "signal_at": stamp.astimezone(timezone.utc).isoformat()}, stamp))
    normalized_snapshots.sort(key=lambda pair: pair[1])
    snapshots = [item for item, _ in normalized_snapshots]
    if any(normalized_snapshots[i][1] == normalized_snapshots[i - 1][1] for i in range(1, len(normalized_snapshots))):
        raise ValueError("duplicate strategy snapshot timestamps")
    total_by_strategy, total_by_model, periods = {}, {}, []
    previous_period_time = None
    for period in period_returns:
        if not isinstance(period, dict):
            raise ValueError("period return entries must be mappings")
        stamp = period.get("timestamp")
        if not isinstance(stamp, str):
            raise ValueError("period timestamp is required")
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if when.tzinfo is None or when.utcoffset() is None:
            raise ValueError("period timestamp timezone is required")
        when = when.astimezone(timezone.utc)
        if previous_period_time is not None and when <= previous_period_time:
            raise ValueError("period return timestamps must be strictly chronological")
        previous_period_time = when
        eligible = [
            item for item, stamp in normalized_snapshots if stamp < when
        ]
        if not eligible:
            periods.append({"timestamp": stamp, "status": "NO_PRIOR_SIGNAL", "contribution": 0.0})
            continue
        selected = eligible[-1]
        weights = selected["weights"]
        asset_returns = period.get("asset_returns")
        if not isinstance(asset_returns, dict) or set(asset_returns) != set(weights):
            raise ValueError("period asset returns must exactly match target weight universe")
        contributions = {}
        for asset, weight in weights.items():
            value = asset_returns[asset]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"asset return for {asset} must be finite numeric")
            contributions[asset] = float(weight) * float(value)
        period_total = sum(contributions.values())
        for asset, contribution in contributions.items():
            meta = selected.get("strategy_lineage", {}).get(asset) or lineage.get(asset, {})
            strategy_id = meta.get("strategy_id", "unattributed")
            model_id = meta.get("model_id", "unattributed")
            total_by_strategy[strategy_id] = total_by_strategy.get(strategy_id, 0.0) + contribution
            total_by_model[model_id] = total_by_model.get(model_id, 0.0) + contribution
        periods.append({
            "timestamp": stamp,
            "signal_at": selected["signal_at"],
            "contributions": contributions,
            "portfolio_return": period_total,
        })
    return {
        "periods": periods,
        "strategy_contributions": total_by_strategy,
        "model_contributions": total_by_model,
        "attribution_scope": "next_bar_held_weights",
        "order_submission": False,
    }


__all__ = ["attribute_strategy_returns"]
