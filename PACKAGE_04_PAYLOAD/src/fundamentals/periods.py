"""Financial period, unit, currency and restatement validation."""
from __future__ import annotations
from datetime import date

class PeriodValidationError(ValueError): pass

REQUIRED = ("period_start","period_end","reporting_date","unit","currency","frequency")

def validate_statement_context(context):
    if not isinstance(context,dict): raise PeriodValidationError("context must be a dictionary")
    missing=[k for k in REQUIRED if context.get(k) in (None, "")]
    if missing: raise PeriodValidationError("missing context fields: "+", ".join(missing))
    try:
        start=date.fromisoformat(str(context["period_start"])[:10]); end=date.fromisoformat(str(context["period_end"])[:10]); report=date.fromisoformat(str(context["reporting_date"])[:10])
    except ValueError as exc: raise PeriodValidationError("dates must use ISO YYYY-MM-DD") from exc
    if start>end: raise PeriodValidationError("period_start must not exceed period_end")
    if report<end: raise PeriodValidationError("reporting_date cannot precede period_end")
    if not str(context["unit"]).strip() or not str(context["currency"]).strip(): raise PeriodValidationError("unit and currency must be non-empty")
    if context["frequency"] not in {"monthly","quarterly","semiannual","annual","irregular"}: raise PeriodValidationError("unsupported frequency")
    adjusted=context.get("adjustment_status")
    if adjusted not in {"reported","restated","adjusted","unknown"}: raise PeriodValidationError("adjustment_status must be reported/restated/adjusted/unknown")
    if context.get("published_at") and context.get("received_at") and str(context["received_at"])<str(context["published_at"]):
        # Preserve early captures if timezone-normalized ISO timestamps; they are valid only if explicit.
        if not context.get("early_capture_explanation"):
            raise PeriodValidationError("received_at precedes published_at; provide early_capture_explanation")
    return {**context,"period_days":(end-start).days+1,"context_status":"validated" if adjusted!="unknown" else "partial",
            "limitations":[] if adjusted!="unknown" else ["Adjustment status is unknown."]}
