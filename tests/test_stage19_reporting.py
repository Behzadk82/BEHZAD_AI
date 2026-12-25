import pytest
from src.reporting.provenance import validate_provenance,canonical_hash

def src(): return [{'source_id':'codal','retrieved_at':'2026-12-01T10:00:00Z','data_timestamp':'2026-11-30T00:00:00Z','query_or_record_ref':'letter-123'}]
def test_provenance_requires_traceability(): assert validate_provenance(src())['valid']
def test_missing_source_timestamp_rejected(): assert not validate_provenance([{'source_id':'x'}])['valid']
def test_hash_is_deterministic(): assert canonical_hash({'b':2,'a':1})==canonical_hash({'a':1,'b':2})
def test_non_json_nan_rejected():
 with pytest.raises(ValueError): canonical_hash({'x':float('nan')})


def test_provenance_requires_timezone_aware_timestamps():
    source = src()[0]
    source["retrieved_at"] = "2026-12-01T10:00:00"
    result = validate_provenance([source])
    assert not result["valid"]
    assert "0:INVALID_retrieved_at" in result["issues"]


def test_invalid_provenance_record_is_reported_not_raised():
    result = validate_provenance(["not-an-object"])
    assert not result["valid"]
    assert result["issues"] == ["0:INVALID_SOURCE_RECORD"]


def test_reporting_repository_uses_read_only_version_lookup(tmp_path):
    from pathlib import Path
    from unittest.mock import patch
    from src.core.database import Database
    from src.reporting.repository import ReportingRepository

    root = Path(__file__).resolve().parents[1]
    db = Database(tmp_path / "reports.sqlite3")
    db.initialize(root / "database" / "schema")
    repository = ReportingRepository(db)
    with patch.object(Database, "execute", side_effect=AssertionError("write-capable lookup used")):
        result = repository.save_version("19.1.1", "Daily market", {"sections": {}}, src())
    assert result["version"] == 1
    assert result["status"] == "PROVENANCE_VALIDATED"


def test_reporting_schedule_reads_are_read_only_and_timestamps_are_aware(tmp_path):
    from pathlib import Path
    from unittest.mock import patch
    from src.core.database import Database
    from src.reporting.repository import ReportingRepository

    root = Path(__file__).resolve().parents[1]
    db = Database(tmp_path / "schedules.sqlite3")
    db.initialize(root / "database" / "schema")
    repository = ReportingRepository(db)
    with pytest.raises(ValueError):
        repository.add_schedule("19.1.1", "DAILY", next_run_at="2026-12-25T10:00:00")
    repository.add_schedule(
        "19.1.1", "DAILY", timezone_name="Asia/Tehran",
        next_run_at="2026-12-25T10:00:00+03:30",
    )
    with patch.object(Database, "execute", side_effect=AssertionError("write-capable read path used")):
        due = repository.due_schedules("2026-12-25T07:00:00+00:00")
    assert len(due) == 1
