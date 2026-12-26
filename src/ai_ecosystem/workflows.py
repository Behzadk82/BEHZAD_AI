"""In-memory training/evaluation workflows. No database or market-source dependency."""
from __future__ import annotations
from .modeling import fit_optional_estimator, model_card, dataset_fingerprint
from .evaluation.splits import chronological_holdout, walk_forward_splits
from .evaluation.metrics import regression_metrics, classification_metrics


def train_chronological(estimator, X, y, *, task="regression", test_fraction=0.2,
                        model_name="unnamed", model_version="0.1.0", feature_names=None,
                        parameters=None, code_version=None, random_seed=None, environment=None,
                        limitations=None, gap=0):
    split=chronological_holdout(X,y,test_fraction,gap=gap)
    fit=fit_optional_estimator(estimator,split["X_train"],split["y_train"],split["X_test"],task=task)
    metrics=(regression_metrics(split["y_test"],fit["predictions"]) if task=="regression"
             else classification_metrics(split["y_test"],fit["predictions"]))
    card=model_card(model_name=model_name,model_version=model_version,task=task,
        feature_names=feature_names or [f"feature_{i}" for i in range(len(X[0]))],
        parameters=parameters or {},dataset_hash=dataset_fingerprint(X,y),code_version=code_version,
        random_seed=random_seed,environment=environment,limitations=limitations)
    return {"model_card":card,"split":{k:split[k] for k in ("split","train_indices","gap_indices","test_indices","gap","leakage_guard")},
            "metrics":metrics,"predictions":fit["predictions"],"estimator":estimator}


def walk_forward_evaluate(estimator_factory, X, y, *, task="regression", min_train_size=100,
                          test_size=20, step=None, gap=0):
    if len(X)!=len(y): raise ValueError("X/y length mismatch")
    folds=walk_forward_splits(len(X),min_train_size=min_train_size,test_size=test_size,step=step,gap=gap)
    if not folds: raise ValueError("no walk-forward folds fit the supplied sample and split sizes")
    results=[]
    for fold_no,fold in enumerate(folds,1):
        train=fold["train_indices"]; test=fold["test_indices"]
        model=estimator_factory()
        fit=fit_optional_estimator(model,[X[i] for i in train],[y[i] for i in train],[X[i] for i in test],task=task)
        metrics=(regression_metrics([y[i] for i in test],fit["predictions"]) if task=="regression"
                 else classification_metrics([y[i] for i in test],fit["predictions"]))
        results.append({"fold":fold_no,"train_count":len(train),"test_count":len(test),"metrics":metrics})
    return {"method":"expanding_walk_forward","folds":results,"fold_count":len(results),
            "aggregation":"per_fold_only_no_implicit_average"}



def aggregate_walk_forward_metrics(result, *, metrics=None):
    """Aggregate already-computed folds while preserving fold dispersion."""
    import math
    if not isinstance(result, dict) or result.get("method") != "expanding_walk_forward":
        raise ValueError("result must be an expanding_walk_forward evaluation")
    folds = result.get("folds")
    if not isinstance(folds, list) or not folds:
        raise ValueError("walk-forward result must contain folds")
    names = list(metrics or sorted(set.intersection(*[
        set((fold.get("metrics") or {}).keys()) for fold in folds
    ])))
    if not names:
        raise ValueError("no common metrics available across folds")
    summary = {}
    for name in names:
        values = []
        for fold in folds:
            value = (fold.get("metrics") or {}).get(name)
            if value is None:
                continue
            if isinstance(value, bool):
                raise ValueError(f"metric {name} contains a boolean")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"metric {name} must be numeric") from exc
            if not math.isfinite(number):
                raise ValueError(f"metric {name} must be finite")
            values.append(number)
        if len(values) != len(folds):
            raise ValueError(f"metric {name} must be present in every fold")
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        summary[name] = {
            "mean": mean, "population_std": math.sqrt(variance),
            "minimum": min(values), "maximum": max(values),
            "fold_values": values,
        }
    return {
        "method": result["method"], "fold_count": len(folds),
        "metrics": summary, "aggregation": "descriptive_fold_mean_and_dispersion",
        "promotion_decision": "not_decided_by_aggregate",
    }
