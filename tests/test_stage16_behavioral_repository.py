"""Stage 16 behavioral finance gaps: the evidence persistence gateway.

`BehavioralEvidenceRepository` had no test reference. The tests use a throwaway
SQLite file initialised from the project schema, so the operational database is
never touched, and they pin the requirement that only confirmed master-catalog
bias references can be stored.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.behavioral_finance.master_catalog import BIAS_ITEMS, UNRESOLVED
from src.behavioral_finance.repository import BehavioralEvidenceRepository
from src.core.database import Database

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "behavioral.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return BehavioralEvidenceRepository(database)


def evidence(**overrides):
    item = {
        "evidence": "investor held the losing position while selling winners",
        "source": "broker statement",
        "observed_at": "2026-12-01T09:30:00+00:00",
        "score": 0.6,
        "confidence": 0.5,
        "metadata": {"review": "manual"},
    }
    item.update(overrides)
    return item


def test_save_persists_confirmed_bias_evidence(repository):
    receipt = repository.save("16.1", evidence())

    assert receipt == {"reference_id": "16.1", "saved": True}

    rows = repository.list("16.1")
    assert len(rows) == 1
    row = rows[0]
    assert row["reference_id"] == "16.1"
    assert row["bias_key"] == BIAS_ITEMS["16.1"]
    assert row["score"] == pytest.approx(0.6)
    assert row["confidence"] == pytest.approx(0.5)
    assert row["source_id"] == "broker statement"
    assert row["evidence_text"].startswith("investor held")
    assert row["metadata_json"] == '{"review": "manual"}'


def test_list_returns_newest_evidence_first(repository):
    repository.save("16.2", evidence(observed_at="2026-11-01T00:00:00+00:00", score=0.2))
    repository.save("16.2", evidence(observed_at="2026-12-05T00:00:00+00:00", score=0.9))

    rows = repository.list("16.2")

    assert [row["score"] for row in rows] == [pytest.approx(0.9), pytest.approx(0.2)]
    assert repository.list("16.9") == []


def test_save_rejects_unknown_and_unresolved_references(repository):
    with pytest.raises(ValueError, match="not confirmed in current master catalog"):
        repository.save("16.99", evidence())
    unresolved = next(iter(UNRESOLVED))
    with pytest.raises(ValueError, match="not confirmed in current master catalog"):
        repository.save(unresolved, evidence())


def test_save_validates_evidence_payload(repository):
    with pytest.raises(ValueError, match="missing evidence fields"):
        repository.save("16.3", evidence(source=None))
    with pytest.raises(ValueError, match="observed_at must be ISO-8601"):
        repository.save("16.3", evidence(observed_at="not-a-date"))
    with pytest.raises(ValueError, match="score must be in"):
        repository.save("16.3", evidence(score=1.5))
    with pytest.raises(ValueError, match="confidence must be in"):
        repository.save("16.3", evidence(confidence=-0.1))
    with pytest.raises(TypeError, match="evidence item must be an object"):
        repository.save("16.3", ["not", "an", "object"])


def test_save_rejects_non_json_metadata_without_writing(repository):
    with pytest.raises(ValueError):
        repository.save("16.4", evidence(metadata={"value": float("nan")}))

    assert repository.list("16.4") == []
