"""End-to-end research training from canonical OHLCV bars.

This workflow is local/in-memory only. It never submits orders, connects to a
brokerage account, mutates the operational database, or promotes a model.
"""
from __future__ import annotations

from .datasets import build_forward_return_dataset
from .workflows import train_chronological


def train_forward_return_research(
    estimator,
    bars,
    *,
    horizon=1,
    windows=(5, 20),
    test_fraction=0.2,
    gap=0,
    model_name="behzad-ai-research-baseline",
    model_version="0.1.0",
    parameters=None,
    random_seed=None,
    code_version=None,
    environment=None,
    limitations=None,
):
    if isinstance(gap, bool) or not isinstance(gap, int) or gap < 0:
        raise ValueError("gap must be a non-negative integer")
    if limitations is not None and (
        not isinstance(limitations, (list, tuple))
        or any(not isinstance(item, str) or not item.strip() for item in limitations)
    ):
        raise ValueError("limitations must be a sequence of non-empty strings")
    dataset = build_forward_return_dataset(bars, horizon=horizon, windows=windows)
    effective_gap = max(gap, horizon)
    result = train_chronological(
        estimator,
        dataset["X"],
        dataset["y"],
        task="regression",
        test_fraction=test_fraction,
        model_name=model_name,
        model_version=model_version,
        feature_names=dataset["feature_names"],
        parameters=parameters or {},
        random_seed=random_seed,
        code_version=code_version,
        environment=environment,
        limitations=list(limitations or []) + [
            "Research-only chronological holdout; no real order execution.",
            "Source and price adjustment semantics must be independently accepted.",
        ],
        gap=effective_gap,
    )
    split = result["split"]
    if not split["leakage_guard"] or len(split["gap_indices"]) < horizon:
        raise RuntimeError("temporal purge does not cover the target horizon")
    return {
        "status": "evaluated_on_chronological_holdout",
        "evaluation_scope": "out_of_sample_chronological_holdout",
        "task": "forward_return_regression",
        "model_card": result["model_card"],
        "metrics": result["metrics"],
        "predictions": result["predictions"],
        "split": split,
        "dataset": {
            "dataset_hash": dataset["dataset_hash"],
            "sample_count": dataset["sample_count"],
            "instrument_id": dataset["instrument_id"],
            "price_basis": dataset["price_basis"],
            "source_ids": dataset["source_ids"],
            "feature_names": dataset["feature_names"],
            "target_horizon_bars": horizon,
            "feature_time_range": {
                "first": dataset["feature_times"][0],
                "last": dataset["feature_times"][-1],
            },
            "target_time_range": {
                "first": dataset["target_times"][0],
                "last": dataset["target_times"][-1],
            },
            "target_definition": dataset["target_definition"],
            "causal_features": dataset["causal_features"],
            "future_data_in_features": dataset["future_data_in_features"],
        },
        "acceptance": {
            "leakage_guard": True,
            "purge_gap": effective_gap,
            "minimum_purge_gap": horizon,
            "real_market_source_accepted": False,
            "model_promotion": "not_performed",
            "order_execution": "not_supported",
        },
    }


__all__ = ["train_forward_return_research"]
