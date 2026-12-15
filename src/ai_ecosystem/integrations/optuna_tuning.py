"""Optuna adapter with explicit objective and finite trial budget."""
from __future__ import annotations


def optimize(objective, *, n_trials=50, timeout=None, direction="minimize", sampler_seed=42):
    if n_trials<1: raise ValueError("n_trials must be positive")
    if timeout is not None and timeout<1: raise ValueError("timeout must be positive")
    if direction not in {"minimize","maximize"}: raise ValueError("invalid direction")
    try: import optuna
    except ImportError as exc: raise RuntimeError("Optuna is not installed in the selected runtime profile") from exc
    study=optuna.create_study(direction=direction,sampler=optuna.samplers.TPESampler(seed=sampler_seed))
    study.optimize(objective,n_trials=n_trials,timeout=timeout)
    return {"best_value":study.best_value,"best_params":dict(study.best_params),
            "completed_trials":len(study.trials),"direction":direction,"sampler":"TPESampler",
            "seed":sampler_seed}
