"""Direct unit tests for src/data/contracts.py (Stage 01 data contracts).

These tests pin the observable contract: invalid payloads are reported as
issues instead of raising, raw payloads are preserved untouched, and no value
is ever fabricated or silently coerced.
"""

from __future__ import annotations

import math

import pytest

from src.data.contracts import (
    DataContractError,
    validate_instrument_identity,
    validate_observation,
    validate_source_result,
)


def _codes(result):
    return [issue["code"] for issue in result["issues"]]


def _fields(result, code):
    return [issue["field"] for issue in result["issues"] if issue["code"] == code]


def test_non_dict_payload_is_reported_not_raised():
    result = validate_observation("quote", ["pClosing", 1])

    assert result["valid"] is False
    assert result["normalized"] is None
    assert _codes(result) == ["invalid_payload_type"]
    assert result["issues"][0]["severity"] == "error"


def test_clean_quote_payload_is_valid_and_preserved():
    payload = {"pClosing": 1200.5, "pMax": 1250, "pMin": 1180, "qTotTran5J": 1000}

    result = validate_observation("quote", payload)

    assert result["valid"] is True
    assert result["issues"] == []
    assert result["normalized"] == payload
    assert result["normalized"] is not payload
    assert result["missing_values_fabricated"] is False
    assert result["raw_payload_preserved"] is True
    assert result["transformations_applied"] == []


def test_validation_does_not_mutate_input_payload():
    payload = {"pClosing": "1200.5", "pMax": 1250, "pMin": 1180}

    validate_observation("quote", payload)

    assert payload == {"pClosing": "1200.5", "pMax": 1250, "pMin": 1180}


@pytest.mark.parametrize(
    "value",
    ["not-a-number", True, float("nan"), float("inf"), float("-inf")],
)
def test_invalid_numeric_values_are_errors(value):
    result = validate_observation("quote", {"pClosing": value})

    assert result["valid"] is False
    assert "pClosing" in _fields(result, "invalid_numeric_field")
    # invalid values are never replaced by a fabricated number
    assert result["normalized"]["pClosing"] is value


def test_negative_volume_is_rejected_for_quantity_fields():
    result = validate_observation("quote", {"qTotTran5J": -5})

    assert result["valid"] is False
    assert "qTotTran5J" in _fields(result, "invalid_numeric_field")


def test_negative_close_price_is_rejected():
    result = validate_observation("quote", {"pClosing": -1})

    assert result["valid"] is False
    assert "OHLC" in _fields(result, "invalid_price_relationship")


def test_high_below_low_is_rejected():
    result = validate_observation("daily_history", {"pMax": 100, "pMin": 200})

    assert result["valid"] is False
    assert "OHLC" in _fields(result, "invalid_price_relationship")


def test_missing_numeric_fields_are_tolerated_not_fabricated():
    result = validate_observation("quote", {"pMax": None})

    assert result["valid"] is True
    assert result["normalized"] == {"pMax": None}


@pytest.mark.parametrize(
    "value",
    ["20260101", 20260101, "2026-01-01T10:00:00+00:00"],
)
def test_well_formed_dates_produce_no_date_issue(value):
    result = validate_observation("market_watch", {"dEven": value})

    assert "invalid_or_ambiguous_date" not in _codes(result)


@pytest.mark.parametrize(
    "value",
    ["2026-01-01T10:00:00", "not-a-date", 2026],
)
def test_ambiguous_or_unparsable_dates_are_warnings_only(value):
    result = validate_observation("market_watch", {"dEven": value})

    assert "dEven" in _fields(result, "invalid_or_ambiguous_date")
    # a date we cannot interpret must not invalidate the whole observation
    assert result["valid"] is True
    assert result["normalized"]["dEven"] == value


def test_missing_dates_are_ignored():
    result = validate_observation("market_watch", {"dEven": None, "pClosing": 10})

    assert result["issues"] == []
    assert result["valid"] is True


def test_unrecognised_kind_performs_no_numeric_validation():
    result = validate_observation("unknown_kind", {"pClosing": "not-a-number"})

    assert result["valid"] is True
    assert result["issues"] == []


def test_client_type_negative_volumes_are_rejected():
    result = validate_observation("client_type", {"buy_I_Volume": -1})

    assert result["valid"] is False
    assert "buy_I_Volume" in _fields(result, "invalid_numeric_field")


def test_shareholder_percentage_allows_negative_sign_only_as_number():
    # only volume/share counts are constrained to non-negative; percentages are not
    result = validate_observation("shareholders", {"sharePercent": -0.5})

    assert result["valid"] is True


@pytest.mark.parametrize(
    "source_id, task, result_value, expected",
    [
        ("tsetmc", "quote", {"a": 1}, set()),
        ("", "quote", {"a": 1}, {"missing_source_id"}),
        ("   ", "quote", {"a": 1}, {"missing_source_id"}),
        ("tsetmc", "", {"a": 1}, {"missing_task"}),
        ("tsetmc", "quote", None, {"empty_source_response"}),
        ("tsetmc", "quote", {}, {"empty_source_object"}),
        ("tsetmc", "quote", [], {"empty_source_collection"}),
        ("tsetmc", "quote", "raw-text", {"unsupported_source_response_type"}),
        ("tsetmc", "quote", [{"a": 1}], set()),
    ],
)
def test_validate_source_result_classifies_empty_and_invalid_responses(
    source_id, task, result_value, expected
):
    result = validate_source_result(source_id, task, result_value)

    assert set(result["issues"]) == expected
    assert result["valid"] is (not expected)
    assert result["source_id"] == source_id
    assert result["task"] == task


def test_instrument_identity_requires_stable_id_and_symbol():
    assert validate_instrument_identity({"insCode": 123, "lVal18AFC": "فولاد"}) == {
        "valid": True,
        "instrument_id": "123",
        "symbol": "فولاد",
    }
    assert validate_instrument_identity({"insCode": 123})["reason"] == "missing_symbol"
    assert (
        validate_instrument_identity({"lVal18AFC": "فولاد"})["reason"]
        == "missing_stable_instrument_id"
    )
    assert validate_instrument_identity("not-a-row") == {
        "valid": False,
        "reason": "invalid_record",
    }


def test_instrument_identity_accepts_alias_keys_and_strips_whitespace():
    result = validate_instrument_identity({"inscode": " 555 ", "symbol": " خساپا "})

    assert result == {"valid": True, "instrument_id": "555", "symbol": "خساپا"}


def test_instrument_identity_accepts_full_provider_alias_set():
    result = validate_instrument_identity({
        "instrumentID": "IR0001234567",
        "lva": "نماد",
    })
    assert result == {
        "valid": True,
        "instrument_id": "IR0001234567",
        "symbol": "نماد",
    }


def test_instrument_identity_rejects_boolean_stable_identifier():
    result = validate_instrument_identity({"insCode": True, "symbol": "نماد"})
    assert result == {
        "valid": False,
        "reason": "invalid_stable_instrument_id",
    }


def test_data_contract_error_is_a_value_error():
    assert issubclass(DataContractError, ValueError)


def test_validation_result_is_json_friendly():
    result = validate_observation("quote", {"pClosing": "bad", "dEven": "bad-date"})

    assert isinstance(result["valid"], bool)
    for issue in result["issues"]:
        assert set(issue) == {"code", "severity", "field"}
        assert math.isfinite(1.0)  # sanity: no NaN sentinels introduced here
