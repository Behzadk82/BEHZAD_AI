"""Stage 16 deep acceptance tests for behavioral finance catalog, engine and storage.

Covers ``validate_evidence``/``assess`` from the master catalog, the
``assess_biases``/``behavioral_report`` research engine and the persistence
gateway, with explicit regression tests for boolean scores that previously
produced a fabricated maximum assessment.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from src.behavioral_finance import engine, master_catalog
from src.behavioral_finance.repository import BehavioralEvidenceRepository
from src.core.database import Database

ROOT = Path(__file__).resolve().parents[1]

VALID = {
    "evidence": "investor sold winners and held losers",
    "source": "broker statement",
    "observed_at": "2026-12-01T09:30:00+00:00",
    "score": 0.6,
    "confidence": 0.5,
}


# ---------------------------------------------------------------------------
# master_catalog.py
# ---------------------------------------------------------------------------

def test_master_catalog_contains_nine_confirmed_biases():
    assert len(master_catalog.BIAS_ITEMS) == 9
    assert list(master_catalog.BIAS_ITEMS) == [f"16.{i}" for i in range(1, 10)]
    assert master_catalog.BIAS_ITEMS["16.1"] == "Loss Aversion"
    assert master_catalog.BIAS_ITEMS["16.9"] == "Mental Accounting"


def test_unresolved_reference_is_explicit():
    assert list(master_catalog.UNRESOLVED) == ["16.10"]
    item = master_catalog.UNRESOLVED["16.10"]
    assert item["status"] == "AWAITING_MASTER_REFERENCE"
    assert item["confirmed_name"] is None


def test_validate_evidence_accepts_minimal_and_boundary_payloads():
    assert master_catalog.validate_evidence(
        {"evidence": "survey", "source": "s", "observed_at": "2026-01-01T00:00:00Z"}
    ) is True
    assert master_catalog.validate_evidence(dict(VALID, score=0.0, confidence=1.0)) is True
    assert master_catalog.validate_evidence(dict(VALID, score=1.0, confidence=0.0)) is True


@pytest.mark.parametrize("field", ["evidence", "source", "observed_at"])
def test_validate_evidence_requires_each_field(field):
    payload = dict(VALID)
    payload[field] = None
    with pytest.raises(ValueError, match=f"missing evidence fields: {field}"):
        master_catalog.validate_evidence(payload)


def test_validate_evidence_requires_object_payload():
    with pytest.raises(TypeError, match="evidence item must be an object"):
        master_catalog.validate_evidence(["evidence", "source"])


@pytest.mark.parametrize("value", ["not-a-date", "2026-13-01T00:00:00Z"])
def test_validate_evidence_requires_iso_timestamp(value):
    with pytest.raises(ValueError, match="observed_at must be ISO-8601"):
        master_catalog.validate_evidence(dict(VALID, observed_at=value))


@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), float("inf"), True, "0.5"])
@pytest.mark.parametrize("field", ["score", "confidence"])
def test_validate_evidence_bounds_numeric_evidence(field, value):
    with pytest.raises(ValueError, match=f"{field} must be in \\[0,1\\]"):
        master_catalog.validate_evidence(dict(VALID, **{field: value}))


def test_assess_without_evidence_never_claims_a_diagnosis():
    report = master_catalog.assess({})
    assert report["confirmed_bias_count"] == 9
    assert report["unresolved_master_items"] == ["16.10"]
    assert report["interpretation"].startswith("Descriptive research only")
    for reference in master_catalog.BIAS_ITEMS:
        assert report["items"][reference] == {
            "name": master_catalog.BIAS_ITEMS[reference],
            "status": "AWAITING_EVIDENCE",
            "score": None,
        }
    assert report["items"]["16.10"]["status"] == "AWAITING_MASTER_REFERENCE"


def test_assess_records_evidence_without_diagnosis_status():
    report = master_catalog.assess({"16.1": VALID})
    item = report["items"]["16.1"]
    assert item["status"] == "EVIDENCE_RECORDED_NOT_DIAGNOSIS"
    assert item["score"] == pytest.approx(0.6)
    assert item["confidence"] == pytest.approx(0.5)
    assert item["source"] == "broker statement"
    assert item["observed_at"] == "2026-12-01T09:30:00+00:00"
    assert report["items"]["16.2"]["status"] == "AWAITING_EVIDENCE"


def test_assess_validates_evidence_and_keeps_unresolved_reference():
    with pytest.raises(ValueError):
        master_catalog.assess({"16.1": {"evidence": "x"}})
    # A payload for 16.10 cannot replace the unresolved master reference.
    report = master_catalog.assess({"16.10": VALID})
    assert report["items"]["16.10"]["status"] == "AWAITING_MASTER_REFERENCE"
    assert report["items"]["16.10"]["confirmed_name"] is None


def test_assess_does_not_mutate_input_evidence():
    evidence = {"16.1": copy.deepcopy(VALID)}
    snapshot = copy.deepcopy(evidence)
    master_catalog.assess(evidence)
    assert evidence == snapshot


# ---------------------------------------------------------------------------
# engine.py
# ---------------------------------------------------------------------------

def test_assess_biases_default_statuses():
    items = engine.assess_biases({})
    assert len(items) == 10
    for reference in engine.BIAS_CATALOG:
        if reference == "16.10":
            assert items[reference]["status"] == "AWAITING_MASTER_REFERENCE"
            assert items[reference]["score"] is None
        else:
            assert items[reference]["status"] == "UNAVAILABLE"
            assert items[reference]["score"] is None
            assert items[reference]["evidence"] is None


def test_assess_biases_requires_mapping():
    with pytest.raises(TypeError):
        engine.assess_biases([("16.1", 0.5)])


def test_assess_biases_accepts_scalar_and_structured_scores():
    scalar = engine.assess_biases({"16.1": 0.25})
    assert scalar["16.1"] == {
        "name": "Loss Aversion",
        "status": "ASSESSED",
        "score": pytest.approx(0.25),
        "evidence": 0.25,
    }
    structured = engine.assess_biases({"16.2": {"score": 0.8, "evidence": "news review"}})
    assert structured["16.2"]["status"] == "ASSESSED"
    assert structured["16.2"]["score"] == pytest.approx(0.8)
    assert structured["16.2"]["evidence"] == "news review"
    numeric_string = engine.assess_biases({"16.3": "0.4"})
    assert numeric_string["16.3"]["score"] == pytest.approx(0.4)


def test_assess_biases_marks_missing_score_as_insufficient():
    items = engine.assess_biases({"16.4": {"evidence": "interview notes"}})
    assert items["16.4"] == {
        "name": "Overconfidence Bias",
        "status": "INSUFFICIENT_EVIDENCE",
        "score": None,
        "evidence": "interview notes",
    }


@pytest.mark.parametrize("raw", [True, False, {"score": True}, {"score": []}, {"score": "abc"}, float("nan")])
def test_assess_biases_rejects_boolean_and_non_numeric_scores(raw):
    """Regression: True was silently converted to a perfect 1.0 bias score."""
    with pytest.raises(ValueError, match="Invalid score for 16.1"):
        engine.assess_biases({"16.1": raw})


@pytest.mark.parametrize("score", [-0.01, 1.01, float("inf")])
def test_assess_biases_rejects_out_of_range_scores(score):
    with pytest.raises(ValueError, match="Invalid score for 16.5"):
        engine.assess_biases({"16.5": score})


def test_behavioral_report_aggregates_only_assessed_scores():
    report = engine.behavioral_report({"16.1": 0.2, "16.2": {"score": 0.6}})
    assert report["stage"] == 16
    assert report["assessed_count"] == 2
    assert report["unassessed_count"] == 8
    assert report["mean_score"] == pytest.approx(0.4)
    assert report["interpretation"].startswith("Descriptive only")


def test_behavioral_report_without_scores_has_no_mean():
    report = engine.behavioral_report({})
    assert report["assessed_count"] == 0
    assert report["unassessed_count"] == 10
    assert report["mean_score"] is None


# ---------------------------------------------------------------------------
# repository.py
# ---------------------------------------------------------------------------

@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "behavioral_deep.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return BehavioralEvidenceRepository(database)


def test_repository_stores_optional_evidence_fields_as_null(repository):
    receipt = repository.save(
        "16.6",
        {"evidence": "recent rally extrapolated", "source": "memo", "observed_at": "2026-12-10T00:00:00Z"},
    )
    assert receipt == {"reference_id": "16.6", "saved": True}
    row = repository.list("16.6")[0]
    assert row["score"] is None
    assert row["confidence"] is None
    assert row["metadata_json"] == "{}"
    assert row["bias_key"] == "Recency Bias"


def test_repository_rejects_invalid_payload_before_writing(repository):
    with pytest.raises(ValueError, match="score must be in"):
        repository.save("16.7", dict(VALID, score=float("nan")))
    with pytest.raises(TypeError, match="evidence item must be an object"):
        repository.save("16.7", "not an object")
    assert repository.list("16.7") == []
