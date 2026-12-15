"""Optional SHAP and LIME integrations; never silently substitutes a fake explanation."""
from __future__ import annotations


def explain_with_shap(model, background, samples, *, max_background=100):
    try: import shap
    except ImportError as exc: raise RuntimeError("SHAP is not installed in the selected runtime profile") from exc
    if not background or not samples: raise ValueError("background and samples must be non-empty")
    explainer=shap.Explainer(model, background[:max_background])
    values=explainer(samples)
    return {"method":"shap.Explainer","values":values.values.tolist(),"base_values":values.base_values.tolist() if hasattr(values.base_values,"tolist") else values.base_values}


def explain_with_lime(predict_fn, training_data, sample, *, feature_names=None, mode="regression", num_features=10):
    try: from lime.lime_tabular import LimeTabularExplainer
    except ImportError as exc: raise RuntimeError("LIME is not installed in the selected runtime profile") from exc
    explainer=LimeTabularExplainer(training_data,feature_names=feature_names,mode=mode)
    exp=explainer.explain_instance(sample,predict_fn,num_features=num_features)
    return {"method":"lime_tabular","local_explanation":exp.as_list()}
