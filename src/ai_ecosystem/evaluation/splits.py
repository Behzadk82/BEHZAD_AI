"""Leakage-conscious chronological evaluation splits for ordered observations."""
from __future__ import annotations


def chronological_holdout(X, y, test_fraction=0.2, *, gap=0):
    """Split ordered observations without shuffling; optionally purge rows at the boundary."""
    if len(X)!=len(y) or len(X)<5 or not 0<test_fraction<0.5:
        raise ValueError("X/y must match, contain >=5 rows, and test_fraction must be in (0,0.5)")
    if isinstance(gap, bool) or not isinstance(gap, int) or gap < 0:
        raise ValueError("gap must be a non-negative integer")
    train_end=max(2,min(len(X)-1,int(len(X)*(1-test_fraction))))
    test_start=train_end+gap
    if test_start>=len(X):
        raise ValueError("gap leaves no test observations")
    train_indices=list(range(train_end))
    gap_indices=list(range(train_end,test_start))
    test_indices=list(range(test_start,len(X)))
    return {
        "X_train":list(X[:train_end]),
        "X_test":list(X[test_start:]),
        "y_train":list(y[:train_end]),
        "y_test":list(y[test_start:]),
        "train_indices":train_indices,
        "gap_indices":gap_indices,
        "test_indices":test_indices,
        "split":"chronological_no_shuffle",
        "gap":gap,
        "leakage_guard":max(train_indices)<min(test_indices),
    }


def walk_forward_splits(n_samples: int, *, min_train_size: int, test_size: int, step: int | None=None, gap: int=0):
    if n_samples<1 or min_train_size<2 or test_size<1 or gap<0:
        raise ValueError("invalid walk-forward dimensions")
    step=test_size if step is None else step
    if step<1: raise ValueError("step must be positive")
    out=[]; train_end=min_train_size
    while train_end+gap+test_size <= n_samples:
        test_start=train_end+gap; test_end=test_start+test_size
        out.append({"train_indices":list(range(train_end)),"test_indices":list(range(test_start,test_end)),
                    "gap_indices":list(range(train_end,test_start)),"split":"expanding_walk_forward"})
        train_end += step
    return out


def purged_time_splits(n_samples: int, *, n_splits=5, embargo=0):
    if n_samples<3 or n_splits<2 or n_splits>=n_samples or embargo<0:
        raise ValueError("invalid purged split dimensions")
    fold=max(1,n_samples//(n_splits+1)); out=[]
    for i in range(1,n_splits+1):
        train_end=min(n_samples, i*fold)
        test_start=min(n_samples, train_end+embargo)
        test_end=min(n_samples, test_start+fold)
        if train_end and test_start<test_end:
            out.append({"train_indices":list(range(train_end)),"test_indices":list(range(test_start,test_end)),
                        "embargo":embargo,"split":"purged_expanding_time"})
    return out
