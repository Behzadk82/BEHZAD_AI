"""Lazy adapters for classical ML estimators; no heavyweight import at module load."""
from __future__ import annotations

_ALIASES = {
    "decision_tree": "decision_tree", "random_forest": "random_forest",
    "gradient_boosting": "gradient_boosting", "xgboost": "xgboost",
    "lightgbm": "lightgbm", "catboost": "catboost", "svm": "svm", "knn": "knn",
}


def available_estimators() -> dict[str, bool]:
    import importlib.util
    return {name: importlib.util.find_spec(mod) is not None for name, mod in {
        "scikit_learn": "sklearn", "xgboost": "xgboost", "lightgbm": "lightgbm", "catboost": "catboost"
    }.items()}


def create_estimator(kind: str, *, task: str = "regression", params: dict | None = None):
    """Create an estimator. task is regression or classification; imports are lazy."""
    if task not in {"regression", "classification"}:
        raise ValueError("task must be regression or classification")
    if kind not in _ALIASES:
        raise ValueError(f"unsupported estimator: {kind}")
    p = dict(params or {})
    if kind in {"decision_tree", "random_forest", "gradient_boosting", "svm", "knn"}:
        from sklearn import tree, ensemble, svm, neighbors
        cls = {
            ("decision_tree", "regression"): tree.DecisionTreeRegressor,
            ("decision_tree", "classification"): tree.DecisionTreeClassifier,
            ("random_forest", "regression"): ensemble.RandomForestRegressor,
            ("random_forest", "classification"): ensemble.RandomForestClassifier,
            ("gradient_boosting", "regression"): ensemble.HistGradientBoostingRegressor,
            ("gradient_boosting", "classification"): ensemble.HistGradientBoostingClassifier,
            ("svm", "regression"): svm.SVR,
            ("svm", "classification"): svm.SVC,
            ("knn", "regression"): neighbors.KNeighborsRegressor,
            ("knn", "classification"): neighbors.KNeighborsClassifier,
        }[(kind, task)]
        if kind == "svm" and task == "classification": p.setdefault("probability", True)
        return cls(**p)
    if kind == "xgboost":
        from xgboost import XGBRegressor, XGBClassifier
        return (XGBRegressor if task == "regression" else XGBClassifier)(**p)
    if kind == "lightgbm":
        from lightgbm import LGBMRegressor, LGBMClassifier
        return (LGBMRegressor if task == "regression" else LGBMClassifier)(**p)
    if kind == "catboost":
        from catboost import CatBoostRegressor, CatBoostClassifier
        p.setdefault("verbose", False)
        return (CatBoostRegressor if task == "regression" else CatBoostClassifier)(**p)
    raise AssertionError("unreachable")
