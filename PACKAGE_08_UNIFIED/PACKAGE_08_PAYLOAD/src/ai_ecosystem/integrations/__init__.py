"""Optional integrations are lazy and fail explicitly when dependencies are absent."""
from .optuna_tuning import optimize
from .automl import fit_flaml, fit_autogluon
from .explainability import explain_with_shap, explain_with_lime
__all__=["optimize","fit_flaml","fit_autogluon","explain_with_shap","explain_with_lime"]
