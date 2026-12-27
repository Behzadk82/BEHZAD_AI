"""Stage 07 quantitative gaps: the model-run persistence gateway.

`QuantitativeRepository` was the only persistence layer in the quantitative stage
with no test at all. These tests use a throwaway SQLite file initialised from the
project schema, so they never touch the operational database.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from src.core.database import Database
from src.quantitative.repository import QuantitativeRepository

SCHEMA_DIR = "database/schema"


@pytest.fixture()
def repository(tmp_path):
    database_path = tmp_path / "quantitative.sqlite3"
    Database(database_path).initialize(SCHEMA_DIR)
    return QuantitativeRepository(database_path)


def test_save_run_persists_and_returns_identifier(repository):
    run_id = repository.save_run(
        "MODEL-1", "Model One", "input-ref-1", {"value": 12.5, "series": [1, 2, 3]}
    )

    assert isinstance(run_id, int) and run_id > 0

    stored = repository.get_run(run_id)
    assert stored["model_id"] == "MODEL-1"
    assert stored["model_name"] == "Model One"
    assert stored["input_reference"] == "input-ref-1"
    assert stored["status"] == "completed"
    assert stored["result"] == {"value": 12.5, "series": [1, 2, 3]}
    assert "result_json" not in stored


def test_saved_run_carries_a_timezone_aware_timestamp(repository):
    run_id = repository.save_run("MODEL-1", "Model One", None, {"value": 1})

    created_at = repository.get_run(run_id)["created_at"]
    parsed = datetime.fromisoformat(created_at)
    assert parsed.tzinfo is not None
    assert parsed.utcoffset().total_seconds() == 0


def test_save_run_keeps_the_supplied_status(repository):
    run_id = repository.save_run("MODEL-2", "Model Two", None, {"value": 1}, status="partial")

    assert repository.get_run(run_id)["status"] == "partial"


def test_get_run_returns_none_for_unknown_identifier(repository):
    assert repository.get_run(999999) is None


def test_list_runs_returns_newest_first(repository):
    first = repository.save_run("MODEL-A", "A", None, {"n": 1})
    second = repository.save_run("MODEL-B", "B", None, {"n": 2})

    runs = repository.list_runs()

    assert [run["run_id"] for run in runs][:2] == [second, first]


def test_list_runs_filters_by_model_id(repository):
    repository.save_run("MODEL-A", "A", None, {"n": 1})
    repository.save_run("MODEL-B", "B", None, {"n": 2})

    filtered = repository.list_runs("MODEL-A")

    assert len(filtered) == 1
    assert filtered[0]["model_id"] == "MODEL-A"


def test_list_runs_respects_the_limit(repository):
    for index in range(3):
        repository.save_run(f"MODEL-{index}", f"Model {index}", None, {"n": index})

    assert len(repository.list_runs(limit=2)) == 2


@pytest.mark.parametrize("limit", [0, 1001, -5])
def test_list_runs_rejects_out_of_range_limit(repository, limit):
    with pytest.raises(ValueError):
        repository.list_runs(limit=limit)


@pytest.mark.parametrize(
    "model_id, model_name",
    [("", "Model"), (None, "Model"), ("MODEL-1", ""), ("MODEL-1", None)],
)
def test_save_run_requires_model_identity(repository, model_id, model_name):
    with pytest.raises(ValueError):
        repository.save_run(model_id, model_name, None, {"value": 1})


def test_save_run_rejects_non_json_compliant_result(repository):
    # a NaN would silently corrupt the stored payload, so the write must fail
    with pytest.raises(ValueError):
        repository.save_run("MODEL-1", "Model One", None, {"value": float("nan")})

    assert repository.list_runs() == []


def test_save_run_serialises_unserialisable_values_via_str(repository):
    run_id = repository.save_run("MODEL-1", "Model One", None, {"when": datetime(2026, 1, 2)})

    assert repository.get_run(run_id)["result"]["when"].startswith("2026-01-02")


def test_repository_writes_only_to_its_own_database(tmp_path):
    database_path = tmp_path / "quantitative.sqlite3"
    Database(database_path).initialize(SCHEMA_DIR)
    repository = QuantitativeRepository(database_path)

    repository.save_run("MODEL-1", "Model One", None, {"value": 1})

    assert database_path.exists()
    assert repository.list_runs()[0]["model_id"] == "MODEL-1"
