"""Contract tests for the indicator CLIs (Stage 02).

`src/indicators/cli.py` and `src/indicators/advanced_cli.py` are the operator
entry points for calculating indicators, but neither had any test. These tests
pin the command dispatch contract with a fake service so no database is touched:
argument parsing, JSON output on stdout, and exit codes.
"""

from __future__ import annotations

import json

import pytest

from src.indicators import advanced_cli, cli


class _FakeDatabase:
    path = "/tmp/behzad-test.sqlite3"

    def execute(self, *_args, **_kwargs):
        return [{"indicator_id": "IND-1", "name": "SMA"}]


class _FakeService:
    calls = []

    def __init__(self, *_args, **_kwargs):
        self.db = _FakeDatabase()
        _FakeService.calls.append(("init",))

    def initialize(self):
        return 3

    def register_catalog(self):
        return 12

    def catalog(self):
        return {"SMA": {"category": "trend"}}

    def calculate(self, name, data, params, instrument_id, timeframe, persist):
        _FakeService.calls.append((name, data, params, instrument_id, timeframe, persist))
        return {"indicator": name, "values": [1.0, 2.0], "persisted": persist}


@pytest.fixture(autouse=True)
def fake_services(monkeypatch):
    _FakeService.calls = []
    monkeypatch.setattr(cli, "IndicatorService", _FakeService)
    monkeypatch.setattr(advanced_cli, "AdvancedIndicatorService", _FakeService)
    yield
    _FakeService.calls = []


def test_basic_cli_init_reports_migrations_and_database(capsys):
    assert cli.main(["init"]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload == {
        "applied_migrations": 3,
        "registered_indicators": 12,
        "database": "/tmp/behzad-test.sqlite3",
    }


def test_basic_cli_catalog_returns_json(capsys):
    assert cli.main(["catalog"]) == 0

    assert json.loads(capsys.readouterr().out) == {"SMA": {"category": "trend"}}


def test_basic_cli_calculate_parses_json_arguments(capsys):
    exit_code = cli.main(
        [
            "calculate",
            "SMA",
            "--input-json",
            '{"close": [1, 2, 3]}',
            "--params-json",
            '{"period": 3}',
            "--instrument-id",
            "IRO1",
            "--timeframe",
            "1d",
            "--no-persist",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["indicator"] == "SMA"
    assert payload["persisted"] is False
    assert _FakeService.calls[-1] == (
        "SMA",
        {"close": [1, 2, 3]},
        {"period": 3},
        "IRO1",
        "1d",
        False,
    )


def test_basic_cli_failure_returns_error_json_and_nonzero_exit(capsys, monkeypatch):
    def explode(*_args, **_kwargs):
        raise RuntimeError("calculation failed")

    monkeypatch.setattr(_FakeService, "catalog", explode)

    assert cli.main(["catalog"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"ok": False, "error": "calculation failed"}


def test_basic_cli_requires_a_command(capsys):
    with pytest.raises(SystemExit):
        cli.main([])


def test_basic_cli_requires_input_json(capsys):
    with pytest.raises(SystemExit):
        cli.main(["calculate", "SMA"])


def test_advanced_cli_init_and_catalog(capsys):
    assert advanced_cli.main(["init"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["registered_indicators"] == 12

    assert advanced_cli.main(["catalog"]) == 0
    catalog_payload = json.loads(capsys.readouterr().out)
    assert catalog_payload == [{"indicator_id": "IND-1", "name": "SMA"}]


def test_advanced_cli_calculate_passes_parameters(capsys):
    assert (
        advanced_cli.main(
            [
                "calculate",
                "EMA",
                "--input-json",
                '{"close": [1, 2, 3]}',
                "--params-json",
                '{"period": 2}',
            ]
        )
        == 0
    )

    payload = json.loads(capsys.readouterr().out)
    assert payload["values"] == [1.0, 2.0]
    assert payload["persisted"] is True
    assert _FakeService.calls[-1][0] == "EMA"
    assert _FakeService.calls[-1][4] == "1d"


def test_advanced_cli_failure_returns_error_json(capsys, monkeypatch):
    def explode(*_args, **_kwargs):
        raise ValueError("bad input")

    monkeypatch.setattr(_FakeService, "calculate", explode)

    assert (
        advanced_cli.main(
            ["calculate", "EMA", "--input-json", "{}"],
        )
        == 1
    )
    assert json.loads(capsys.readouterr().out) == {"ok": False, "error": "bad input"}
