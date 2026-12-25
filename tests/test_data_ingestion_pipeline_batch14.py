import copy

import pytest

from src.core.market_data_contracts import MarketDataContractService
from src.data.ingestion_pipeline import (
    IngestionEnvelopeError,
    capture_source_response,
    persist_staged_batch,
    replay_source_capture,
    stage_source_capture,
)


def valid_row(index=1):
    return {
        "insCode": f"INS-{index}",
        "ts": "2026-01-02T10:00:00+03:30",
        "o": 100.0,
        "h": 110.0,
        "l": 95.0,
        "c": 105.0,
        "v": 1000.0,
        "priceUnit": "IRR",
        "volumeUnit": "share",
        "currency": "IRR",
        "adjustment": "unknown",
    }


MAPPING = {
    "instrument_id": "insCode",
    "observed_at": "ts",
    "open": "o",
    "high": "h",
    "low": "l",
    "close": "c",
    "volume": "v",
    "price_unit": "priceUnit",
    "volume_unit": "volumeUnit",
    "currency": "currency",
    "adjustment_status": "adjustment",
}


def capture(payload):
    return capture_source_response(
        source_id="provider-alpha",
        endpoint="https://api.example.test/v1/history?token=secret",
        fetched_at="2026-01-02T10:05:00+03:30",
        payload=payload,
        request_params={"api_key": "do-not-store", "interval": "1d"},
    )


def test_capture_envelope_hashes_payload_and_redacts_secrets():
    envelope = capture({"rows": [valid_row()]})
    assert envelope["status"] == "captured"
    assert "?" not in envelope["endpoint"]
    assert envelope["request_params"]["api_key"] == "[REDACTED]"
    assert envelope["request_params"]["interval"] == "1d"
    assert len(envelope["payload_hash"]) == 64
    assert envelope["fetched_at"] == "2026-01-02T06:35:00+00:00"


def test_capture_rejects_bad_time_non_json_oversize_and_http_errors():
    with pytest.raises(IngestionEnvelopeError, match="timezone"):
        capture_source_response(
            source_id="s", endpoint="https://example.test/data",
            fetched_at="2026-01-02T10:00:00", payload={"a": 1},
        )
    with pytest.raises(IngestionEnvelopeError, match="finite JSON"):
        capture_source_response(
            source_id="s", endpoint="https://example.test/data",
            fetched_at="2026-01-02T10:00:00Z", payload={"a": float("nan")},
        )
    too_large = capture_source_response(
        source_id="s", endpoint="https://example.test/data",
        fetched_at="2026-01-02T10:00:00Z", payload={"rows": [valid_row()]},
        response_bytes=999999, max_response_bytes=10,
    )
    assert too_large["status"] == "rejected"
    assert "response_exceeds_size_limit" in too_large["issues"]
    failed = capture_source_response(
        source_id="s", endpoint="https://example.test/data",
        fetched_at="2026-01-02T10:00:00Z", payload={"error": "no"},
        http_status=503,
    )
    assert failed["status"] == "rejected"


def test_staging_accepts_explicit_mapping_and_quarantines_invalid_rows():
    bad = valid_row(2)
    bad["v"] = True
    envelope = capture({"rows": [valid_row(1), bad, "not-an-object"]})
    staged = stage_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="tsetmc-daily-v1",
        record_path="rows",
    )
    assert staged["status"] == "partial"
    assert staged["received_count"] == 3
    assert staged["staged_count"] == 1
    assert staged["quarantined_count"] == 2
    assert staged["staged_records"][0]["instrument_id"] == "INS-1"
    assert staged["staged_records"][0]["observed_at"] == "2026-01-02T06:30:00+00:00"
    assert staged["staged_records"][0]["quality_status"] == "valid"
    assert staged["source_payload_preserved"] is True
    assert staged["missing_metadata_inferred"] is False


def test_replay_is_deterministic_and_detects_tampering():
    envelope = capture({"rows": [valid_row()]})
    first = stage_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
    )
    second = replay_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
    )
    assert first == second
    tampered = copy.deepcopy(envelope)
    tampered["payload"]["rows"][0]["c"] = 999
    with pytest.raises(IngestionEnvelopeError, match="hash mismatch"):
        replay_source_capture(
            tampered, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
        )


def test_rejected_capture_cannot_be_staged():
    envelope = capture_source_response(
        source_id="s", endpoint="https://example.test/data",
        fetched_at="2026-01-02T10:00:00Z", payload={"rows": [valid_row()]},
        content_type="text/html",
    )
    with pytest.raises(IngestionEnvelopeError, match="successfully captured"):
        stage_source_capture(envelope, field_mapping=MAPPING, mapping_version="v1")


def test_persistence_requires_injected_existing_contract_gateway():
    envelope = capture({"rows": [valid_row()]})
    staged = stage_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
    )

    class Gateway:
        def __init__(self):
            self.records = []
        def ingest_record(self, record):
            self.records.append(record)
            return {"status": "inserted", "record_hash": "hash"}

    gateway = Gateway()
    result = persist_staged_batch(staged, contract_service=gateway)
    assert result["status"] == "completed"
    assert result["attempted"] == 1
    assert len(gateway.records) == 1
    assert gateway.records[0]["raw_payload"] == valid_row()

    with pytest.raises(TypeError):
        persist_staged_batch(staged, contract_service=object())



def test_staging_metadata_and_quality_warnings_survive_canonical_validation():
    row = valid_row()
    row.pop("priceUnit")
    row.pop("volumeUnit")
    envelope = capture({"rows": [row]})
    staged = stage_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="tsetmc-daily-v2",
        record_path="rows",
    )
    item = staged["staged_records"][0]
    assert item["quality_status"] == "warning"
    assert "price_unit_unknown" in item["quality_issues"]

    contract = object.__new__(MarketDataContractService)
    validated = contract.validate_record(item)
    assert validated["quality_status"] == "warning"
    assert "price_unit_unknown" in validated["issues"]
    assert validated["normalized"]["ingestion_metadata"] == {
        "mapping_version": "tsetmc-daily-v2",
        "capture_hash": envelope["payload_hash"],
        "record_index": 0,
    }
    assert validated["raw_json"]


def test_persistence_reports_partial_rows_without_claiming_atomic_batch():
    envelope = capture({"rows": [valid_row(1), valid_row(2)]})
    staged = stage_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
    )

    class PartialGateway:
        def __init__(self):
            self.calls = 0
        def ingest_record(self, record):
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("fixture failure")
            return {"status": "inserted"}

    result = persist_staged_batch(staged, contract_service=PartialGateway())
    assert result["status"] == "partial"
    assert result["inserted"] == 1
    assert result["failed"] == 1
    assert result["transaction_scope"] == "per_record_idempotent_commits"



def test_staging_rejects_reserved_mapping_targets_and_empty_collections():
    envelope = capture({"rows": [valid_row()]})
    with pytest.raises(IngestionEnvelopeError, match="supported canonical fields"):
        stage_source_capture(
            envelope,
            field_mapping={**MAPPING, "source_id": "sourceOverride"},
            mapping_version="v1",
            record_path="rows",
        )
    empty = capture({"rows": []})
    with pytest.raises(IngestionEnvelopeError, match="no records"):
        stage_source_capture(
            empty, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
        )


def test_request_secret_redaction_is_recursive():
    envelope = capture_source_response(
        source_id="s", endpoint="https://example.test/data",
        fetched_at="2026-01-02T10:00:00Z", payload={"a": 1},
        request_params={"headers": {"Authorization": "Bearer abc"}, "filters": {"period": "1d"}},
    )
    assert envelope["request_params"]["headers"]["Authorization"] == "[REDACTED]"
    assert envelope["request_params"]["filters"]["period"] == "1d"



def test_capture_integrity_hash_detects_source_metadata_tampering():
    envelope = capture({"rows": [valid_row()]})
    tampered = copy.deepcopy(envelope)
    tampered["source_id"] = "other-provider"
    with pytest.raises(IngestionEnvelopeError, match="envelope integrity hash"):
        stage_source_capture(
            tampered, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
        )



def test_invalid_adjustment_and_unit_types_are_quarantined():
    row = valid_row()
    row["adjustment"] = "guess-adjusted"
    row["priceUnit"] = {"unit": "IRR"}
    envelope = capture({"rows": [row]})
    staged = stage_source_capture(
        envelope, field_mapping=MAPPING, mapping_version="v1", record_path="rows"
    )
    assert staged["staged_count"] == 0
    assert staged["quarantined_count"] == 1
    assert "price_unit_invalid_type" in staged["quarantine"][0]["reason_codes"]



def test_capture_and_staging_enforce_hard_upper_limits():
    with pytest.raises(IngestionEnvelopeError, match="1..67108864"):
        capture_source_response(
            source_id="s", endpoint="https://example.test/data",
            fetched_at="2026-01-02T10:00:00Z", payload={"a": 1},
            max_response_bytes=64 * 1024 * 1024 + 1,
        )
