"""Model lifecycle helpers. No database, file, network, or project-core coupling."""
from __future__ import annotations
import hashlib
import json
from .evaluation.splits import chronological_holdout, walk_forward_splits, purged_time_splits
from .evaluation.metrics import regression_metrics, classification_metrics


def fit_optional_estimator(estimator, X_train, y_train, X_test, *, task="regression"):
    if task not in {"regression","classification"}: raise ValueError("invalid task")
    if not hasattr(estimator,"fit") or not hasattr(estimator,"predict"): raise TypeError("estimator must implement fit and predict")
    if len(X_train)!=len(y_train) or not X_train or not X_test: raise ValueError("invalid training/test arrays")
    estimator.fit(X_train,y_train); predictions=estimator.predict(X_test)
    result={"predictions":list(predictions),"estimator_class":estimator.__class__.__name__,"train_count":len(X_train),
            "test_count":len(X_test),"task":task,"fit_status":"completed","feature_preprocessing":"caller_managed_explicitly"}
    if task=="classification" and hasattr(estimator,"predict_proba"): result["probabilities"]=estimator.predict_proba(X_test).tolist()
    return result


def dataset_fingerprint(X, y):
    payload=json.dumps({"X":X,"y":y},sort_keys=True,separators=(",",":"),default=str).encode()
    return hashlib.sha256(payload).hexdigest()


def model_card(*, model_name, model_version, task, feature_names, parameters, dataset_hash,
               code_version=None, random_seed=None, environment=None, limitations=None):
    if not model_name or not model_version or not task or not dataset_hash: raise ValueError("model identity, task and dataset hash are required")
    return {"model_name":model_name,"model_version":model_version,"task":task,"feature_names":list(feature_names),
            "parameters":dict(parameters),"dataset_hash":dataset_hash,"code_version":code_version,
            "random_seed":random_seed,"environment":dict(environment or {}),"limitations":list(limitations or []),
            "preprocessing_policy":"fit transformations on training partition only; no implicit imputation",
            "evaluation_policy":"chronological or purged time split for market time series"}

__all__=["chronological_holdout","walk_forward_splits","purged_time_splits","fit_optional_estimator",
         "regression_metrics","classification_metrics","dataset_fingerprint","model_card"]
