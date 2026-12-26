"""Research-only risk calculations and auditable assessment persistence."""
from __future__ import annotations

import json
import math
import uuid
from collections.abc import Mapping
from contextlib import closing
from datetime import datetime, timezone

from .engine import risk_report, concentration


def _number(value, name, *, nonnegative=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(result) or (nonnegative and result < 0):
        raise ValueError(f"invalid {name}")
    return result


def credit_risk(exposure, pd, lgd):
    amount = _number(exposure, "exposure", nonnegative=True)
    probability = _number(pd, "pd")
    loss_given_default = _number(lgd, "lgd")
    if not 0 <= probability <= 1 or not 0 <= loss_given_default <= 1:
        raise ValueError("pd and lgd must be between 0 and 1")
    return {
        "exposure": amount, "pd": probability, "lgd": loss_given_default,
        "expected_loss": amount * probability * loss_given_default,
    }


def liquidity_risk(position_value, average_daily_value):
    position = _number(position_value, "position_value", nonnegative=True)
    average = _number(average_daily_value, "average_daily_value")
    if average <= 0:
        raise ValueError("average_daily_value must be positive")
    return {
        "position_value": position,
        "average_daily_value": average,
        "liquidation_days_at_full_adv": position / average,
    }


def operational_risk(loss_events):
    if isinstance(loss_events, (str, bytes)) or not hasattr(loss_events, "__iter__"):
        raise ValueError("loss_events must be a numeric iterable")
    values = [_number(value, "loss_event", nonnegative=True) for value in loss_events]
    return {
        "event_count": len(values),
        "total_loss": sum(values),
        "maximum_loss": max(values, default=0.0),
    }


def counterparty_exposure(exposures):
    if not isinstance(exposures, Mapping) or not exposures:
        raise ValueError("exposures required")
    normalized = {}
    for key, value in exposures.items():
        name = str(key).strip()
        if not name or name in normalized:
            raise ValueError("counterparty identifiers must be unique and non-empty")
        normalized[name] = _number(value, "counterparty exposure", nonnegative=True)
    total = sum(normalized.values())
    return {
        "gross_exposure": total,
        "by_counterparty": normalized,
        "largest_share": max(normalized.values()) / total if total else 0.0,
    }


def risk_limits(metrics, limits):
    if not isinstance(metrics, Mapping) or not isinstance(limits, Mapping) or not limits:
        raise ValueError("metrics and limits required")
    checks = {}
    for key, limit in limits.items():
        name = str(key)
        if name not in metrics:
            checks[name] = {"status": "NOT_EVALUATED"}
            continue
        value = _number(metrics[name], f"metric.{name}")
        maximum = _number(limit, f"limit.{name}", nonnegative=True)
        checks[name] = {
            "value": value,
            "limit": maximum,
            "status": "BREACH" if value > maximum else "OK",
        }
    return checks


def risk_monitor(metrics, limits):
    checks = risk_limits(metrics, limits)
    states = [item["status"] for item in checks.values()]
    status = (
        "BREACH" if "BREACH" in states
        else "AWAITING_DATA" if "NOT_EVALUATED" in states
        else "OK"
    )
    return {
        "status": status,
        "checks": checks,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }


def integrated_risk_report(returns, equity=None, weights=None, confidence=0.95, periods_per_year=252):
    report = risk_report(returns, equity, confidence, periods_per_year)
    if weights is not None:
        report["concentration"] = concentration(weights)
    report["risk_basis"] = "observed_input_series"
    return report


class RiskRepository:
    def __init__(self, database):
        self.db = database

    def save_assessment(self, subject_id, risk_type, as_of, inputs, result, evidence_refs):
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise ValueError("subject_id is required")
        if not isinstance(risk_type, str) or not risk_type.strip():
            raise ValueError("risk_type is required")
        if not isinstance(as_of, str) or not as_of.strip():
            raise ValueError("as_of must be a non-empty date/time string")
        if not isinstance(evidence_refs, list) or not evidence_refs:
            raise ValueError("evidence references are required")
        if any(not isinstance(item, str) or not item.strip() for item in evidence_refs):
            raise ValueError("evidence references must be non-empty strings")
        try:
            inputs_json = json.dumps(inputs, sort_keys=True, ensure_ascii=False, allow_nan=False)
            result_json = json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False)
            evidence_json = json.dumps(evidence_refs, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("risk assessment payloads must be finite JSON values") from exc

        assessment_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as connection, connection:
            connection.execute(
                "INSERT INTO risk_assessments VALUES(?,?,?,?,?,?,?,?)",
                (
                    assessment_id, subject_id.strip(), risk_type.strip(), as_of,
                    inputs_json, result_json, evidence_json, created_at,
                ),
            )
        return {"assessment_id": assessment_id, "status": "RECORDED"}

    def history(self, subject_id):
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise ValueError("subject_id is required")
        return self.db.execute_readonly(
            "SELECT * FROM risk_assessments WHERE subject_id=? ORDER BY as_of",
            (subject_id.strip(),),
        )
