"""Horizon-aware chronological split wrappers for research datasets."""
from __future__ import annotations

from .evaluation.splits import chronological_holdout, walk_forward_splits


def horizon_purged_holdout(X, y, *, target_horizon_bars, test_fraction=0.2):
    if isinstance(target_horizon_bars, bool) or not isinstance(target_horizon_bars, int) or target_horizon_bars < 1:
        raise ValueError("target_horizon_bars must be a positive integer")
    result = chronological_holdout(
        X, y, test_fraction=test_fraction, gap=target_horizon_bars
    )
    result["target_horizon_bars"] = target_horizon_bars
    result["purge_policy"] = "gap_at_least_target_horizon"
    return result


def horizon_purged_walk_forward(
    n_samples, *, min_train_size, test_size, target_horizon_bars, step=None
):
    for name, value, minimum in (
        ("n_samples", n_samples, 1),
        ("min_train_size", min_train_size, 2),
        ("test_size", test_size, 1),
        ("target_horizon_bars", target_horizon_bars, 1),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")
    if step is not None and (
        isinstance(step, bool) or not isinstance(step, int) or step < 1
    ):
        raise ValueError("step must be a positive integer")
    folds = walk_forward_splits(
        n_samples, min_train_size=min_train_size, test_size=test_size,
        step=step, gap=target_horizon_bars,
    )
    if not folds:
        raise ValueError("no horizon-purged walk-forward folds fit the sample")
    for fold in folds:
        fold["target_horizon_bars"] = target_horizon_bars
        fold["purge_policy"] = "gap_at_least_target_horizon"
        if len(fold["gap_indices"]) < target_horizon_bars:
            raise RuntimeError("internal purge gap invariant failed")
    return {
        "method": "horizon_purged_expanding_walk_forward",
        "target_horizon_bars": target_horizon_bars,
        "folds": folds,
        "fold_count": len(folds),
        "leakage_guard": all(
            max(fold["train_indices"]) < min(fold["gap_indices"])
            and max(fold["gap_indices"]) < min(fold["test_indices"])
            for fold in folds
        ),
    }


__all__ = ["horizon_purged_holdout", "horizon_purged_walk_forward"]
