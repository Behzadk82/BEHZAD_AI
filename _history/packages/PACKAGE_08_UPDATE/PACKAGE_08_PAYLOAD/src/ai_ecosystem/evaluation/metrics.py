"""Dependency-light metrics for model evaluation."""
from __future__ import annotations
import math


def regression_metrics(y_true, y_pred):
    if len(y_true)!=len(y_pred) or not y_true: raise ValueError("y_true/y_pred must be non-empty and equal length")
    pairs=[(float(a),float(b)) for a,b in zip(y_true,y_pred)]
    if any(not math.isfinite(a) or not math.isfinite(b) for a,b in pairs): raise ValueError("non-finite values")
    errors=[b-a for a,b in pairs]; mae=sum(abs(e) for e in errors)/len(errors)
    rmse=math.sqrt(sum(e*e for e in errors)/len(errors))
    nonzero=[abs((b-a)/a) for a,b in pairs if a!=0]
    mean=sum(a for a,_ in pairs)/len(pairs); ss_tot=sum((a-mean)**2 for a,_ in pairs)
    ss_res=sum(e*e for e in errors)
    return {"mae":mae,"rmse":rmse,"mape":sum(nonzero)/len(nonzero) if nonzero else None,
            "r2":1-ss_res/ss_tot if ss_tot else None,"n":len(pairs)}


def classification_metrics(y_true, y_pred, *, positive_label=1):
    if len(y_true)!=len(y_pred) or not y_true: raise ValueError("y_true/y_pred must be non-empty and equal length")
    tp=sum(a==positive_label and b==positive_label for a,b in zip(y_true,y_pred))
    fp=sum(a!=positive_label and b==positive_label for a,b in zip(y_true,y_pred))
    fn=sum(a==positive_label and b!=positive_label for a,b in zip(y_true,y_pred))
    accuracy=sum(a==b for a,b in zip(y_true,y_pred))/len(y_true)
    precision=tp/(tp+fp) if tp+fp else 0.0; recall=tp/(tp+fn) if tp+fn else 0.0
    return {"accuracy":accuracy,"precision":precision,"recall":recall,
            "f1":2*precision*recall/(precision+recall) if precision+recall else 0.0,"n":len(y_true)}
