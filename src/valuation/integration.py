"""Stage 05 valuation integration, comparability and independent validation.

This module accepts explicitly supplied, source-linked data only. It never fetches
or fabricates market/fundamental observations.
"""
from __future__ import annotations

from datetime import date
from math import isfinite
from statistics import median
from typing import Mapping


class ValuationIntegrationError(ValueError):
    pass


_REQUIRED_LINEAGE = ("source_document_id", "source_row_id", "source_uri")


def _number(value, name):
    if isinstance(value, bool):
        raise ValuationIntegrationError(f"{name} must be numeric")
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ValuationIntegrationError(f"{name} must be numeric")
    if not isfinite(out):
        raise ValuationIntegrationError(f"{name} must be finite")
    return out


def _date(value, name):
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        raise ValuationIntegrationError(f"{name} must be an ISO date")


def _lineage(record, field):
    missing = [k for k in _REQUIRED_LINEAGE if not record.get(k)]
    if missing:
        raise ValuationIntegrationError(f"{field} missing lineage: {','.join(missing)}")
    return {k: record[k] for k in _REQUIRED_LINEAGE}


def assemble_valuation_inputs(financial_records, market_records, field_map):
    """Resolve named model inputs from source-linked records using explicit mapping.

    field_map maps model input -> {"source":"financial"|"market", "field":...}.
    Financial and market records must share currency and an explicitly declared
    valuation/as-of date. Financial records additionally require period_end.
    """
    if not isinstance(field_map, Mapping) or not field_map:
        raise ValuationIntegrationError("field_map must be a non-empty mapping")
    sources = {"financial": financial_records or {}, "market": market_records or {}}
    resolved, lineage, contexts = {}, {}, {}
    for model_key, spec in field_map.items():
        if not isinstance(spec, Mapping) or spec.get("source") not in sources or not spec.get("field"):
            raise ValuationIntegrationError(f"invalid field mapping for {model_key}")
        source = spec["source"]
        record = sources[source]
        if not isinstance(record, Mapping) or spec["field"] not in record:
            raise ValuationIntegrationError(f"missing source field for {model_key}")
        value = _number(record[spec["field"]], model_key)
        lineage[model_key] = _lineage(record, model_key)
        for key in ("currency", "unit", "as_of_date"):
            if not record.get(key):
                raise ValuationIntegrationError(f"{source} record missing {key}")
            contexts.setdefault(key, set()).add(str(record[key]))
        if source == "financial":
            if not record.get("period_end"):
                raise ValuationIntegrationError("financial record missing period_end")
            contexts.setdefault("period_end", set()).add(str(record["period_end"]))
        resolved[model_key] = value
    conflicts = {k: sorted(v) for k, v in contexts.items() if len(v) > 1}
    if conflicts:
        raise ValuationIntegrationError(f"valuation input context mismatch: {conflicts}")
    context = {k: next(iter(v)) for k, v in contexts.items()}
    _date(context["as_of_date"], "as_of_date")
    if "period_end" in context:
        _date(context["period_end"], "period_end")
    return {"status": "resolved", "inputs": resolved, "context": context,
            "lineage": lineage, "source_status": "source_linked"}


def select_peer_set(target, candidates, *, metric, max_period_days=120, min_peers=2):
    """Build a defensible peer set; reject context mismatches and invalid multiples."""
    if not isinstance(target, Mapping) or not isinstance(candidates, (list, tuple)):
        raise ValuationIntegrationError("target and candidates are required")
    if not isinstance(metric, str) or not metric.strip():
        raise ValuationIntegrationError("metric must be a non-empty string")
    if isinstance(max_period_days, bool) or not isinstance(max_period_days, int) or max_period_days < 0:
        raise ValuationIntegrationError("max_period_days must be a non-negative integer")
    if isinstance(min_peers, bool) or not isinstance(min_peers, int) or min_peers < 1:
        raise ValuationIntegrationError("min_peers must be a positive integer")
    required = ("industry_code", "currency", "period_end", "frequency", "valuation_basis")
    for key in required:
        if not target.get(key):
            raise ValuationIntegrationError(f"target missing {key}")
    target_date = _date(target["period_end"], "target.period_end")
    accepted, excluded = [], []
    seen = set()
    for i, peer in enumerate(candidates):
        reason = None
        metric_value = None
        if not isinstance(peer, Mapping):
            reason = "invalid_record"
        else:
            pid = peer.get("company_id")
            if not pid:
                reason = "missing_company_id"
            elif pid == target.get("company_id"):
                reason = "target_company"
            elif pid in seen:
                reason = "duplicate_company"
            else:
                for key in required:
                    if peer.get(key) != target.get(key):
                        reason = f"{key}_mismatch"; break
            if reason is None:
                try:
                    delta = abs((_date(peer["period_end"], "peer.period_end") - target_date).days)
                except ValuationIntegrationError:
                    delta = max_period_days + 1
                if delta > max_period_days:
                    reason = "period_too_distant"
            if reason is None:
                try:
                    metric_value = _number(peer.get(metric), f"peer.{metric}")
                    if metric_value <= 0:
                        reason = "invalid_metric"
                except ValuationIntegrationError:
                    reason = "invalid_metric"
            if reason is None:
                try:
                    _lineage(peer, "peer")
                except ValuationIntegrationError:
                    reason = "missing_lineage"
        if reason:
            excluded.append({"index": i, "company_id": peer.get("company_id") if isinstance(peer, Mapping) else None,
                             "reason": reason})
        else:
            seen.add(peer["company_id"])
            accepted.append({"company_id": peer["company_id"], "multiple": metric_value,
                             "lineage": _lineage(peer, "peer")})
    return {"status": "ready" if len(accepted) >= min_peers else "insufficient_peers",
            "metric": metric, "peer_count": len(accepted), "excluded_count": len(excluded),
            "peers": accepted, "excluded": excluded,
            "benchmark_median": median([p["multiple"] for p in accepted]) if accepted else None,
            "limitations": [] if len(accepted) >= min_peers else [f"At least {min_peers} comparable peers are required."],
            "source_status": "source_linked" if accepted else "awaiting_source"}


def validate_valuation_context(model, context):
    """Enforce units, currency, period, discount-rate and cash-flow basis controls."""
    if model not in ("DCF_FCFF", "DCF_FCFE", "DDM", "RELATIVE", "SOTP", "ASSET_BASED", "NAV", "LIQUIDATION"):
        raise ValuationIntegrationError("unsupported valuation model")
    if not isinstance(context, Mapping):
        raise ValuationIntegrationError("context is required")
    for key in ("currency", "unit", "period_end", "frequency", "valuation_date"):
        if not context.get(key):
            raise ValuationIntegrationError(f"context missing {key}")
    period_end = _date(context["period_end"], "period_end")
    valuation_date = _date(context["valuation_date"], "valuation_date")
    if period_end > valuation_date:
        raise ValuationIntegrationError("period_end cannot be after valuation_date")
    if model == "DCF_FCFF":
        if context.get("cash_flow_basis") != "FCFF" or not context.get("discount_rate_basis") == "WACC":
            raise ValuationIntegrationError("FCFF requires FCFF cash flows discounted at WACC")
    if model == "DCF_FCFE":
        if context.get("cash_flow_basis") != "FCFE" or not context.get("discount_rate_basis") == "COST_OF_EQUITY":
            raise ValuationIntegrationError("FCFE requires FCFE cash flows discounted at cost of equity")
    rate = context.get("discount_rate")
    growth = context.get("terminal_growth")
    if rate is not None:
        rate = _number(rate, "discount_rate")
        if not 0 < rate < 1:
            raise ValuationIntegrationError("discount_rate must be between 0 and 1")
    if growth is not None:
        growth = _number(growth, "terminal_growth")
        if growth < 0 or (rate is not None and growth >= rate):
            raise ValuationIntegrationError("terminal_growth must be non-negative and below discount_rate")
    if context.get("period_basis") not in ("annual", "quarterly", "monthly"):
        raise ValuationIntegrationError("period_basis must be annual, quarterly or monthly")
    return {"status": "validated", "model": model, "currency": context["currency"],
            "unit": context["unit"], "period_end": str(period_end),
            "valuation_date": str(valuation_date), "frequency": context["frequency"],
            "cash_flow_basis": context.get("cash_flow_basis"),
            "discount_rate_basis": context.get("discount_rate_basis")}


def compare_valuation_methods(results, *, tolerance_pct=25.0):
    """Independent cross-method dispersion diagnostic; no method is treated as truth."""
    if not isinstance(results, (list, tuple)) or len(results) < 2:
        raise ValuationIntegrationError("at least two valuation results are required")
    values = []
    for item in results:
        if not isinstance(item, Mapping) or not item.get("method"):
            raise ValuationIntegrationError("each result requires method and value")
        value = _number(item.get("value"), f"{item['method']}.value")
        if value <= 0:
            raise ValuationIntegrationError("valuation values must be positive for dispersion analysis")
        if not item.get("currency") or not item.get("unit"):
            raise ValuationIntegrationError("each result requires currency and unit")
        values.append((item["method"], value, item["currency"], item["unit"]))
    if len({x[2:] for x in values}) != 1:
        raise ValuationIntegrationError("valuation results must share currency and unit")
    vals = [x[1] for x in values]
    center = median(vals)
    dispersion = (max(vals) - min(vals)) / center * 100 if center else None
    return {"status": "within_tolerance" if dispersion <= tolerance_pct else "review_required",
            "median_value": center, "min_value": min(vals), "max_value": max(vals),
            "dispersion_pct": dispersion, "tolerance_pct": tolerance_pct,
            "methods": [{"method": x[0], "value": x[1]} for x in values],
            "limitations": ["Cross-method agreement is a diagnostic, not proof of intrinsic value.",
                            "Methods may share correlated assumptions or source data."]}
