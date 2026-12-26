"""Univariate feature and prediction drift diagnostics without hidden persistence."""
from __future__ import annotations
import math

def _sample(values, name):
    if isinstance(values, (str, bytes)) or not hasattr(values, "__iter__"):
        raise ValueError(f"{name} must be a numeric sequence")
    result = []
    for value in values:
        if isinstance(value, bool):
            raise ValueError(f"{name} must not contain booleans")
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{name} must contain numeric values") from exc
        if not math.isfinite(number):
            raise ValueError(f"{name} must contain finite values")
        result.append(number)
    if len(result) < 2:
        raise ValueError(f"{name} requires at least two observations")
    return result

def _finite_nonnegative(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return number

def population_stability_index(reference, current, *, bins=10, epsilon=1e-6):
    ref = _sample(reference, "reference")
    cur = _sample(current, "current")
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 2:
        raise ValueError("bins must be an integer >= 2")
    eps = _finite_nonnegative(epsilon, "epsilon")
    if eps <= 0:
        raise ValueError("epsilon must be positive")
    ordered = sorted(ref)
    cuts = [ordered[min(len(ordered)-1, int(i*len(ordered)/bins))] for i in range(1, bins)]
    def distribution(values):
        counts = [0] * (len(cuts) + 1)
        for value in values:
            index = 0
            while index < len(cuts) and value > cuts[index]:
                index += 1
            counts[index] += 1
        return [(count+eps)/(len(values)+eps*len(counts)) for count in counts]
    a, b = distribution(ref), distribution(cur)
    return sum((y-x)*math.log(y/x) for x, y in zip(a, b))

def mean_shift(reference, current):
    a, b = _sample(reference, "reference"), _sample(current, "current")
    ma, mb = sum(a)/len(a), sum(b)/len(b)
    va = sum((x-ma)**2 for x in a)/(len(a)-1)
    vb = sum((x-mb)**2 for x in b)/(len(b)-1)
    pooled = math.sqrt((va+vb)/2)
    return {"reference_mean":ma,"current_mean":mb,
            "standardized_mean_shift":(mb-ma)/pooled if pooled else 0.0,
            "reference_variance":va,"current_variance":vb}

def assess_drift(reference, current, *, psi_warning=0.1, psi_critical=0.25, mean_shift_warning=1.0):
    warning = _finite_nonnegative(psi_warning, "psi_warning")
    critical = _finite_nonnegative(psi_critical, "psi_critical")
    mean_warning = _finite_nonnegative(mean_shift_warning, "mean_shift_warning")
    if critical < warning:
        raise ValueError("psi_critical must be >= psi_warning")
    psi = population_stability_index(reference, current)
    shift = mean_shift(reference, current)
    level = "critical" if psi >= critical else (
        "warning" if psi >= warning or abs(shift["standardized_mean_shift"]) >= mean_warning else "normal"
    )
    return {"psi":psi,**shift,"level":level,"method":"PSI_plus_standardized_mean_shift",
            "thresholds":{"psi_warning":warning,"psi_critical":critical,"mean_shift_warning":mean_warning}}
