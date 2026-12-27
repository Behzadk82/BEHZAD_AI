"""Contract tests for the Stage 03 technical-analysis CLI.

`src/technical_analysis/cli.py` is the operator entry point for catalog
inspection, database initialisation and health reporting, but it had no test.
These tests pin the command dispatch, JSON output and exit codes using a fake
service so no database is created or written.
"""

from __future__ import annotations

import json

import pytest

from src.technical_analysis import cli


class _FakeDatabase:
    path = "/tmp/behzad-ta.sqlite3"

    def __init__(self, health=None, tables=None):
        self._health = health if health is not None else {"ok": True}
        self._tables = tables if tables is not None else [{"name": "technical_analysis_runs"}]

    def health_check(self):
        return self._health

    def execute(self, *_args, **_kwargs):
        return self._tables


class _FakeService:
    def __init__(self, *_args, **_kwargs):
        self.db = _FakeDatabase()

    def initialize(self):
        return 4


@pytest.fixture(autouse=True)
def fake_service(monkeypatch):
    monkeypatch.setattr(cli, "TechnicalAnalysisService", _FakeService)


def _run(monkeypatch, argv):
    monkeypatch.setattr("sys.argv", ["behzad-technical-analysis", *argv])


def test_catalog_command_prints_capabilities_without_database(monkeypatch, capsys):
    _run(monkeypatch, ["catalog"])

    assert cli.main() == 0

    payload = json.loads(capsys.readouterr().out)
    assert set(payload) == {"capabilities", "acceptance"}
    assert payload["capabilities"]


def test_init_command_reports_migrations_and_path(monkeypatch, capsys):
    _run(monkeypatch, ["init"])

    assert cli.main() == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload == {"applied_migrations": 4, "database": "/tmp/behzad-ta.sqlite3"}


def test_health_command_reports_ok_when_database_and_table_exist(monkeypatch, capsys):
    _run(monkeypatch, ["health"])

    assert cli.main() == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["database"] == {"ok": True}
    assert payload["analysis_table"] is True
    assert payload["provenance_storage"] == "embedded_in_technical_analysis_runs.result_json"
    assert payload["capability_count"] > 0
    assert "acceptance" in payload


def test_health_command_fails_when_table_is_missing(monkeypatch, capsys):
    class _MissingTableService(_FakeService):
        def __init__(self, *_args, **_kwargs):
            self.db = _FakeDatabase(tables=[])

    monkeypatch.setattr(cli, "TechnicalAnalysisService", _MissingTableService)
    _run(monkeypatch, ["health"])

    assert cli.main() == 1
    assert json.loads(capsys.readouterr().out)["analysis_table"] is False


def test_health_command_fails_when_database_is_unhealthy(monkeypatch, capsys):
    class _UnhealthyService(_FakeService):
        def __init__(self, *_args, **_kwargs):
            self.db = _FakeDatabase(health={"ok": False})

    monkeypatch.setattr(cli, "TechnicalAnalysisService", _UnhealthyService)
    _run(monkeypatch, ["health"])

    assert cli.main() == 1


def test_unknown_command_is_rejected(monkeypatch):
    _run(monkeypatch, ["analyse"])

    with pytest.raises(SystemExit):
        cli.main()


def test_command_is_required(monkeypatch):
    _run(monkeypatch, [])

    with pytest.raises(SystemExit):
        cli.main()
