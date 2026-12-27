"""Stage 19 deep acceptance tests for reporting, provenance and scheduling.

Covers ``build_report``/``validate_report``, report provenance validation and
canonical hashing, the read-only research response contract, integrated research
report assembly, and the reporting repository (versioned report storage plus
report schedule execution), with regression tests for fabricated per-character
source records, a raw ``AttributeError`` on malformed feature metadata, and
non-object reports being persisted as bare JSON scalars.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.database import Database
from src.reporting import engine as report_engine
from src.reporting.api_contract import (
    ResearchResponseContractError,
    research_snapshot_response,
)
from src.reporting.engine import REPORT_TYPES, build_report, validate_report
from src.reporting.provenance import canonical_hash, validate_provenance
from src.reporting.repository import ReportingRepository
from src.reporting.research_bundle import build_integrated_research_report

ROOT = Path(__file__).resolve().parents[1]
DAILY = "19.1.1"


def _source(**overrides):
    source = {
        "source_id": "tsetmc-fixture",
        "retrieved_at": "2026-12-01T08:00:00+00:00",
        "data_timestamp": "2026-11-30T15:30:00+03:30",
        "query_or_record_ref": "quotes/2026-11-30",
    }
    source.update(overrides)
    return source


# ---------------------------------------------------------------------------
# engine.build_report / validate_report
# ---------------------------------------------------------------------------

def test_report_catalog_holds_twelve_references():
    assert len(REPORT_TYPES) == 12
    assert REPORT_TYPES["19.1.1"] == "گزارش روزانه بازار"
    assert REPORT_TYPES["19.2.7"] == "گزارش عملکرد مدل‌های AI"
    assert len(set(REPORT_TYPES.values())) == 12


def test_build_report_sets_explicit_non_fabrication_contract():
    report = build_report("19.2.6", "  Risk report  ", {"summary": {"var": None}})
    assert report["reference_id"] == "19.2.6"
    assert report["report_type"] == "گزارش ریسک"
    assert report["title"] == "Risk report"
    assert report["sections"] == {"summary": {"var": None}}
    assert report["sources"] == []
    assert report["metadata"] == {}
    assert report["verification_status"] == "NOT_INDEPENDENTLY_VERIFIED"
    assert "no fabricated data" in report["missing_data_policy"]
    assert report["created_at_utc"].endswith("+00:00")


def test_build_report_rejects_invalid_inputs():
    with pytest.raises(ValueError, match="Unsupported report_type"):
        build_report("19.9.9", "t", {})
    for title in ["", "   ", None, 5]:
        with pytest.raises(ValueError, match="title required"):
            build_report(DAILY, title, {})
    with pytest.raises(TypeError, match="sections must be dict"):
        build_report(DAILY, "t", ["section"])
    with pytest.raises(TypeError, match="sources must be list"):
        build_report(DAILY, "t", {}, sources="source")
    with pytest.raises(TypeError, match="metadata must be dict"):
        build_report(DAILY, "t", {}, metadata=[("a", 1)])


def test_validate_report_accepts_built_report():
    report = build_report(DAILY, "Daily", {"market": {"close": None}})
    assert validate_report(report) == {"valid": True, "section_count": 1}


def test_validate_report_requires_mapping_and_fields():
    with pytest.raises(TypeError, match="report must be dict"):
        validate_report([("reference_id", DAILY)])
    report = build_report(DAILY, "Daily", {})
    for field in ("reference_id", "report_type", "title", "sections", "sources", "metadata"):
        partial = {key: value for key, value in report.items() if key != field}
        with pytest.raises(ValueError, match="Missing fields"):
            validate_report(partial)


@pytest.mark.parametrize(
    "overrides,error,message",
    [
        ({"reference_id": "19.9.9"}, ValueError, "Unknown report reference"),
        ({"title": ""}, ValueError, "report title is required"),
        ({"title": None}, ValueError, "report title is required"),
        ({"sections": []}, TypeError, "sections must be dict"),
        ({"sources": "source"}, TypeError, "sources must be list"),
        ({"metadata": []}, TypeError, "metadata must be dict"),
        ({"report_type": "anything"}, ValueError, "report_type does not match"),
    ],
)
def test_validate_report_rejects_tampered_reports(overrides, error, message):
    """Regression: mismatched type, blank title and non-list sources passed as valid."""
    report = dict(build_report(DAILY, "Daily", {}), **overrides)
    with pytest.raises(error, match=message):
        validate_report(report)


@pytest.mark.parametrize("reference_id", [["19.1.1"], 5, None, {"ref": "19.1.1"}])
def test_validate_report_rejects_non_string_reference(reference_id):
    """Regression: an unhashable reference leaked a dict-key TypeError."""
    report = dict(build_report(DAILY, "Daily", {}), reference_id=reference_id)
    with pytest.raises(ValueError, match="Unknown report reference"):
        validate_report(report)


def test_validate_report_counts_sections_only_after_validation():
    report = build_report(DAILY, "Daily", {"a": {}, "b": {}, "c": {}})
    assert validate_report(report)["section_count"] == 3


# ---------------------------------------------------------------------------
# provenance
# ---------------------------------------------------------------------------

def test_validate_provenance_accepts_complete_source():
    assert validate_provenance([_source(), _source(source_id="codal-fixture")]) == {
        "valid": True,
        "issues": [],
        "source_count": 2,
    }


def test_validate_provenance_requires_list():
    with pytest.raises(TypeError, match="sources must be a list"):
        validate_provenance({"source_id": "x"})


@pytest.mark.parametrize(
    "record,expected",
    [
        ("not-a-record", "0:INVALID_SOURCE_RECORD"),
        ({}, "0:MISSING_source_id"),
        (_source(source_id="   "), "0:MISSING_source_id"),
        (_source(data_timestamp=None), "0:MISSING_data_timestamp"),
        (_source(query_or_record_ref=7), "0:MISSING_query_or_record_ref"),
    ],
)
def test_validate_provenance_reports_missing_fields(record, expected):
    result = validate_provenance([record])
    assert result["valid"] is False
    assert expected in result["issues"]


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"retrieved_at": "2026-12-01T08:00:00"}, "0:INVALID_retrieved_at"),
        ({"data_timestamp": "yesterday"}, "0:INVALID_data_timestamp"),
    ],
)
def test_validate_provenance_requires_aware_timestamps(overrides, expected):
    result = validate_provenance([_source(**overrides)])
    assert result["valid"] is False
    assert expected in result["issues"]


def test_validate_provenance_flags_wrong_type_once():
    """Regression: a non-string timestamp was both missing and invalid."""
    result = validate_provenance([_source(retrieved_at=0)])
    assert result["issues"] == ["0:MISSING_retrieved_at"]


def test_validate_provenance_indexes_each_bad_record():
    result = validate_provenance([_source(), None, _source(retrieved_at="nope")])
    assert result["source_count"] == 3
    assert "1:INVALID_SOURCE_RECORD" in result["issues"]
    assert "2:INVALID_retrieved_at" in result["issues"]


def test_canonical_hash_matches_known_sha256_vector():
    assert canonical_hash({"b": 1, "a": [1, 2]}) == (
        "94a786c3662bc7beeb598efa7d8cb58d7bea25d6c275ea9785a0230ff1f8c2ba"
    )
    assert canonical_hash({"a": [1, 2], "b": 1}) == canonical_hash({"b": 1, "a": [1, 2]})
    assert canonical_hash({"a": 1}) != canonical_hash({"a": 2})


def test_canonical_hash_keeps_non_ascii_literal():
    assert canonical_hash({"نام": "گزارش"}) == canonical_hash({"نام": "گزارش"})
    assert canonical_hash({"نام": "گزارش"}) != canonical_hash({"نام": "تقریر"})


def test_canonical_hash_rejects_non_finite_values():
    with pytest.raises(ValueError):
        canonical_hash({"value": float("nan")})


# ---------------------------------------------------------------------------
# api_contract
# ---------------------------------------------------------------------------

def _snapshot(**overrides):
    snapshot = {
        "schema_version": "1.0",
        "snapshot_id": "snap-1",
        "instrument_id": "IRO1FOLD0001",
        "as_of": "2026-12-01T00:00:00+00:00",
        "report": {"title": "Daily"},
        "coverage": {"available_components": 1, "total_components": 2},
        "order_execution": False,
        "scope": "research_analysis_backtesting_and_paper_simulation_only",
    }
    snapshot.update(overrides)
    return snapshot


def test_research_snapshot_response_wraps_in_read_only_envelope():
    envelope = research_snapshot_response(_snapshot())
    assert envelope["schema_version"] == "1.0"
    assert envelope["data"]["snapshot_id"] == "snap-1"
    assert envelope["meta"] == {
        "resource": "research_snapshot",
        "read_only": True,
        "order_execution": False,
        "verification_status": "NOT_INDEPENDENTLY_VERIFIED",
    }


def test_research_snapshot_response_requires_research_scope():
    with pytest.raises(ResearchResponseContractError, match="explicitly disable order execution"):
        research_snapshot_response(_snapshot(order_execution=True))
    with pytest.raises(ResearchResponseContractError, match="explicitly disable order execution"):
        research_snapshot_response(_snapshot(order_execution=None))
    with pytest.raises(ResearchResponseContractError, match="unsupported research response scope"):
        research_snapshot_response(_snapshot(scope="live_trading"))
    with pytest.raises(ResearchResponseContractError, match="snapshot must be an object"):
        research_snapshot_response(["snap"])


@pytest.mark.parametrize(
    "field",
    ["schema_version", "snapshot_id", "instrument_id", "as_of", "report", "coverage"],
)
def test_research_snapshot_response_requires_fields(field):
    snapshot = _snapshot()
    del snapshot[field]
    with pytest.raises(ResearchResponseContractError, match="missing required fields"):
        research_snapshot_response(snapshot)


def test_research_snapshot_response_rejects_non_finite_payload():
    with pytest.raises(ResearchResponseContractError, match="finite JSON-compatible values"):
        research_snapshot_response(_snapshot(report={"close": float("nan")}))
    with pytest.raises(ResearchResponseContractError, match="finite JSON-compatible values"):
        research_snapshot_response(_snapshot(report={"close": {1, 2}}))


def test_research_snapshot_response_preserves_declared_verification_status():
    envelope = research_snapshot_response(_snapshot(verification_status="VERIFIED_BY_SOURCE"))
    assert envelope["meta"]["verification_status"] == "VERIFIED_BY_SOURCE"


# ---------------------------------------------------------------------------
# research_bundle
# ---------------------------------------------------------------------------

def _bundle(**overrides):
    arguments = {
        "instrument_id": "IRO1FOLD0001",
        "as_of": "2026-12-01T09:30:00+03:30",
        "title": "Integrated research",
    }
    arguments.update(overrides)
    return build_integrated_research_report(**arguments)


def _model_evaluation(**overrides):
    evaluation = {
        "instrument_id": "IRO1FOLD0001",
        "evaluation_scope": "out_of_sample_chronological_holdout",
        "split": {"leakage_guard": True},
    }
    evaluation.update(overrides)
    return evaluation


def test_bundle_without_inputs_stays_explicitly_awaiting_data():
    result = _bundle()
    report = result["report"]
    assert report["reference_id"] == "19.2.7"
    assert report["metadata"]["instrument_id"] == "IRO1FOLD0001"
    assert report["metadata"]["as_of"] == "2026-12-01T06:00:00+00:00"
    assert report["metadata"]["available_component_count"] == 0
    assert report["metadata"]["component_count"] == 4
    assert report["metadata"]["coverage_ratio"] == 0.0
    assert report["metadata"]["order_execution"] is False
    assert report["metadata"]["investment_recommendation"] is False
    assert result["coverage"]["missing_or_rejected_components"] == [
        "market_indicators",
        "fundamental_features",
        "model_evaluation",
        "event_study",
    ]
    assert result["verification_status"] == "NOT_INDEPENDENTLY_VERIFIED"
    assert validate_report(report)["valid"] is True


def test_bundle_accepts_chronological_out_of_sample_model_evaluation():
    result = _bundle(model_evaluation=_model_evaluation())
    section = result["report"]["sections"]["model_evaluation"]
    assert section["status"] == "available"
    assert result["report"]["metadata"]["coverage_ratio"] == pytest.approx(0.25)
    assert section["issues"] == []
    assert "model_evaluation" not in result["coverage"]["missing_or_rejected_components"]


@pytest.mark.parametrize(
    "evaluation",
    [
        {"instrument_id": "IRO1FOLD0001", "evaluation_scope": "in_sample", "split": {"leakage_guard": True}},
        {"instrument_id": "IRO1FOLD0001", "evaluation_scope": "out_of_sample_chronological_holdout"},
        {
            "instrument_id": "IRO1FOLD0001",
            "evaluation_scope": "out_of_sample_chronological_holdout",
            "split": {"leakage_guard": False},
        },
        {
            "instrument_id": "IRO1FOLD0001",
            "evaluation_scope": "out_of_sample_chronological_holdout",
            "leakage_guard": False,
        },
    ],
)
def test_bundle_rejects_model_evaluation_without_oos_and_leakage_guard(evaluation):
    result = _bundle(model_evaluation=evaluation)
    section = result["report"]["sections"]["model_evaluation"]
    assert section["status"] == "not_oos_accepted"
    assert "model_evaluation_requires_chronological_oos_and_leakage_guard" in section["issues"]
    assert "model_evaluation" in result["coverage"]["missing_or_rejected_components"]


def test_bundle_requires_non_causal_explainability_labelling():
    result = _bundle(model_explainability={"instrument_id": "IRO1FOLD0001", "interpretation": "drivers"})
    section = result["report"]["sections"]["model_explainability"]
    assert section["status"] == "limited_interpretation"
    assert "feature_importance_must_be_labeled_non_causal" in section["issues"]

    accepted = _bundle(
        model_explainability={"instrument_id": "IRO1FOLD0001", "interpretation": "association, not causal"}
    )
    assert accepted["report"]["sections"]["model_explainability"]["status"] == "available"


def test_bundle_rejects_cross_instrument_payloads():
    result = _bundle(market_snapshot={"instrument_id": "OTHER"}, event_study_snapshot={"dataset": {"instrument_id": "OTHER"}})
    assert result["report"]["sections"]["market_indicators"]["status"] == "identity_mismatch"
    assert result["report"]["sections"]["event_study"]["status"] == "identity_mismatch"
    assert result["report"]["metadata"]["coverage_ratio"] == 0.0


def test_bundle_flags_non_object_payloads():
    result = _bundle(fundamental_snapshot=["rows"])
    section = result["report"]["sections"]["fundamental_features"]
    assert section["status"] == "invalid_payload"
    assert section["issues"] == ["fundamental_features_must_be_object"]


def test_bundle_collects_traceable_sources_from_available_components():
    result = _bundle(
        market_snapshot={
            "instrument_id": "IRO1FOLD0001",
            "source_ids": ["tsetmc-fixture", "  ", 5],
            "input_hash": "abc123",
        },
        fundamental_snapshot={
            "instrument_id": "IRO1FOLD0001",
            "feature_metadata": {
                "eps": {"source_id": "codal", "source_document_id": "doc-1", "source_row_id": "12"},
                "skip": "not-a-record",
            },
        },
    )
    sources = result["report"]["sources"]
    assert sources == [
        {
            "source_id": "tsetmc-fixture",
            "reference": "abc123",
            "source_status": "provided_by_market_snapshot",
        },
        {
            "source_id": "codal",
            "reference": "doc-1",
            "source_row_id": "12",
            "source_status": "provided_by_point_in_time_fundamental_feature",
        },
    ]
    assert result["report"]["metadata"]["coverage_ratio"] == pytest.approx(0.5)


def test_bundle_does_not_fabricate_sources_from_string_source_ids():
    """Regression: a string source_ids produced one bogus source per character."""
    result = _bundle(market_snapshot={"instrument_id": "IRO1FOLD0001", "source_ids": "TSE"})
    assert result["report"]["sources"] == []
    assert "market_indicators_source_ids_must_be_a_list" in result["report"]["metadata"]["consistency_issues"]


def test_bundle_survives_malformed_feature_metadata():
    """Regression: a list feature_metadata raised a raw AttributeError."""
    result = _bundle(
        fundamental_snapshot={"instrument_id": "IRO1FOLD0001", "feature_metadata": [{"source_id": "x"}]}
    )
    assert result["report"]["sources"] == []
    assert (
        "fundamental_features_feature_metadata_must_be_an_object"
        in result["report"]["metadata"]["consistency_issues"]
    )
    assert validate_report(result["report"])["valid"] is True


def test_bundle_skips_untraceable_fundamental_sources():
    """Regression: features without a source identifier produced empty source records."""
    result = _bundle(
        fundamental_snapshot={
            "instrument_id": "IRO1FOLD0001",
            "feature_metadata": {
                "eps": {"source_document_id": "doc-1"},
                "rev": {"source_id": "   ", "source_document_id": "doc-2"},
                "margin": {"source_id": "codal", "source_document_id": "doc-3"},
            },
        }
    )
    assert result["report"]["sources"] == [
        {
            "source_id": "codal",
            "reference": "doc-3",
            "source_row_id": None,
            "source_status": "provided_by_point_in_time_fundamental_feature",
        }
    ]
    assert "fundamental_features_source_id_missing" in result["report"]["metadata"]["consistency_issues"]


def test_bundle_deduplicates_repeated_sources():
    result = _bundle(
        market_snapshot={"instrument_id": "IRO1FOLD0001", "source_ids": ["dup", "dup"]},
        fundamental_snapshot={
            "instrument_id": "IRO1FOLD0001",
            "feature_metadata": {
                "eps": {"source_id": "codal", "source_document_id": "doc-1"},
                "rev": {"source_id": "codal", "source_document_id": "doc-1"},
            },
        },
    )
    assert result["report"]["sources"] == [
        {"source_id": "dup", "reference": None, "source_status": "provided_by_market_snapshot"},
        {
            "source_id": "codal",
            "reference": "doc-1",
            "source_row_id": None,
            "source_status": "provided_by_point_in_time_fundamental_feature",
        },
    ]


def test_research_snapshot_response_rejects_unknown_schema_version():
    """Regression: the envelope claimed 1.0 while the payload declared another version."""
    with pytest.raises(ResearchResponseContractError, match="unsupported snapshot schema_version"):
        research_snapshot_response(_snapshot(schema_version="2.0"))
    with pytest.raises(ResearchResponseContractError, match="unsupported snapshot schema_version"):
        research_snapshot_response(_snapshot(schema_version=None))


@pytest.mark.parametrize(
    "overrides,error,message",
    [
        ({"instrument_id": "  "}, ValueError, "stable non-empty identity"),
        ({"instrument_id": None}, ValueError, "stable non-empty identity"),
        ({"title": ""}, ValueError, "non-empty string"),
        ({"as_of": "2026-12-01T00:00:00"}, ValueError, "must include a timezone"),
        ({"as_of": "not-a-date"}, ValueError, "valid ISO-8601 timestamp"),
        ({"as_of": 20261201}, ValueError, "timezone-aware ISO-8601"),
    ],
)
def test_bundle_validates_identity_title_and_timestamp(overrides, error, message):
    with pytest.raises(error, match=message):
        _bundle(**overrides)


# ---------------------------------------------------------------------------
# repository: report versions
# ---------------------------------------------------------------------------

@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "reporting_deep.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return ReportingRepository(database), database


def test_save_version_increments_per_reference_and_title(repository):
    repo, database = repository
    first = repo.save_version(DAILY, "Daily market", {"sections": {}}, [_source()])
    second = repo.save_version(DAILY, "Daily market", {"sections": {"a": 1}}, [_source()])
    other_title = repo.save_version(DAILY, "Other", {"sections": {}}, [_source()])
    other_reference = repo.save_version("19.1.2", "Daily market", {"sections": {}}, [_source()])

    assert [first["version"], second["version"]] == [1, 2]
    assert other_title["version"] == 1
    assert other_reference["version"] == 1
    assert first["status"] == "PROVENANCE_VALIDATED"
    assert first["content_hash"] == canonical_hash({"sections": {}})
    assert second["content_hash"] == canonical_hash({"sections": {"a": 1}})
    rows = database.execute_readonly(
        "SELECT * FROM analytical_reports ORDER BY reference_id, title, report_version"
    )
    assert len(rows) == 4
    assert [row["report_version"] for row in rows] == [1, 2, 1, 1]
    assert rows[0]["validation_status"] == "PROVENANCE_VALIDATED"


def test_save_version_rejects_unknown_reference_and_blank_title(repository):
    repo, database = repository
    with pytest.raises(ValueError, match="unknown report reference"):
        repo.save_version("19.9.9", "t", {}, [_source()])
    with pytest.raises(ValueError, match="report title is required"):
        repo.save_version(DAILY, "   ", {}, [_source()])
    assert database.execute_readonly("SELECT * FROM analytical_reports") == []


def test_save_version_rejects_non_object_report(repository):
    """Regression: a JSON scalar was persisted as if it were a report body."""
    repo, database = repository
    for report in ["notadict", [1, 2], 7, None]:
        with pytest.raises(TypeError, match="report must be an object"):
            repo.save_version(DAILY, "t", report, [_source()])
    assert database.execute_readonly("SELECT * FROM analytical_reports") == []


def test_save_version_requires_valid_provenance(repository):
    repo, database = repository
    with pytest.raises(ValueError, match="invalid report provenance"):
        repo.save_version(DAILY, "t", {"sections": {}}, [_source(retrieved_at="bad")])
    with pytest.raises(ValueError, match="invalid report provenance"):
        repo.save_version(DAILY, "t", {"sections": {}}, [{"source_id": "only-an-id"}])
    assert database.execute_readonly("SELECT * FROM analytical_reports") == []


def test_save_version_rejects_non_finite_report_payload(repository):
    repo, database = repository
    with pytest.raises(ValueError):
        repo.save_version(DAILY, "t", {"value": float("nan")}, [_source()])
    with pytest.raises(TypeError):
        repo.save_version(DAILY, "t", {"value": {1, 2}}, [_source()])
    assert database.execute_readonly("SELECT * FROM analytical_reports") == []


# ---------------------------------------------------------------------------
# repository: schedules
# ---------------------------------------------------------------------------

def _schedules(database):
    return database.execute_readonly("SELECT * FROM report_schedules ORDER BY next_run_at, schedule_id")


def test_add_schedule_normalises_timestamp_and_requires_valid_inputs(repository):
    repo, database = repository
    receipt = repo.add_schedule(
        DAILY, "WEEKLY", timezone_name="Asia/Tehran", next_run_at="2026-12-25T10:00:00+03:30"
    )
    assert receipt["scheduled"] is True
    assert receipt["cadence"] == "WEEKLY"
    assert "does not execute reports" in receipt["note"]
    row = _schedules(database)[0]
    assert row["next_run_at"] == "2026-12-25T06:30:00+00:00"
    assert row["timezone"] == "Asia/Tehran"
    assert row["enabled"] == 1
    assert row["last_run_at"] is None
    assert row["reference_id"] == DAILY


@pytest.mark.parametrize(
    "args,message",
    [
        (("19.9.9", "DAILY"), "unknown report reference"),
        ((DAILY, "HOURLY"), "invalid cadence"),
        ((DAILY, "DAILY", ""), "timezone_name is required"),
        ((DAILY, "DAILY", None), "timezone_name is required"),
        ((DAILY, "DAILY", "Mars/Olympus"), "unknown timezone_name"),
        ((DAILY, "DAILY", "Asia/Tehran", "2026-12-25T10:00:00"), "include a timezone"),
        ((DAILY, "DAILY", "Asia/Tehran", "bad"), "ISO timestamp"),
    ],
)
def test_add_schedule_rejects_invalid_configuration(repository, args, message):
    repo, database = repository
    with pytest.raises(ValueError, match=message):
        repo.add_schedule(*args)
    assert _schedules(database) == []


def test_due_schedules_orders_by_normalised_next_run(repository):
    repo, database = repository
    repo.add_schedule(DAILY, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    repo.add_schedule("19.1.2", "WEEKLY", next_run_at="2026-12-25T07:00:00+01:00")
    repo.add_schedule("19.1.3", "MONTHLY")

    due = repo.due_schedules("2026-12-25T06:30:00+00:00")
    assert [row["reference_id"] for row in due] == ["19.1.2", DAILY]
    assert repo.due_schedules("2026-12-25T05:59:59+00:00") == []
    assert repo.due_schedules("2026-12-25T05:59:59+03:30") == []
    assert len(repo.due_schedules("2027-01-01T00:00:00+00:00")) == 2


def test_due_schedules_requires_aware_now(repository):
    repo, _ = repository
    with pytest.raises(ValueError, match="now_iso must include a timezone"):
        repo.due_schedules("2026-12-25T06:30:00")
    with pytest.raises(ValueError, match="now_iso must be an ISO timestamp"):
        repo.due_schedules("today")


def test_due_schedules_skips_disabled_schedules(repository):
    repo, database = repository
    repo.add_schedule(DAILY, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    with database.connect() as connection:
        connection.execute("UPDATE report_schedules SET enabled=0")
        connection.commit()
    assert repo.due_schedules("2027-01-01T00:00:00+00:00") == []


def test_mark_schedule_run_advances_only_the_target_schedule(repository):
    repo, database = repository
    repo.add_schedule(DAILY, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    repo.add_schedule("19.1.2", "WEEKLY", next_run_at="2026-12-25T11:00:00+03:30")
    target = next(row for row in _schedules(database) if row["reference_id"] == DAILY)

    receipt = repo.mark_schedule_run(target["schedule_id"], "2026-12-25T10:05:00+03:30", "2026-12-26T10:00:00+03:30")
    assert receipt == {"updated": True, "scheduler_execution_not_implied": True}
    rows = {row["reference_id"]: row for row in _schedules(database)}
    assert rows[DAILY]["last_run_at"] == "2026-12-25T06:35:00+00:00"
    assert rows[DAILY]["next_run_at"] == "2026-12-26T06:30:00+00:00"
    assert rows["19.1.2"]["last_run_at"] is None
    assert rows["19.1.2"]["next_run_at"] == "2026-12-25T07:30:00+00:00"


def test_mark_schedule_run_requires_aware_timestamps(repository):
    repo, database = repository
    repo.add_schedule(DAILY, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    schedule_id = _schedules(database)[0]["schedule_id"]
    with pytest.raises(ValueError, match="run_at must include a timezone"):
        repo.mark_schedule_run(schedule_id, "2026-12-25T10:05:00", "2026-12-26T10:00:00+03:30")
    with pytest.raises(ValueError, match="next_run_at must be an ISO timestamp"):
        repo.mark_schedule_run(schedule_id, "2026-12-25T10:05:00+03:30", "tomorrow")
    assert _schedules(database)[0]["last_run_at"] is None


def test_mark_schedule_run_rejects_missing_or_disabled_schedule(repository):
    repo, database = repository
    repo.add_schedule(DAILY, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    schedule_id = _schedules(database)[0]["schedule_id"]
    with pytest.raises(ValueError, match="enabled schedule not found"):
        repo.mark_schedule_run("missing", "2026-12-25T10:05:00+03:30", "2026-12-26T10:00:00+03:30")
    with database.connect() as connection:
        connection.execute("UPDATE report_schedules SET enabled=0")
        connection.commit()
    with pytest.raises(ValueError, match="enabled schedule not found"):
        repo.mark_schedule_run(schedule_id, "2026-12-25T10:05:00+03:30", "2026-12-26T10:00:00+03:30")
    assert _schedules(database)[0]["last_run_at"] is None


def test_scheduling_never_executes_a_report(repository):
    repo, database = repository
    receipt = repo.add_schedule(DAILY, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    schedule_id = _schedules(database)[0]["schedule_id"]
    repo.mark_schedule_run(schedule_id, "2026-12-25T10:05:00+03:30", "2026-12-26T10:00:00+03:30")
    assert "does not execute reports" in receipt["note"]
    assert database.execute_readonly("SELECT * FROM analytical_reports") == []


def test_reporting_module_exports_expected_entry_points():
    import src.reporting as reporting

    assert reporting.build_report is report_engine.build_report
    assert callable(reporting.build_integrated_research_report)
