"""Feature screening helpers. Input matrices are row-major and never imputed."""
from __future__ import annotations
import math


def _columns(X):
    if not X or not X[0]: raise ValueError("X must be a non-empty rectangular matrix")
    width=len(X[0])
    if any(len(r)!=width for r in X): raise ValueError("X must be rectangular")
    cols=list(zip(*X))
    out=[]
    for c in cols:
        vals=[float(v) for v in c]
        if any(not math.isfinite(v) for v in vals): raise ValueError("X contains non-finite values")
        out.append(vals)
    return out


def variance_scores(X):
    cols=_columns(X); scores=[]
    for c in cols:
        m=sum(c)/len(c); scores.append(sum((v-m)**2 for v in c)/len(c))
    return scores


def variance_filter(X, *, threshold=0.0):
    if threshold < 0: raise ValueError("threshold must be non-negative")
    scores=variance_scores(X); kept=[i for i,v in enumerate(scores) if v > threshold]
    return {"selected_indices":kept,"scores":scores,"X_selected":[[row[i] for i in kept] for row in X]}


def correlation_prune(X, *, threshold=0.98):
    if not 0 < threshold <= 1: raise ValueError("threshold must be in (0,1]")
    cols=_columns(X); kept=[]; dropped=[]
    for i,c in enumerate(cols):
        redundant=False
        for j in kept:
            d=cols[j]; mc=sum(c)/len(c); md=sum(d)/len(d)
            vc=sum((x-mc)**2 for x in c); vd=sum((x-md)**2 for x in d)
            if vc == 0 or vd == 0: corr=1.0 if vc == vd == 0 else 0.0
            else: corr=sum((x-mc)*(y-md) for x,y in zip(c,d))/math.sqrt(vc*vd)
            if abs(corr) >= threshold: redundant=True; break
        (dropped if redundant else kept).append(i)
    return {"selected_indices":kept,"dropped_indices":dropped,
            "X_selected":[[row[i] for i in kept] for row in X],"threshold":threshold}


def model_feature_importance(estimator, feature_names=None):
    values=getattr(estimator,"feature_importances_",None)
    if values is None:
        coef=getattr(estimator,"coef_",None)
        if coef is None: raise TypeError("estimator exposes neither feature_importances_ nor coef_")
        if hasattr(coef, "tolist"): coef=coef.tolist()
        if coef and isinstance(coef[0], (list, tuple)):
            width=len(coef[0])
            if any(len(row)!=width for row in coef): raise ValueError("inconsistent coefficient matrix")
            values=[sum(abs(float(row[j])) for row in coef)/len(coef) for j in range(width)]
        else:
            values=[abs(float(v)) for v in coef]
    if hasattr(values, "tolist"): values=values.tolist()
    values=[float(v) for v in values]
    names=list(feature_names) if feature_names is not None else [f"feature_{i}" for i in range(len(values))]
    if len(names)!=len(values): raise ValueError("feature_names length mismatch")
    return sorted(({"feature":n,"importance":v} for n,v in zip(names,values)),key=lambda x:x["importance"],reverse=True)
