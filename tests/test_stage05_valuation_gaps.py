"""Stage 05 valuation gaps: provenance audit, reconciliation and multi-stage DDM.

Four public valuation functions were never referenced by any test:
`valuation_input_provenance`, `valuation_reconcile_model_output`,
`valuation_stage_05_input_audit` and `phase_050_multi_stage_ddm`. The tests pin
the arithmetic of the dividend discount model, the fail-closed handling of
unverifiable inputs, and the rule that no forecast, unit or currency is invented.
"""

from __future__ import annotations

import math

import pytest

from src.valuation.engine import (
    ValuationExtensionInputError,
    phase_050_multi_stage_ddm,
    valuation_input_provenance,
    valuation_reconcile_model_output,
    valuation_stage_05_input_audit,
)

SOURCE_METADATA = {
    "source_id": "SOURCE-TEST",
    "source_timestamp": "2026-01-02T00:00:00+00:00",
    "currency": "IRR",
    "unit": "rial",
}

FULL_RECORD = {
    "record_id": "R-1",
    "field": "revenue",
    "value": 1000,
    "source": "SOURCE-TEST",
    "as_of_date": "2026-01-01",
    "currency": "IRR",
    "unit": "rial",
}


def test_input_provenance_verifies_complete_records():
    result = valuation_input_provenance({"input_records": [FULL_RECORD]})

    assert result["status"] == "verified"
    assert result["record_count"] == 1
    assert result["verified_record_count"] == 1
    assert result["unverified_record_count"] == 0
    record = result["records"][0]
    assert record["record_id"] == "R-1"
    assert record["value_status"] == "present"
    assert record["provenance_status"] == "provenance_supplied"
    assert record["missing_provenance_fields"] == []
    assert len(record["value_fingerprint"]) == 64
    assert result["audit_timestamp"]


def test_input_provenance_reports_partial_and_missing_fields():
    incomplete = dict(FULL_RECORD, record_id="R-2")
    incomplete.pop("currency")
    no_value = {"record_id": "R-3", "field": "cost", "source": "S"}

    result = valuation_input_provenance({"inputs": [FULL_RECORD, incomplete, no_value]})

    assert result["status"] == "partially_verified"
    assert result["record_count"] == 3
    assert result["verified_record_count"] == 1
    assert result["unverified_record_count"] == 2
    by_id = {record["record_id"]: record for record in result["records"]}
    assert by_id["R-2"]["provenance_status"] == "incomplete"
    assert by_id["R-2"]["missing_provenance_fields"] == ["currency"]
    assert by_id["R-3"]["value_status"] == "missing_value"
    assert by_id["R-3"]["value_fingerprint"] is None


def test_input_provenance_reports_unverified_without_records():
    result = valuation_input_provenance({})

    assert result["status"] == "unverified"
    assert result["records"] == []
    assert result["record_count"] == 0


def test_input_provenance_fingerprint_is_deterministic():
    first = valuation_input_provenance({"input_records": [FULL_RECORD]})
    second = valuation_input_provenance({"input_records": [FULL_RECORD]})

    assert first["records"][0]["value_fingerprint"] == second["records"][0]["value_fingerprint"]


@pytest.mark.parametrize(
    "payload",
    [
        "not-a-mapping",
        {"input_records": ["not-a-mapping"]},
        {"input_records": [{"value": True}]},
        {"input_records": [{"value": "abc"}]},
        {"input_records": [{"value": float("inf")}]},
    ],
)
def test_input_provenance_rejects_unverifiable_input(payload):
    with pytest.raises(ValuationExtensionInputError):
        valuation_input_provenance(payload)


def test_reconcile_matches_within_tolerance():
    result = valuation_reconcile_model_output(
        {"expected_value": 100.0, "actual_value": 100.000000001, "model": "DDM"}
    )

    assert result["status"] == "matched"
    assert result["model"] == "DDM"
    assert result["tolerance"] == pytest.approx(1e-8)
    assert result["relative_difference"] == pytest.approx(1e-11)


def test_reconcile_reports_mismatch_outside_tolerance():
    result = valuation_reconcile_model_output(
        {"expected_value": 100.0, "actual_value": 90.0, "tolerance": 1.0}
    )

    assert result["status"] == "mismatch"
    assert result["difference"] == pytest.approx(-10.0)
    assert result["relative_difference"] == pytest.approx(-0.1)


def test_reconcile_returns_unavailable_without_both_values():
    result = valuation_reconcile_model_output({"expected_value": 100.0})

    assert result["status"] == "unavailable"
    assert result["difference"] is None
    assert "required" in result["reason"]


def test_reconcile_handles_zero_expected_value():
    result = valuation_reconcile_model_output({"expected_value": 0.0, "actual_value": 0.0})

    assert result["status"] == "matched"
    assert result["relative_difference"] is None


def test_reconcile_rejects_bad_input():
    with pytest.raises(ValuationExtensionInputError):
        valuation_reconcile_model_output("not-a-mapping")
    with pytest.raises(ValuationExtensionInputError):
        valuation_reconcile_model_output({"expected_value": float("nan"), "actual_value": 1.0})
    with pytest.raises(ValuationExtensionInputError):
        valuation_reconcile_model_output(
            {"expected_value": 1.0, "actual_value": 1.0, "tolerance": -1}
        )


def test_stage_05_input_audit_links_provenance_and_model_fingerprint():
    result = valuation_stage_05_input_audit(
        {"input_records": [FULL_RECORD], "model_result": {"value_per_share": 1200}}
    )

    assert result["method"] == "STAGE_05_INPUT_PROVENANCE_AUDIT"
    assert result["status"] == "verified"
    assert result["provenance"]["verified_record_count"] == 1
    assert len(result["model_result_fingerprint"]) == 64


def test_stage_05_input_audit_omits_fingerprint_without_model_result():
    result = valuation_stage_05_input_audit({"input_records": [FULL_RECORD]})

    assert "model_result_fingerprint" not in result

    with pytest.raises(ValuationExtensionInputError):
        valuation_stage_05_input_audit("not-a-mapping")


def test_multi_stage_ddm_discounts_explicit_dividends_and_terminal_value():
    dividends = [10.0, 12.0]
    rate = 0.10
    growth = 0.03
    shares = 1000.0

    result = phase_050_multi_stage_ddm(
        "IRO1TEST", "1402/12/29", dividends, rate, growth, shares, SOURCE_METADATA
    )

    pv_first = 10.0 / 1.10
    pv_second = 12.0 / 1.10**2
    terminal_value = 12.0 * 1.03 / (rate - growth)
    terminal_pv = terminal_value / 1.10**2
    intrinsic = pv_first + pv_second + terminal_pv

    assert result["model"] == "MULTI_STAGE_DDM"
    assert result["forecast_years"] == 2
    assert result["annual_dividends"][0]["present_value_per_share"] == pytest.approx(pv_first)
    assert result["annual_dividends"][1]["discount_factor"] == pytest.approx(1.21)
    assert result["terminal_value_per_share"] == pytest.approx(terminal_value)
    assert result["terminal_present_value_per_share"] == pytest.approx(terminal_pv)
    assert result["intrinsic_value_per_share"] == pytest.approx(intrinsic)
    assert result["equity_value"] == pytest.approx(intrinsic * shares)
    assert result["terminal_value_share_of_total"] == pytest.approx(terminal_pv / intrinsic)
    assert result["currency"] == "IRR"
    assert result["unit"] == "rial"
    assert result["provenance"]["dividend_forecasts_generated"] is False
    assert result["provenance"]["currency_conversion_performed"] is False
    assert len(result["provenance"]["fingerprint"]) == 64


def test_multi_stage_ddm_output_is_finite_and_monotonic_in_discount_rate():
    cheap = phase_050_multi_stage_ddm("I", "1402/12/29", [10.0], 0.08, 0.02, 100.0)
    expensive = phase_050_multi_stage_ddm("I", "1402/12/29", [10.0], 0.20, 0.02, 100.0)

    assert cheap["intrinsic_value_per_share"] > expensive["intrinsic_value_per_share"]
    assert math.isfinite(cheap["intrinsic_value_per_share"])
    assert math.isfinite(expensive["intrinsic_value_per_share"])


@pytest.mark.parametrize(
    "args",
    [
        ("", "1402/12/29", [10.0], 0.1, 0.03, 1000.0),
        ("IRO1TEST", "", [10.0], 0.1, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [], 0.1, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [10.0], 0.03, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [10.0], 0.1, 0.03, 0.0),
        ("IRO1TEST", "1402/12/29", [-1.0], 0.1, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [True], 0.1, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [float("inf")], 0.1, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [10.0], -1.0, 0.03, 1000.0),
        ("IRO1TEST", "1402/12/29", [10.0], 0.1, -1.0, 1000.0),
    ],
)
def test_multi_stage_ddm_rejects_bad_input(args):
    with pytest.raises(ValueError):
        phase_050_multi_stage_ddm(*args)
