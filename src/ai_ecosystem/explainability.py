"""Global model-based feature importance summaries; not causal explanations."""
from __future__ import annotations

import math

from .features.selection import model_feature_importance


def summarize_feature_importance(estimator, feature_names, *, top_n=20):
    if isinstance(top_n, bool) or not isinstance(top_n, int) or top_n < 1:
        raise ValueError("top_n must be a positive integer")
    try:
        items = model_feature_importance(estimator, feature_names)
    except TypeError:
        return {
            "status": "unavailable",
            "method": None,
            "features": [],
            "interpretation": "Estimator exposes no supported global importance or coefficient attribute.",
        }
    values = [item["importance"] for item in items]
    total = sum(values)
    if not math.isfinite(total):
        raise ValueError("total feature importance is non-finite")
    enriched = []
    for item in items:
        normalized = item["importance"] / total if total > 0 else None
        enriched.append({
            **item,
            "normalized_importance": normalized,
        })
    weights = [item["normalized_importance"] for item in enriched
               if item["normalized_importance"] is not None]
    return {
        "status": "available" if items else "unavailable",
        "method": (
            "estimator_feature_importances"
            if getattr(estimator, "feature_importances_", None) is not None
            else "mean_absolute_coefficient"
        ),
        "features": enriched[:top_n],
        "feature_count": len(enriched),
        "importance_sum": total,
        "concentration_hhi": sum(weight * weight for weight in weights) if weights else None,
        "interpretation": (
            "Global model-based importance only; not causal attribution or a guarantee of future performance."
        ),
    }


__all__ = ["summarize_feature_importance"]
