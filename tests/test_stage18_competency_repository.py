"""Stage 18 competency gaps: the analyst competency evidence gateway.

`CompetencyRepository` and the pair validation behind it had no test reference.
Tests use a throwaway SQLite file initialised from the project schema and pin
that only real (reference, name) pairs from the master catalog can be stored and
that a knowledge assessment is never reported as a verified competency.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.analyst_knowledge.evidence import CompetencyRepository, competency_items
from src.core.database import Database

ROOT = Path(__file__).resolve().parents[1]
REFERENCE, NAME = competency_items()[0]


@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "competency.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return CompetencyRepository(database), database


def assessment(**overrides):
    item = {
        "score": 0.75,
        "evidence": "answered 15 of 20 scenario questions correctly",
        "source": "internal assessment sheet",
        "assessed_at": "2026-12-02T08:00:00+00:00",
        "assessor": "reviewer-1",
        "assessment_type": "KNOWLEDGE",
        "confidence": 0.8,
        "metadata": {"batch": 1},
    }
    item.update(overrides)
    return item


def test_competency_items_cover_the_master_catalog_without_duplicates():
    items = competency_items()

    assert items
    assert len(items) == len(set(items))
    assert items[0] == (REFERENCE, NAME)


def test_save_persists_a_valid_knowledge_assessment(repository):
    repo, database = repository

    receipt = repo.save(REFERENCE, NAME, assessment())

    assert receipt == {"saved": True, "reference": REFERENCE}
    rows = database.execute_readonly("SELECT * FROM analyst_competency_evidence")
    assert len(rows) == 1
    row = rows[0]
    assert row["competency_ref"] == REFERENCE
    assert row["competency_name"] == NAME
    assert row["assessment_type"] == "KNOWLEDGE"
    assert row["score"] == pytest.approx(0.75)
    assert row["confidence"] == pytest.approx(0.8)
    assert row["assessor"] == "reviewer-1"
    assert row["metadata_json"] == '{"batch": 1}'
    assert row["created_at"]


def test_summary_counts_assessments_by_type(repository):
    repo, _ = repository

    assert repo.summary() == {}

    repo.save(REFERENCE, NAME, assessment())
    repo.save(REFERENCE, NAME, assessment(score=0.9))
    repo.save(REFERENCE, NAME, assessment(assessment_type="VERIFIED_COMPETENCY"))

    assert repo.summary() == {"KNOWLEDGE": 2, "VERIFIED_COMPETENCY": 1}


def test_save_rejects_unknown_reference_name_pairs(repository):
    repo, database = repository

    with pytest.raises(ValueError, match="unknown competency reference/name pair"):
        repo.save("18.99.9", "نام جعلی", assessment())
    with pytest.raises(ValueError, match="unknown competency reference/name pair"):
        repo.save(REFERENCE, "نام جعلی", assessment())
    assert database.execute_readonly("SELECT * FROM analyst_competency_evidence") == []


def test_save_validates_the_assessment_payload(repository):
    repo, _ = repository

    with pytest.raises(ValueError, match="missing score"):
        repo.save(REFERENCE, NAME, assessment(score=None))
    with pytest.raises(ValueError, match="invalid assessment_type"):
        repo.save(REFERENCE, NAME, assessment(assessment_type="CERTIFIED"))
    with pytest.raises(ValueError, match="score outside"):
        repo.save(REFERENCE, NAME, assessment(score=1.4))
    with pytest.raises(ValueError, match="confidence outside"):
        repo.save(REFERENCE, NAME, assessment(confidence=1.2))
    with pytest.raises(ValueError):
        repo.save(REFERENCE, NAME, assessment(assessed_at="not-a-date"))
    with pytest.raises(TypeError, match="assessment must be object"):
        repo.save(REFERENCE, NAME, "not-an-object")


def test_save_rejects_non_json_metadata_without_writing(repository):
    repo, database = repository

    with pytest.raises(ValueError):
        repo.save(REFERENCE, NAME, assessment(metadata={"value": float("nan")}))

    assert database.execute_readonly("SELECT * FROM analyst_competency_evidence") == []
