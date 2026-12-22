"""Lazy AutoML entry points. Search budgets and time limits must be explicit."""
from __future__ import annotations


def fit_flaml(X_train, y_train, *, task="regression", time_budget=60, **kwargs):
    if time_budget<1: raise ValueError("time_budget must be positive")
    from flaml import AutoML
    model=AutoML(); model.fit(X_train=X_train,y_train=y_train,task=task,time_budget=time_budget,**kwargs)
    return model


def fit_autogluon(train_data, *, label, time_limit=60, problem_type=None, **kwargs):
    if time_limit<1: raise ValueError("time_limit must be positive")
    from autogluon.tabular import TabularPredictor
    predictor=TabularPredictor(label=label,problem_type=problem_type,**kwargs)
    return predictor.fit(train_data=train_data,time_limit=time_limit)
