"""Stage 18 deep acceptance tests for analyst competency catalog and storage.

Covers ``knowledge_catalog``/``assess_knowledge``/``assess_competency_evidence``,
the reference generator and assessment validator, and the competency evidence
repository, with regression tests for boolean scores that previously produced a
fabricated perfect assessment and unnormalised stored confidence.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.analyst_knowledge import engine, evidence as evidence_module
from src.analyst_knowledge.engine import KNOWLEDGE_ITEMS
from src.core.database import Database

ROOT = Path(__file__).resolve().parents[1]

TECHNICAL = "شناخت تحلیل تکنیکال"


def _assessment(**overrides):
    item = {
        "score": 0.5,
        "evidence": "exam transcript",
        "source": "training-record",
        "assessed_at": "2026-12-01T09:00:00+00:00",
        "assessor": "reviewer-1",
        "assessment_type": "KNOWLEDGE",
    }
    item.update(overrides)
    return item


def test_master_catalog_shape_and_counts():
    assert list(KNOWLEDGE_ITEMS) == ["18.1", "18.2", "18.3"]
    assert [len(KNOWLEDGE_ITEMS[key]) for key in KNOWLEDGE_ITEMS] == [7, 7, 6]
    assert sum(len(value) for value in KNOWLEDGE_ITEMS.values()) == 20
    assert len({item for values in KNOWLEDGE_ITEMS.values() for item in values}) == 20


def test_knowledge_catalog_is_a_defensive_copy():
    catalog = engine.knowledge_catalog()
    assert catalog["stage"] == 18
    assert catalog["competency_count"] == 20
    assert catalog["status"] == "NOT_ASSESSED"
    catalog["sections"]["18.1"].append("mutated")
    assert len(KNOWLEDGE_ITEMS["18.1"]) == 7


def test_assess_knowledge_marks_supplied_scores_only():
    report = engine.assess_knowledge({TECHNICAL: 0.4})
    assert report["18.2"][TECHNICAL] == {"status": "ASSESSED", "score": pytest.approx(0.4)}
    unassessed = report["18.1"]["شناخت ساختار بازارهای مالی"]
    assert unassessed == {"status": "UNASSESSED", "score": None}
    assert engine.assess_knowledge({TECHNICAL: 0.0})["18.2"][TECHNICAL]["score"] == pytest.approx(0.0)
    assert engine.assess_knowledge({TECHNICAL: 1.0})["18.2"][TECHNICAL]["score"] == pytest.approx(1.0)


@pytest.mark.parametrize("value", [True, False, float("nan"), float("inf"), "abc", [], -0.1, 1.1])
def test_assess_knowledge_rejects_invalid_scores(value):
    """Regression: True was silently scored as a perfect 1.0."""
    with pytest.raises(ValueError, match="Invalid score"):
        engine.assess_knowledge({TECHNICAL: value})


def test_assess_knowledge_requires_mapping():
    with pytest.raises(TypeError, match="evidence must be dict"):
        engine.assess_knowledge([("item", 0.5)])


def test_assess_competency_evidence_defaults_to_unassessed():
    report = engine.assess_competency_evidence({})
    assert report["stage"] == 18
    assert report["competency_count"] == 20
    assert report["assessed_count"] == 0
    assert report["unassessed_count"] == 20
    assert report["status"] == "EVIDENCE_BASED"
    item = report["items"]["18.2"][TECHNICAL]
    assert item == {
        "status": "UNASSESSED",
        "score": None,
        "evidence": None,
        "source": None,
        "assessed_at": None,
        "confidence": None,
    }


def test_assess_competency_evidence_preserves_traceable_fields():
    report = engine.assess_competency_evidence(
        {
            TECHNICAL: {
                "score": 0.75,
                "evidence": "exam transcript",
                "source": "training-record",
                "assessed_at": "2026-12-01",
                "confidence": 0.6,
            }
        }
    )
    item = report["items"]["18.2"][TECHNICAL]
    assert item["status"] == "EVIDENCE_ASSESSED"
    assert item["score"] == pytest.approx(0.75)
    assert item["confidence"] == pytest.approx(0.6)
    assert item["evidence"] == "exam transcript"
    assert item["source"] == "training-record"
    assert item["assessed_at"] == "2026-12-01"
    assert report["assessed_count"] == 1
    assert report["unassessed_count"] == 19


@pytest.mark.parametrize(
    "payload",
    [
        {"score": None, "evidence": "e", "source": "s", "assessed_at": "t"},
        {"score": 0.5, "evidence": "", "source": "s", "assessed_at": "t"},
        {"score": 0.5, "evidence": "e", "source": None, "assessed_at": "t"},
        {"score": 0.5, "evidence": "e", "source": "s", "assessed_at": ""},
    ],
)
def test_assess_competency_evidence_requires_full_provenance(payload):
    report = engine.assess_competency_evidence({TECHNICAL: payload})
    item = report["items"]["18.2"][TECHNICAL]
    assert item["status"] == "INSUFFICIENT_EVIDENCE"
    assert item["score"] is None
    assert report["assessed_count"] == 0


@pytest.mark.parametrize(
    "payload",
    [
        {"score": 0.9, "evidence": ["list-evidence"], "source": "s", "assessed_at": "t"},
        {"score": 0.9, "evidence": "e", "source": "   ", "assessed_at": "t"},
        {"score": 0.9, "evidence": "e", "source": "s", "assessed_at": 20260101},
    ],
)
def test_assess_competency_evidence_requires_textual_provenance(payload):
    """Regression: non-text evidence was reported as EVIDENCE_ASSESSED."""
    report = engine.assess_competency_evidence({TECHNICAL: payload})
    assert report["items"]["18.2"][TECHNICAL]["status"] == "INSUFFICIENT_EVIDENCE"
    assert report["assessed_count"] == 0


def test_assess_competency_evidence_requires_evidence_object():
    with pytest.raises(TypeError, match="requires an evidence object"):
        engine.assess_competency_evidence({TECHNICAL: 0.5})
    with pytest.raises(TypeError, match="evidence must be dict"):
        engine.assess_competency_evidence(["not", "a", "dict"])


@pytest.mark.parametrize(
    "payload",
    [
        {"score": True, "evidence": "e", "source": "s", "assessed_at": "t"},
        {"score": [], "evidence": "e", "source": "s", "assessed_at": "t"},
        {"score": float("nan"), "evidence": "e", "source": "s", "assessed_at": "t"},
        {"score": -0.1, "evidence": "e", "source": "s", "assessed_at": "t"},
    ],
)
def test_assess_competency_evidence_rejects_bad_scores(payload):
    """Regression: booleans became 1.0 and lists raised raw TypeError."""
    with pytest.raises(ValueError, match="Invalid score"):
        engine.assess_competency_evidence({TECHNICAL: payload})


@pytest.mark.parametrize("confidence", [True, float("nan"), "abc", -0.1, 1.1])
def test_assess_competency_evidence_rejects_bad_confidence(confidence):
    with pytest.raises(ValueError, match="Invalid confidence"):
        engine.assess_competency_evidence(
            {
                TECHNICAL: {
                    "score": 0.5,
                    "evidence": "e",
                    "source": "s",
                    "assessed_at": "t",
                    "confidence": confidence,
                }
            }
        )


# ---------------------------------------------------------------------------
# evidence.py
# ---------------------------------------------------------------------------

def test_competency_items_are_unique_numbered_pairs():
    pairs = evidence_module.competency_items()
    assert len(pairs) == 20
    assert len({ref for ref, _ in pairs}) == 20
    assert pairs[0] == ("18.1.1", "شناخت ساختار بازارهای مالی")
    assert pairs[-1] == ("18.3.6", "شناخت روش‌های هوش مصنوعی")
    assert all(ref.count(".") == 2 for ref, _ in pairs)


def test_validate_assessment_accepts_valid_payload():
    assert evidence_module.validate_assessment(_assessment()) is True
    assert evidence_module.validate_assessment(_assessment(score=0.0, confidence=1.0)) is True
    assert evidence_module.validate_assessment(_assessment(score=1.0, confidence=0.0)) is True


@pytest.mark.parametrize(
    "field",
    ["score", "evidence", "source", "assessed_at", "assessor", "assessment_type"],
)
def test_validate_assessment_requires_each_field(field):
    with pytest.raises(ValueError, match=f"missing {field}"):
        evidence_module.validate_assessment(_assessment(**{field: None}))


@pytest.mark.parametrize("assessment_type", ["WARRANT", "", "knowledge"])
def test_validate_assessment_checks_type(assessment_type):
    if assessment_type == "":
        with pytest.raises(ValueError, match="missing assessment_type"):
            evidence_module.validate_assessment(_assessment(assessment_type=assessment_type))
    else:
        with pytest.raises(ValueError, match="invalid assessment_type"):
            evidence_module.validate_assessment(_assessment(assessment_type=assessment_type))


@pytest.mark.parametrize("score", [True, -0.01, 1.01, float("nan"), float("inf"), "abc", []])
def test_validate_assessment_bounds_score(score):
    with pytest.raises(ValueError, match="score outside"):
        evidence_module.validate_assessment(_assessment(score=score))


@pytest.mark.parametrize("confidence", [True, -0.01, 1.01, float("nan"), "abc"])
def test_validate_assessment_bounds_confidence(confidence):
    with pytest.raises(ValueError, match="confidence outside"):
        evidence_module.validate_assessment(_assessment(confidence=confidence))


@pytest.mark.parametrize(
    "field,value",
    [
        ("evidence", "   "),
        ("evidence", ["list-evidence"]),
        ("source", 7),
        ("assessor", 5),
        ("assessor", "  "),
        ("assessed_at", 20260101),
        ("assessed_at", "not-a-date"),
    ],
)
def test_validate_assessment_requires_textual_provenance(field, value):
    """Regression: non-text provenance passed validation then broke SQLite binding."""
    with pytest.raises(ValueError):
        evidence_module.validate_assessment(_assessment(**{field: value}))


def test_validate_assessment_requires_object_and_iso_timestamp():
    with pytest.raises(TypeError, match="assessment must be object"):
        evidence_module.validate_assessment(["score"])
    with pytest.raises(ValueError):
        evidence_module.validate_assessment(_assessment(assessed_at="not-a-date"))


# ---------------------------------------------------------------------------
# repository
# ---------------------------------------------------------------------------

@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "competency_deep.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return evidence_module.CompetencyRepository(database), database


def test_repository_saves_assessment_and_summarises_types(repository):
    repo, database = repository
    ref, name = "18.2.1", TECHNICAL
    assert repo.save(ref, name, _assessment()) == {"saved": True, "reference": ref}
    repo.save(
        ref, name,
        _assessment(assessment_type="VERIFIED_COMPETENCY", score=0.9, confidence=0.8),
    )
    rows = database.execute_readonly("SELECT * FROM analyst_competency_evidence ORDER BY assessment_type")
    assert [row["assessment_type"] for row in rows] == ["KNOWLEDGE", "VERIFIED_COMPETENCY"]
    assert [row["score"] for row in rows] == [pytest.approx(0.5), pytest.approx(0.9)]
    assert rows[0]["confidence"] is None
    assert rows[1]["confidence"] == pytest.approx(0.8)
    row = rows[0]
    assert row["competency_ref"] == ref
    assert row["competency_name"] == name
    assert row["metadata_json"] == "{}"
    assert repo.summary() == {"KNOWLEDGE": 1, "VERIFIED_COMPETENCY": 1}


def test_repository_normalises_string_confidence(repository):
    """Regression: a numeric string passed validation but was stored as text."""
    repo, database = repository
    repo.save("18.1.1", "شناخت ساختار بازارهای مالی", _assessment(confidence="0.25"))
    row = database.execute_readonly("SELECT confidence FROM analyst_competency_evidence")[0]
    assert row["confidence"] == pytest.approx(0.25)
    assert isinstance(row["confidence"], float)


def test_repository_rejects_untraceable_provenance(repository):
    """Regression: a list evidence value reached SQLite and raised ProgrammingError."""
    repo, database = repository
    with pytest.raises(ValueError, match="invalid evidence"):
        repo.save("18.2.1", TECHNICAL, _assessment(evidence=["list-evidence"]))
    with pytest.raises(ValueError, match="invalid evidence"):
        repo.save("18.2.1", TECHNICAL, _assessment(evidence="   "))
    with pytest.raises(ValueError, match="invalid assessor"):
        repo.save("18.2.1", TECHNICAL, _assessment(assessor=5))
    with pytest.raises(ValueError, match="invalid assessed_at"):
        repo.save("18.2.1", TECHNICAL, _assessment(assessed_at="not-a-date"))
    assert database.execute_readonly("SELECT * FROM analyst_competency_evidence") == []


def test_repository_rejects_non_string_reference(repository):
    repo, database = repository
    with pytest.raises(ValueError, match="unknown competency reference/name pair"):
        repo.save(["18.2.1"], TECHNICAL, _assessment())
    with pytest.raises(ValueError, match="unknown competency reference/name pair"):
        repo.save("18.2.1", ["name"], _assessment())
    assert database.execute_readonly("SELECT * FROM analyst_competency_evidence") == []


def test_repository_rejects_unknown_pair_and_invalid_payload(repository):
    repo, database = repository
    with pytest.raises(ValueError, match="unknown competency reference/name pair"):
        repo.save("18.2.1", "wrong name", _assessment())
    with pytest.raises(ValueError, match="unknown competency reference/name pair"):
        repo.save("18.9.9", TECHNICAL, _assessment())
    with pytest.raises(ValueError, match="score outside"):
        repo.save("18.2.1", TECHNICAL, _assessment(score=1.5))
    with pytest.raises(ValueError, match="score outside"):
        repo.save("18.2.1", TECHNICAL, _assessment(score=True))
    assert database.execute_readonly("SELECT * FROM analyst_competency_evidence") == []


def test_repository_rejects_metadata_that_cannot_be_serialised(repository):
    repo, database = repository
    with pytest.raises(ValueError):
        repo.save("18.2.1", TECHNICAL, _assessment(metadata={"value": float("nan")}))
    assert database.execute_readonly("SELECT * FROM analyst_competency_evidence") == []
    assert repo.summary() == {}
