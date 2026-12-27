"""Stage 19 reporting gaps: marking a report schedule as executed.

`mark_schedule_run` had no test reference. The tests use a throwaway SQLite file
initialised from the project schema and pin that schedule timestamps must carry a
timezone, that only enabled schedules can be advanced, and that the receipt never
implies the scheduler actually produced a report.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.database import Database
from src.reporting.repository import ReportingRepository

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "19.1.1"


@pytest.fixture()
def repository(tmp_path):
    database = Database(tmp_path / "schedules.sqlite3")
    database.initialize(ROOT / "database" / "schema")
    return ReportingRepository(database), database


def _schedule(database):
    return database.execute_readonly("SELECT * FROM report_schedules")[0]


def test_mark_schedule_run_advances_last_and_next_run(repository):
    repo, database = repository
    repo.add_schedule(
        REFERENCE, "DAILY", timezone_name="Asia/Tehran", next_run_at="2026-12-25T10:00:00+03:30"
    )
    schedule_id = _schedule(database)["schedule_id"]

    receipt = repo.mark_schedule_run(
        schedule_id, "2026-12-25T10:05:00+03:30", "2026-12-26T10:00:00+03:30"
    )

    assert receipt == {"updated": True, "scheduler_execution_not_implied": True}
    row = _schedule(database)
    assert row["last_run_at"] == "2026-12-25T06:35:00+00:00"
    assert row["next_run_at"] == "2026-12-26T06:30:00+00:00"
    assert repo.due_schedules("2026-12-25T12:00:00+00:00") == []


def test_mark_schedule_run_requires_timezone_aware_timestamps(repository):
    repo, database = repository
    repo.add_schedule(REFERENCE, "WEEKLY", next_run_at="2026-12-25T10:00:00+03:30")
    schedule_id = _schedule(database)["schedule_id"]

    with pytest.raises(ValueError, match="run_at must include a timezone"):
        repo.mark_schedule_run(schedule_id, "2026-12-25T10:00:00", "2026-12-26T10:00:00+03:30")
    with pytest.raises(ValueError, match="next_run_at must include a timezone"):
        repo.mark_schedule_run(schedule_id, "2026-12-25T10:00:00+03:30", "2026-12-26T10:00:00")
    with pytest.raises(ValueError, match="run_at must be an ISO timestamp"):
        repo.mark_schedule_run(schedule_id, "not-a-date", "2026-12-26T10:00:00+03:30")
    assert _schedule(database)["last_run_at"] is None


def test_mark_schedule_run_rejects_unknown_schedule(repository):
    repo, database = repository
    repo.add_schedule(REFERENCE, "MONTHLY", next_run_at="2026-12-25T10:00:00+03:30")

    with pytest.raises(ValueError, match="enabled schedule not found"):
        repo.mark_schedule_run(
            "no-such-schedule", "2026-12-25T10:00:00+03:30", "2027-01-25T10:00:00+03:30"
        )
    assert _schedule(database)["last_run_at"] is None


def test_mark_schedule_run_does_not_touch_disabled_schedules(repository):
    repo, database = repository
    repo.add_schedule(REFERENCE, "DAILY", next_run_at="2026-12-25T10:00:00+03:30")
    schedule_id = _schedule(database)["schedule_id"]
    with database.connect() as connection:
        connection.execute(
            "UPDATE report_schedules SET enabled=0 WHERE schedule_id=?", (schedule_id,)
        )
        connection.commit()

    with pytest.raises(ValueError, match="enabled schedule not found"):
        repo.mark_schedule_run(
            schedule_id, "2026-12-25T10:05:00+03:30", "2026-12-26T10:00:00+03:30"
        )
    assert _schedule(database)["last_run_at"] is None
