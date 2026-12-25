"""Strategy/model attribution using next-bar-held weights and supplied asset returns."""
from __future__ import annotations

import math
from datetime import datetime


def attribute_strategy_returns(weight_snapshots, period_returns, *, lineage=None):
    if not isinstance(weight_snapshots, list) or not isinstance(period_returns, list):
        raise ValueError("weight_snapshots and period_returns must be lists")
    lineage = lineage or {}
    snapshots = sorted(weight_snapshots, key=lambda item: item["signal_at"])
    total_by_strategy, total_by_model, periods = {}, {}, []
    for period in period_returns:
        if not isinstance(period, dict):
            raise ValueError("period return entries must be mappings")
        stamp = period.get("timestamp")
        if not isinstance(stamp, str):
            raise ValueError("period timestamp is required")
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if when.tzinfo is None or when.utcoffset() is None:
            raise ValueError("period timestamp timezone is required")
        eligible = [
            item for item in snapshots
            if datetime.fromisoformat(item["signal_at"].replace("Z", "+00:00")) < when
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
            meta = selected.get("strategy_lineage", {}).get(asset, {})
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
