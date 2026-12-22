import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stage02_catalog_sync_code107 import summarize_rows


def test_counts_all_reference_ids_without_collapsing():
    rows = [
        {"reference_id": "01.2.1.004", "implementation_key": "VWMA", "implementation_status": "implemented"},
        {"reference_id": "01.2.4.013", "implementation_key": "VWMA", "implementation_status": "implemented"},
        {"reference_id": "01.2.6.014", "implementation_key": None, "implementation_status": "not_implemented"},
    ]
    s = summarize_rows(rows)
    assert s["reference_count"] == 3
    assert s["unique_implementation_keys"] == 1
    assert s["duplicate_implementation_keys"]["VWMA"] == ["01.2.1.004", "01.2.4.013"]


def test_keeps_two_distinct_duplicate_key_groups():
    rows = [
        {"reference_id": "01.2.1.004", "implementation_key": "VWMA", "implementation_status": "implemented"},
        {"reference_id": "01.2.4.013", "implementation_key": "VWMA", "implementation_status": "implemented"},
        {"reference_id": "01.2.4.022", "implementation_key": "VOLUME_DELTA", "implementation_status": "implemented"},
        {"reference_id": "01.2.6.003", "implementation_key": "VOLUME_DELTA", "implementation_status": "implemented"},
    ]
    s = summarize_rows(rows)
    assert set(s["duplicate_implementation_keys"]) == {"VWMA", "VOLUME_DELTA"}


def test_counts_not_implemented_separately():
    rows = [
        {"reference_id": "a", "implementation_key": "SMA", "implementation_status": "implemented"},
        {"reference_id": "b", "implementation_key": None, "implementation_status": "not_implemented"},
    ]
    assert summarize_rows(rows)["status_counts"] == {"implemented": 1, "not_implemented": 1}


def test_no_duplicate_group_for_unique_keys():
    rows = [
        {"reference_id": "a", "implementation_key": "SMA", "implementation_status": "implemented"},
        {"reference_id": "b", "implementation_key": "EMA", "implementation_status": "implemented"},
    ]
    assert summarize_rows(rows)["duplicate_implementation_keys"] == {}


def test_null_implementation_key_is_not_counted_as_unique():
    rows = [{"reference_id": "iceberg", "implementation_key": None, "implementation_status": "not_implemented"}]
    s = summarize_rows(rows)
    assert s["unique_implementation_keys"] == 0
    assert s["reference_count"] == 1
