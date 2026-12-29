"""Tests for the stage acceptance verifier (tools/stage_acceptance.py).

The verifier is the evidence gate for every stage, so its own behaviour must be
pinned: wrong stage selection, silent database writes or an optimistic verdict
would all corrupt project status reporting.
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "stage_acceptance", ROOT / "tools" / "stage_acceptance.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("01", "1"),
        (1, "1"),
        ("1", "1"),
        (" 09 ", "9"),
        ("19", "19"),
        (None, ""),
        ("", ""),
        ("stage-08", "8"),
        ("0", "0"),
    ],
)
def test_normalize_stage(value, expected):
    assert MODULE.normalize_stage(value) == expected


def test_stage_selection_matches_registry_entries():
    capabilities, registry, excluded = MODULE.load_stage_capabilities("01")

    assert capabilities, "expected registered stage 01 capabilities"
    assert all(MODULE.normalize_stage(c.get("stage")) == "1" for c in capabilities)
    assert all(c["id"].startswith("STAGE01-") for c in capabilities)
    assert registry["project"] == "BEHZAD_AI"
    assert excluded == []


@pytest.mark.parametrize(
    "stage, expected",
    [("1", "STAGE01-"), ("01", "STAGE01-"), ("4", "STAGE04-"), ("19", "STAGE19-")],
)
def test_stage_id_prefix_is_canonical(stage, expected):
    assert MODULE.stage_id_prefix(stage) == expected


def test_batch_named_records_are_excluded_from_a_stage_run(tmp_path, monkeypatch):
    registry = {
        "project": "BEHZAD_AI",
        "capabilities": [
            {"id": "STAGE04-CANONICAL", "stage": "04"},
            {"id": "BATCH14-RAW-SOURCE-CAPTURE", "stage": "04"},
        ],
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    monkeypatch.setattr(MODULE, "REGISTRY", path)

    capabilities, _registry, excluded = MODULE.load_stage_capabilities("4")

    assert [c["id"] for c in capabilities] == ["STAGE04-CANONICAL"]
    assert [c["id"] for c in excluded] == ["BATCH14-RAW-SOURCE-CAPTURE"]
    assert "STAGE04-" in excluded[0]["reason"]


def test_excluded_records_are_reported_in_the_markdown():
    report = {
        "stage": "4",
        "generated_at_utc": "2026-12-27T00:00:00+00:00",
        "capabilities": [],
        "excluded_capabilities": [
            {"id": "BATCH14-X", "declared_stage": "04", "reason": "identifier does not use the STAGE04- family"}
        ],
        "summary": {
            "capability_count": 0,
            "verdict_counts": {},
            "capabilities_without_unit_evidence": [],
            "stage_verdict": "NO_CAPABILITIES_REGISTERED",
            "stage_completion_claimed": False,
            "open_gates": [],
            "database": None,
        },
    }

    text = MODULE.render_markdown(report)

    assert "BATCH14-X" in text
    assert "رکوردهای خارج‌شده از این مرحله" in text


def test_sha256_file_is_stable_and_absent_safe(tmp_path):
    sample = tmp_path / "sample.bin"
    sample.write_bytes(b"BEHZAD_AI")

    first = MODULE.sha256_file(sample)
    second = MODULE.sha256_file(sample)

    assert first == second
    assert first is not None and len(first) == 64
    assert MODULE.sha256_file(tmp_path / "missing.bin") is None


def test_database_inspection_is_read_only_and_reports_health(tmp_path):
    db_path = tmp_path / "central.sqlite3"
    connection = sqlite3.connect(db_path)
    connection.executescript(
        """
        CREATE TABLE parent (id INTEGER PRIMARY KEY);
        CREATE TABLE child (
            id INTEGER PRIMARY KEY,
            parent_id INTEGER REFERENCES parent(id)
        );
        INSERT INTO parent (id) VALUES (1);
        INSERT INTO child (id, parent_id) VALUES (1, 1);
        """
    )
    connection.commit()
    connection.close()

    report = MODULE.inspect_database(db_path)

    assert report["exists"] is True
    assert report["sqlite_mode"] == "read-only (mode=ro)"
    assert report["integrity_check"] == "ok"
    assert report["foreign_key_violations"] == 0
    assert report["table_count"] >= 2
    assert report["writes_performed"] is False
    assert report["hash_unchanged"] is True
    assert report["hash_before"] == report["hash_after"]


def test_database_inspection_of_missing_file_is_explicit(tmp_path):
    report = MODULE.inspect_database(tmp_path / "absent.sqlite3")

    assert report["exists"] is False
    assert report["error"] == "database file not found"
    assert report["writes_performed"] is False
    assert report["integrity_check"] is None


def _capability(cid, files):
    return {"id": cid, "name": cid, "status": "IN_PROGRESS", "stage": "01", "files": files}


def test_missing_code_is_never_reported_as_verified():
    record = MODULE.evaluate_capability(
        _capability("STAGE01-FAKE", ["src/does_not_exist_xyz.py"]), run_tests=False
    )

    assert record["code_present"] is False
    assert record["verdict"] == "MISSING_CODE"


def test_capability_without_test_file_reports_no_test_evidence():
    record = MODULE.evaluate_capability(
        _capability("STAGE01-NOTESTS", ["tools/stage_acceptance.py"]), run_tests=False
    )

    assert record["code_present"] is True
    assert record["unit_test"]["result"] == "NO_TEST_EVIDENCE"
    assert record["verdict"] == "CODE_ONLY_NO_TEST_EVIDENCE"


def test_capability_with_tests_not_run_is_not_verified():
    record = MODULE.evaluate_capability(
        _capability("STAGE01-PENDING", ["src/data/contracts.py", "tests/test_data_contracts.py"]),
        run_tests=False,
    )

    assert record["unit_test"]["result"] == "NOT_RUN"
    assert record["verdict"] == "CODE_ONLY_TESTS_NOT_RUN"


def test_real_test_execution_marks_capability_unit_verified():
    record = MODULE.evaluate_capability(
        _capability("STAGE01-CONTRACTS", ["src/data/contracts.py", "tests/test_data_contracts.py"]),
        run_tests=True,
    )

    assert record["unit_test"]["result"] == "PASS"
    assert record["unit_test"]["returncode"] == 0
    assert record["verdict"] == "UNIT_VERIFIED"


def test_stage_verdict_stays_partial_when_a_capability_fails():
    records = [
        {"id": "A", "verdict": "UNIT_VERIFIED"},
        {"id": "B", "verdict": "UNIT_TEST_FAILED"},
    ]

    summary = MODULE.summarize(records, None)

    assert summary["stage_verdict"] == "PARTIAL"
    assert summary["capabilities_without_unit_evidence"] == ["B"]
    assert summary["stage_completion_claimed"] is False
    assert summary["open_gates"]


def test_summary_never_claims_stage_completion():
    summary = MODULE.summarize([{"id": "A", "verdict": "UNIT_VERIFIED"}], None)

    assert summary["stage_verdict"] == "ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED"
    assert summary["stage_completion_claimed"] is False


def test_empty_stage_is_reported_as_unregistered():
    summary = MODULE.summarize([], None)

    assert summary["stage_verdict"] == "NO_CAPABILITIES_REGISTERED"
    assert summary["stage_completion_claimed"] is False


def test_markdown_report_contains_no_completion_claim():
    records = [
        {
            "id": "STAGE01-X",
            "code_present": True,
            "unit_test": {"result": "PASS", "summary": "1 passed"},
            "verdict": "UNIT_VERIFIED",
        }
    ]
    report = {
        "stage": "1",
        "generated_at_utc": "2026-12-27T00:00:00+00:00",
        "capabilities": records,
        "summary": MODULE.summarize(records, None),
    }

    text = MODULE.render_markdown(report)

    assert "تکمیل مرحله در این گزارش اعلام نمی‌شود" in text
    assert "STAGE01-X" in text
    assert "UNIT_VERIFIED" in text


def test_cli_writes_reports_and_never_touches_database(tmp_path):
    out_dir = tmp_path / "acceptance"
    db_path = tmp_path / "absent.sqlite3"

    exit_code = MODULE.main(
        [
            "--stage",
            "01",
            "--no-tests",
            "--db",
            str(db_path),
            "--out-dir",
            str(out_dir),
        ]
    )

    assert exit_code == 1  # no test execution => not fully verified
    json_files = list(out_dir.glob("STAGE01_ACCEPTANCE_*.json"))
    md_files = list(out_dir.glob("STAGE01_ACCEPTANCE_*.md"))
    assert len(json_files) == 1 and len(md_files) == 1

    payload = json.loads(json_files[0].read_text(encoding="utf-8"))
    assert payload["stage"] == "1"
    assert payload["tests_executed"] is False
    assert payload["summary"]["stage_completion_claimed"] is False
    assert db_path.exists() is False
