import pytest

from src.data.canonicalization import normalize_financial_value
from src.data.feature_schema import build_feature_schema, compare_feature_schemas
from src.data.feature_snapshot import select_point_in_time_records
from src.data.feature_store import InMemoryFeatureStore
from src.data.quality_profile import assess_data_quality


def quality_record(instrument="INS-1", observed="2026-12-25T10:00:00Z"):
    return {
        "instrument_id": instrument,
        "source_id": "provider-verified",
        "observed_at": observed,
        "close": 120.5,
        "volume": 1000,
        "raw_hash": "a" * 64,
        "capture_hash": "b" * 64,
    }


def pit_record(value, published, received, processed):
    return {
        "instrument_id": "INS-1",
        "feature_name": "revenue",
        "value": value,
        "unit": "IRR",
        "currency": "IRR",
        "published_at": published,
        "received_at": received,
        "processed_at": processed,
        "source_id": "codal-source",
    }


def test_quality_profile_scores_dimensions_and_quarantines_duplicate_rows():
    records = [quality_record()]
    accepted = assess_data_quality(
        records,
        required_fields=["instrument_id", "source_id", "observed_at", "close", "raw_hash"],
        key_fields=["instrument_id", "observed_at"],
        numeric_fields=["close", "volume"],
        now="2026-12-25T11:00:00Z",
        freshness_sla_hours=24,
    )
    assert accepted["status"] == "ACCEPTED"
    assert accepted["dimensions"]["completeness"] == 1.0
    assert accepted["dimensions"]["lineage_completeness"] == 1.0
    assert accepted["staged_count"] == 1

    duplicated = assess_data_quality(
        [quality_record(), quality_record()],
        required_fields=["instrument_id", "source_id", "observed_at", "close", "raw_hash"],
        key_fields=["instrument_id", "observed_at"],
        numeric_fields=["close", "volume"],
        now="2026-12-25T11:00:00Z",
    )
    assert duplicated["status"] == "BLOCKED"
    assert "duplicate_record_key" in duplicated["quarantine"][0]["reason_codes"]


def test_quality_profile_rejects_nonfinite_values_and_future_timestamps():
    row = quality_record(observed="2026-12-25T12:00:00Z")
    row["close"] = float("nan")
    result = assess_data_quality(
        [row],
        required_fields=["instrument_id", "source_id", "observed_at", "close", "raw_hash"],
        key_fields=["instrument_id", "observed_at"],
        numeric_fields=["close"],
        now="2026-12-25T11:00:00Z",
    )
    assert result["status"] == "BLOCKED"
    reasons = result["quarantine"][0]["reason_codes"]
    assert "observed_at_in_future" in reasons
    assert "numeric_non_finite:close" in reasons


def test_financial_normalization_preserves_currency_and_point_in_time_availability():
    result = normalize_financial_value(
        12.5, currency="IRR", unit="rial", scale=1000,
        period_start="2026-01-01T00:00:00Z",
        period_end="2026-03-31T23:59:59Z",
        published_at="2026-04-15T08:00:00Z",
        received_at="2026-04-15T08:05:00Z",
        processed_at="2026-04-15T08:10:00Z",
        source_id="codal", source_document_id="doc-1",
    )
    assert result["normalized_amount"] == 12500
    assert result["currency"] == "IRR"
    assert result["available_at"] == "2026-04-15T08:10:00+00:00"
    assert result["currency_conversion"] == "not_performed"
    with pytest.raises(ValueError, match="timezone"):
        normalize_financial_value(
            1, currency="IRR", unit="rial", scale=1,
            period_start="2026-01-01T00:00:00",
            period_end="2026-01-31T00:00:00Z",
            published_at="2026-02-01T00:00:00Z",
        )


def test_feature_schema_additive_compatibility_and_breaking_change():
    v1 = build_feature_schema(
        "market-features", "1.0",
        [{"name": "revenue", "dtype": "float", "unit": "IRR"}],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    v2 = build_feature_schema(
        "market-features", "1.1",
        [
            {"name": "revenue", "dtype": "float", "unit": "IRR"},
            {"name": "profit", "dtype": "float", "unit": "IRR"},
        ],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    additive = compare_feature_schemas(v1, v2)
    assert additive["compatible"] is True
    assert additive["added_features"] == ["profit"]

    breaking = build_feature_schema(
        "market-features", "2.0",
        [{"name": "revenue", "dtype": "float", "unit": "USD"}],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    assert compare_feature_schemas(v1, breaking)["compatible"] is False


def test_point_in_time_snapshot_excludes_future_information():
    records = [
        pit_record(
            100, "2026-12-25T08:00:00Z",
            "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z",
        ),
        pit_record(
            150, "2026-12-25T12:00:00Z",
            "2026-12-25T12:05:00Z", "2026-12-25T12:10:00Z",
        ),
    ]
    snapshot = select_point_in_time_records(
        records, as_of="2026-12-25T11:00:00Z"
    )
    assert snapshot["status"] == "READY"
    assert len(snapshot["records"]) == 1
    assert snapshot["records"][0]["value"] == 100
    assert snapshot["excluded_count"] == 1
    assert snapshot["future_records_used"] is False


def test_point_in_time_snapshot_blocks_same_time_conflicts_and_naive_time():
    records = [
        pit_record(100, "2026-12-25T08:00:00Z", "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z"),
        pit_record(101, "2026-12-25T08:00:00Z", "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z"),
    ]
    conflict = select_point_in_time_records(records, as_of="2026-12-25T11:00:00Z")
    assert conflict["status"] == "BLOCKED"
    assert conflict["conflict_count"] == 1

    naive = pit_record(100, "2026-12-25T08:00:00", "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z")
    blocked = select_point_in_time_records([naive], as_of="2026-12-25T11:00:00Z")
    assert blocked["status"] == "BLOCKED"
    assert blocked["quarantine"][0]["reason"] == "published_at timezone is required"


def test_feature_store_registers_schema_and_only_stores_verified_pit_snapshot():
    schema = build_feature_schema(
        "market-features", "1.0",
        [{"name": "revenue", "dtype": "float", "unit": "IRR"}],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    snapshot = select_point_in_time_records(
        [pit_record(100, "2026-12-25T08:00:00Z", "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z")],
        as_of="2026-12-25T11:00:00Z",
    )
    store = InMemoryFeatureStore()
    assert store.register_schema(schema)["status"] == "registered"
    stored = store.write_snapshot(snapshot, schema_id="market-features", version="1.0")
    assert stored["status"] == "stored_in_memory"
    found = store.latest_as_of(
        instrument_id="INS-1", as_of="2026-12-26T00:00:00Z",
        schema_id="market-features", version="1.0",
    )
    assert found["snapshot"]["records"][0]["value"] == 100
    duplicate = store.write_snapshot(snapshot, schema_id="market-features", version="1.0")
    assert duplicate["status"] == "duplicate"


def test_feature_store_rejects_snapshot_tampering_and_breaking_schema():
    schema = build_feature_schema(
        "market-features", "1.0",
        [{"name": "revenue", "dtype": "float", "unit": "IRR"}],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    snapshot = select_point_in_time_records(
        [pit_record(100, "2026-12-25T08:00:00Z", "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z")],
        as_of="2026-12-25T11:00:00Z",
    )
    store = InMemoryFeatureStore()
    store.register_schema(schema)
    tampered = {**snapshot, "records": [{**snapshot["records"][0], "value": 999}]}
    with pytest.raises(ValueError, match="hash does not match"):
        store.write_snapshot(tampered, schema_id="market-features", version="1.0")

    breaking = build_feature_schema(
        "market-features", "2.0",
        [{"name": "revenue", "dtype": "float", "unit": "USD"}],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    with pytest.raises(ValueError, match="breaking"):
        store.register_schema(breaking)



def test_feature_store_rejects_tampered_schema_hash_and_missing_identity():
    schema = build_feature_schema(
        "market-features", "1.0",
        [{"name": "revenue", "dtype": "float", "unit": "IRR"}],
        availability_basis="max(published_at,received_at,processed_at)",
    )
    tampered_schema = {**schema, "features": [{"name": "revenue", "dtype": "float", "unit": "USD"}]}
    store = InMemoryFeatureStore()
    with pytest.raises(ValueError, match="schema hash"):
        store.register_schema(tampered_schema)

    missing_identity = pit_record(
        100, "2026-12-25T08:00:00Z", "2026-12-25T08:05:00Z", "2026-12-25T08:10:00Z"
    )
    missing_identity["instrument_id"] = None
    blocked = select_point_in_time_records([missing_identity], as_of="2026-12-25T11:00:00Z")
    assert blocked["status"] == "BLOCKED"
    assert blocked["quarantine"][0]["reason"] == "identity_fields_missing"
