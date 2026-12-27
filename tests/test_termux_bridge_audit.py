from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "termux_bridge" / "behzad_bridge.py"
SPEC = importlib.util.spec_from_file_location("behzad_bridge_audit_test", SOURCE)
BRIDGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BRIDGE)


def test_task_audit_counts_ascii_numbered_240_items_only():
    task_lines = [f"{i}. Task {i}" for i in range(1, 241)]
    persian_digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    rule_lines = [
        f"{str(i).translate(persian_digits)}. قانون اجرایی {i}"
        for i in range(1, 12)
    ]
    content = "\n".join(task_lines + ["", "## ۱۹. قوانین اجرا"] + rule_lines)

    ids = BRIDGE.extract_task_ids(content)

    assert len(ids) == 240
    assert len(set(ids)) == 240
    assert ids == list(range(1, 241))


def test_task_audit_detects_missing_ascii_task_id():
    task_lines = [f"{i}. Task {i}" for i in range(1, 241) if i != 17]
    content = "\n".join(task_lines)

    ids = BRIDGE.extract_task_ids(content)

    assert len(ids) == 239
    assert 17 not in ids


def test_task_audit_detects_duplicate_ascii_task_id():
    task_lines = [f"{i}. Task {i}" for i in range(1, 241)]
    task_lines.append("17. Duplicate")
    ids = BRIDGE.extract_task_ids("\n".join(task_lines))

    assert len(ids) == 241
    assert ids.count(17) == 2


def test_stage08_profile_summary_reports_read_only_and_aggregate_fields_only():
    report = {
        "status": "SOURCE_PRESENT_MAPPING_REVIEW_REQUIRED",
        "observation_count": 12,
        "source_group_count": 2,
        "history_record_count": 450,
        "read_only": True,
        "writes_performed": False,
        "training_performed": False,
        "training_eligible": False,
        "target_selection": "NOT_INFERRED",
        "integrity_check_performed": False,
        "synthetic_data_used": False,
        "raw_payload_example": "must not be forwarded",
        "daily_history": {
            "table_available": True,
            "read_only": True,
            "field_coverage": {"close_price": {"coverage": 1.0}},
            "quality_status_distribution": [{"value": "accepted", "row_count": 450}],
            "adjustment_status_distribution": [{"value": "unknown", "row_count": 450}],
            "groups": [{"instrument_id": "ID-1"}],
        },
    }

    summary = BRIDGE.stage08_profile_summary(report)

    assert summary["read_only"] is True
    assert summary["writes_performed"] is False
    assert summary["training_performed"] is False
    assert summary["training_eligible"] is False
    assert summary["observation_count"] == 12
    assert summary["history_record_count"] == 450
    assert "raw_payload_example" not in summary
    assert "instrument_id" not in str(summary)


def test_stage08_profile_summary_does_not_claim_read_only_when_writes_reported():
    report = {
        "read_only": True,
        "writes_performed": True,
        "daily_history": {"read_only": True},
    }

    summary = BRIDGE.stage08_profile_summary(report)

    assert summary["read_only"] is False


def test_stage08_profile_rejects_unapproved_project_path():
    try:
        BRIDGE.stage08_profile(Path("/tmp/not-the-approved-project"))
    except RuntimeError as exc:
        assert "PROJECT_PATH_NOT_ALLOWLISTED" in str(exc)
    else:
        raise AssertionError("unapproved project path must be rejected")


def test_git_blob_sha_matches_git_object_format():
    assert BRIDGE.git_blob_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"
