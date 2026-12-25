import copy

import pytest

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
