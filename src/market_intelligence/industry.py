"""Structured industry and company analysis."""

import math


def industry_lifecycle(stage, evidence=None):
    allowed = {"emerging", "growth", "mature", "declining", "unknown"}

    if stage not in allowed:
        raise ValueError("invalid lifecycle stage")

    return {
        "stage": stage,
        "evidence": evidence or [],
        "verified": bool(evidence)
    }


def porter_five_forces(**forces):
    keys = (
        "new_entrants", "supplier_power", "buyer_power",
        "substitutes", "competitive_rivalry"
    )

    result = {}

    for key in keys:
        value = forces.get(key)

        if value is not None:
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                or not 1 <= value <= 5
            ):
                raise ValueError("force scores must be 1..5")

        result[key] = value

    known = [v for v in result.values() if v is not None]

    return {
        "forces": result,
        "mean_pressure": sum(known)/len(known) if known else None,
        "coverage": len(known)/5
    }


def value_chain(activities):
    if not isinstance(activities, dict):
        raise ValueError("activities must be a mapping")

    return {
        "primary": activities.get("primary", []),
        "support": activities.get("support", []),
        "evidence": activities.get("evidence", [])
    }


def swot(
    strengths=None, weaknesses=None,
    opportunities=None, threats=None
):
    return {
        "strengths": strengths or [],
        "weaknesses": weaknesses or [],
        "opportunities": opportunities or [],
        "threats": threats or []
    }


def pestel(
    political=None, economic=None, social=None,
    technological=None, environmental=None, legal=None
):
    return {
        "political": political or [],
        "economic": economic or [],
        "social": social or [],
        "technological": technological or [],
        "environmental": environmental or [],
        "legal": legal or []
    }


def _finite_number(value, field):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def market_share(company_sales, total_market_sales):
    total = _finite_number(total_market_sales, "total_market_sales")
    sales = _finite_number(company_sales, "company_sales")

    if not isfinite_number(total) or not isfinite_number(sales):
        raise ValueError("invalid sales")

    if total <= 0 or sales < 0:
        raise ValueError("invalid sales")

    return sales/total


def isfinite_number(value):
    try:
        _finite_number(value, "value")
        return True
    except ValueError:
        return False


def pricing_power(price_change, volume_change):
    p, v = _finite_number(price_change, "price_change"), _finite_number(volume_change, "volume_change")

    if not isfinite_number(p) or not isfinite_number(v):
        raise ValueError("invalid changes")

    if p == 0:
        return {"proxy": None, "warning": "zero price change"}

    return {
        "proxy": v/p,
        "warning": "Descriptive proxy; not a causal elasticity estimate."
    }


def capacity_utilization(actual_output, practical_capacity):
    cap = _finite_number(practical_capacity, "practical_capacity")
    out = _finite_number(actual_output, "actual_output")

    if not isfinite_number(cap) or not isfinite_number(out):
        raise ValueError("invalid output or capacity")

    if cap <= 0 or out < 0:
        raise ValueError("invalid output or capacity")

    return out/cap


def export_share(export_sales, total_sales):
    total = _finite_number(total_sales, "total_sales")
    export = _finite_number(export_sales, "export_sales")

    if not isfinite_number(total) or not isfinite_number(export):
        raise ValueError("invalid sales")

    if total <= 0 or export < 0:
        raise ValueError("invalid sales")

    return export/total


def input_cost_ratio(input_cost, revenue):
    rev = _finite_number(revenue, "revenue")
    cost = _finite_number(input_cost, "input_cost")

    if not isfinite_number(rev) or not isfinite_number(cost):
        raise ValueError("invalid cost or revenue")

    if rev <= 0 or cost < 0:
        raise ValueError("invalid revenue or cost")

    return cost/rev


def concentration_hhi(shares):
    raw_values = list(shares)
    if any(isinstance(value, bool) for value in raw_values):
        raise ValueError("boolean shares are not valid numeric inputs")
    vals = [_finite_number(value, "share") for value in raw_values]

    if not vals or any(not isfinite_number(x) or x < 0 for x in vals):
        raise ValueError("non-negative shares required")

    total = sum(vals)

    if total <= 0:
        raise ValueError("positive share total required")

    normalized = [x/total for x in vals]

    return sum(x*x for x in normalized)


def peer_comparison(subject, peers, metrics):
    if not peers:
        raise ValueError("peer observations required")

    result = {}

    for metric in metrics:
        values = [
            _finite_number(p[metric], f"peer.{metric}")
            for p in peers
            if p.get(metric) is not None
        ]

        current = subject.get(metric)

        result[metric] = {
            "subject": current,
            "peer_mean": sum(values)/len(values) if values else None,
            "peer_count": len(values)
        }

    return result


def stakeholder_map(
    customers=None, suppliers=None, competitors=None,
    regulators=None, evidence=None
):
    return {
        "customers": customers or [],
        "suppliers": suppliers or [],
        "competitors": competitors or [],
        "regulators": regulators or [],
        "evidence": evidence or []
    }


def development_pipeline(projects):
    return [
        {
            "name": project.get("name"),
            "stage": project.get("stage", "unknown"),
            "budget": project.get("budget"),
            "expected_capacity": project.get("expected_capacity"),
            "target_date": project.get("target_date"),
            "evidence": project.get("evidence")
        }
        for project in projects
    ]


def industry_company_bundle(company, industry, peers=None):
    return {
        "company": company,
        "industry": industry,
        "peer_comparison": (
            peer_comparison(company, peers, company.keys())
            if peers else None
        )
    }

# Stage 11: evidence-aware, reproducible industry/company analysis.
from datetime import datetime

INDUSTRY_METRICS = {
    "revenue", "ebitda", "net_income", "assets", "liabilities",
    "market_cap", "company_sales", "total_market_sales", "export_sales",
    "total_sales", "input_cost", "practical_capacity", "actual_output",
    "capacity_utilization", "export_share", "input_cost_ratio", "market_share"
}


def _finite_nonnegative(value, field):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return number


def validate_evidence_record(evidence):
    """Require traceable source metadata; evidence is not treated as verified merely by presence."""
    if not isinstance(evidence, dict):
        raise ValueError("evidence must be an object")
    required = ("source_id", "source_name", "reference", "observed_at")
    missing = [key for key in required if not isinstance(evidence.get(key), str) or not evidence[key].strip()]
    if missing:
        raise ValueError("missing evidence fields: " + ", ".join(missing))
    try:
        stamp = datetime.fromisoformat(evidence["observed_at"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("evidence observed_at must be ISO-8601") from exc
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("evidence observed_at must include timezone")
    return {**evidence, "observed_at": stamp.isoformat()}


def validate_company_observation(observation):
    """Validate one dated, source-attributed company/industry observation."""
    if not isinstance(observation, dict):
        raise ValueError("observation must be an object")
    for key in ("entity_id", "entity_type", "period", "source_id"):
        if not isinstance(observation.get(key), str) or not observation[key].strip():
            raise ValueError(f"{key} is required")
    if observation["entity_type"] not in {"company", "industry", "peer"}:
        raise ValueError("entity_type must be company, industry, or peer")
    evidence = observation.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise ValueError("at least one evidence record is required")
    normalized_evidence = [validate_evidence_record(item) for item in evidence]
    metrics = observation.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("metrics must be a non-empty object")
    normalized_metrics = {}
    for key, value in metrics.items():
        if key not in INDUSTRY_METRICS:
            raise ValueError(f"unsupported industry metric: {key}")
        normalized_metrics[key] = _finite_nonnegative(value, key)
    return {
        "entity_id": observation["entity_id"].strip(),
        "entity_type": observation["entity_type"],
        "period": observation["period"].strip(),
        "source_id": observation["source_id"].strip(),
        "metrics": normalized_metrics,
        "evidence": normalized_evidence,
        "unit": str(observation.get("unit", "unspecified")),
        "currency": observation.get("currency"),
        "frequency": str(observation.get("frequency", "unspecified")),
        "quality_status": str(observation.get("quality_status", "unreviewed")),
    }


def company_industry_ratios(metrics):
    """Calculate explicitly defined ratios; missing denominators remain null."""
    if not isinstance(metrics, dict):
        raise ValueError("metrics must be an object")
    out = {}
    def ratio(numerator, denominator):
        if numerator not in metrics or denominator not in metrics:
            return None
        den = _finite_nonnegative(metrics[denominator], denominator)
        num = _finite_nonnegative(metrics[numerator], numerator)
        return num / den if den > 0 else None
    out["market_share"] = ratio("company_sales", "total_market_sales")
    out["export_share"] = ratio("export_sales", "total_sales")
    out["input_cost_ratio"] = ratio("input_cost", "revenue")
    out["capacity_utilization"] = ratio("actual_output", "practical_capacity")
    out["net_margin"] = ratio("net_income", "revenue")
    out["debt_to_assets"] = ratio("liabilities", "assets")
    return {key: {"value": value, "unit": "ratio", "definition": key}
            for key, value in out.items()}


def peer_benchmark(subject, peers, metrics):
    """Peer statistics with sample count and explicit missingness; no silent imputation."""
    if not isinstance(subject, dict) or not isinstance(peers, list) or not peers:
        raise ValueError("subject and non-empty peers are required")
    from statistics import median
    result = {}
    for metric in metrics:
        values = [_finite_nonnegative(p[metric], metric) for p in peers
                  if isinstance(p, dict) and p.get(metric) is not None]
        current = subject.get(metric)
        result[metric] = {
            "subject": None if current is None else _finite_nonnegative(current, metric),
            "peer_count": len(values),
            "peer_mean": sum(values) / len(values) if values else None,
            "peer_median": median(values) if values else None,
            "peer_min": min(values) if values else None,
            "peer_max": max(values) if values else None,
            "coverage": len(values) / len(peers),
        }
    return result


def concentration_hhi_percent(shares):
    """HHI on percentage shares (0..100), returned on the conventional 0..10,000 scale."""
    values = [_finite_nonnegative(x, "share") for x in shares]
    if not values or any(x > 100 for x in values):
        raise ValueError("percentage shares must be in 0..100")
    if sum(values) <= 0 or sum(values) > 100.000001:
        raise ValueError("percentage shares must sum to (0, 100]")
    return sum(x * x for x in values)
