"""Optional estimator adapters with strict chronological split semantics."""
from __future__ import annotations

def chronological_holdout(X, y, test_fraction=0.2):
    if len(X)!=len(y) or len(X)<5 or not 0<test_fraction<0.5:
        raise ValueError("X/y must match, contain >=5 rows, and test_fraction must be in (0,0.5)")
    cut=int(len(X)*(1-test_fraction))
    cut=max(2,min(len(X)-1,cut))
    return {"X_train":list(X[:cut]),"X_test":list(X[cut:]),"y_train":list(y[:cut]),"y_test":list(y[cut:]),
            "train_indices":list(range(cut)),"test_indices":list(range(cut,len(X))),
            "split":"chronological_no_shuffle","leakage_guard":max(range(cut))<min(range(cut,len(X)))}

def fit_optional_estimator(estimator, X_train, y_train, X_test, *, task="regression"):
    """Fit an sklearn-compatible estimator; no implicit scaling/imputation or target leakage."""
    if not hasattr(estimator,"fit") or not hasattr(estimator,"predict"):
        raise TypeError("estimator must implement fit and predict")
    if len(X_train)!=len(y_train) or not X_train or not X_test:
        raise ValueError("invalid training/test arrays")
    estimator.fit(X_train,y_train)
    predictions=estimator.predict(X_test)
    result={"predictions":list(predictions),"estimator_class":estimator.__class__.__name__,
            "train_count":len(X_train),"test_count":len(X_test),"task":task,
            "fit_status":"completed","feature_preprocessing":"caller_managed_explicitly"}
    if hasattr(estimator,"predict_proba") and task=="classification":
        result["probabilities"]=estimator.predict_proba(X_test).tolist()
    return result
