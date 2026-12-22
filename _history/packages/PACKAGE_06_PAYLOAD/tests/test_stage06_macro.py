import tempfile
from pathlib import Path

import pytest

from src.core.database import Database
from src.macro.catalog import MACRO_INDICATOR_CATALOG, get_indicator_definition
from src.macro.engine import (
    MacroInputError, align_macro_series, lagged_correlation,
    macro_shock_transmission_analysis, derive_macro_metrics,
)
from src.macro.repository import MacroRepository, MacroRepositoryError


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo():
    tmp = tempfile.TemporaryDirectory()
    db = Database(Path(tmp.name) / "central.sqlite3")
    db.initialize(ROOT / "database" / "schema")
    yield MacroRepository(db)
    tmp.cleanup()


def test_catalog_covers_required_macro_domains():
    categories = {x["category"] for x in MACRO_INDICATOR_CATALOG.values()}
    assert categories == {
        "inflation", "rates", "gdp_growth", "liquidity", "fx", "budget",
        "trade", "activity_labor", "commodities_bonds",
    }
    assert get_indicator_definition("GDP_REAL")["frequencies"] == ("quarterly", "annual")


def test_register_series_and_source_is_explicitly_awaiting(repo):
    series_id = repo.register_series("CPI_INFLATION_YOY", "IR", "monthly")
    assert series_id == "MACRO:IR:CPI_INFLATION_YOY:monthly"
    rows = repo.awaiting_sources()
    assert len(rows) == 1
    assert rows[0]["source_status"] == "awaiting_source"
    assert rows[0]["source_id"] is None


def test_series_can_be_registered_for_multiple_countries(repo):
    repo.register_series("CPI_INDEX", "IR", "monthly")
    repo.register_series("CPI_INDEX", "US", "monthly")
    assert len(repo.coverage_report()) == 2


def test_series_frequency_contract_is_enforced(repo):
    with pytest.raises(MacroRepositoryError):
        repo.register_series("GDP_REAL", "IR", "monthly")


def test_verified_source_requires_identity(repo):
    with pytest.raises(MacroRepositoryError):
        repo.register_series("POLICY_RATE", "IR", "monthly", source_status="verified")


def test_observation_requires_source_provenance(repo):
    repo.register_series("CPI_INFLATION_YOY", "IR", "monthly")
    with pytest.raises(MacroRepositoryError):
        repo.record_observation(
            "CPI_INFLATION_YOY", "2026-01-01", "2026-01-31", 42.0, "",
            country_code="IR", frequency="monthly",
        )


def test_observation_preserves_provenance_and_is_idempotent(repo):
    repo.register_series("CPI_INFLATION_YOY", "IR", "monthly")
    args = dict(
        indicator_code="CPI_INFLATION_YOY", country_code="IR", frequency="monthly",
        period_start="2026-01-01", period_end="2026-01-31", value=42.5,
        source_reference="official-statistics-release:2026-01",
        source_published_at="2026-02-20T09:00:00+03:30",
        retrieved_at="2026-02-20T06:00:00Z", source_timezone="Asia/Tehran",
        raw_payload={"table": "CPI", "revision": 0},
    )
    first = repo.record_observation(**args)
    second = repo.record_observation(**args)
    assert first["status"] == "stored"
    assert second["status"] == "duplicate"
    rows = repo.observations("CPI_INFLATION_YOY", country_code="IR")
    assert len(rows) == 1
    assert rows[0]["source_reference"] == args["source_reference"]
    assert rows[0]["source_published_at"] == "2026-02-20T05:30:00+00:00"
    assert rows[0]["retrieved_at"] == "2026-02-20T06:00:00+00:00"
    assert '"revision":0' in rows[0]["raw_payload_json"]


def test_observation_rejects_timezone_naive_published_time(repo):
    repo.register_series("CPI_INFLATION_YOY", "IR", "monthly")
    with pytest.raises(MacroRepositoryError):
        repo.record_observation(
            "CPI_INFLATION_YOY", "2026-01-01", "2026-01-31", 10,
            "official-source", country_code="IR", frequency="monthly",
            source_published_at="2026-02-20T09:00:00",
        )


def test_observation_rejects_nonfinite_values(repo):
    repo.register_series("CPI_INFLATION_YOY", "IR", "monthly")
    with pytest.raises(MacroRepositoryError):
        repo.record_observation(
            "CPI_INFLATION_YOY", "2026-01-01", "2026-01-31", float("nan"),
            "official-source", country_code="IR", frequency="monthly",
        )


def test_ambiguous_series_requires_country_and_frequency(repo):
    repo.register_series("POLICY_RATE", "IR", "daily")
    repo.register_series("POLICY_RATE", "IR", "monthly")
    with pytest.raises(MacroRepositoryError):
        repo.record_observation(
            "POLICY_RATE", "2026-01-01", "2026-01-01", 20,
            "official-source", country_code="IR",
        )


def test_release_calendar_stores_schedule_and_actual_release(repo):
    repo.register_series("POLICY_RATE", "IR", "monthly")
    result = repo.record_release(
        "IR_POLICY_RATE", "Policy rate release",
        "2026-02-21T10:00:00+03:30", "official-calendar:2026",
        series_code="POLICY_RATE", country_code="IR",
        actual_published_at="2026-02-21T10:12:00+03:30",
        source_timezone="Asia/Tehran", status="released",
    )
    assert result["status"] == "stored"
    rows = repo.database.execute("SELECT * FROM macro_release_calendar")
    assert rows[0]["status"] == "released"
    assert rows[0]["scheduled_at"] == "2026-02-21T06:30:00+00:00"


def test_release_requires_timezone_and_source(repo):
    with pytest.raises(MacroRepositoryError):
        repo.record_release("X", "Release", "2026-02-21T10:00:00", "official")


def test_alignment_uses_exact_common_periods_without_interpolation():
    aligned = align_macro_series({
        "CPI": [
            {"period_end": "2026-01-31", "value": 10, "frequency": "monthly"},
            {"period_end": "2026-02-28", "value": 11, "frequency": "monthly"},
            {"period_end": "2026-03-31", "value": 12, "frequency": "monthly"},
        ],
        "FX": [
            {"period_end": "2026-02-28", "value": 100, "frequency": "monthly"},
            {"period_end": "2026-03-31", "value": 110, "frequency": "monthly"},
            {"period_end": "2026-04-30", "value": 120, "frequency": "monthly"},
        ],
    })
    assert aligned["periods"] == ["2026-02-28", "2026-03-31"]
    assert aligned["series"]["CPI"] == [11.0, 12.0]
    assert aligned["interpolation_applied"] is False
    assert aligned["dropped_periods"]["FX"] == ["2026-04-30"]


def test_alignment_rejects_frequency_mismatch():
    with pytest.raises(MacroInputError):
        align_macro_series({
            "A": [{"period_end": "2026-01-31", "value": 1, "frequency": "monthly"},
                  {"period_end": "2026-02-28", "value": 2, "frequency": "monthly"}],
            "B": [{"period_end": "2026-01-31", "value": 1, "frequency": "quarterly"},
                  {"period_end": "2026-02-28", "value": 2, "frequency": "quarterly"}],
        })


def test_alignment_rejects_duplicate_periods():
    with pytest.raises(MacroInputError):
        align_macro_series({
            "A": [{"period_end": "2026-01-31", "value": 1},
                  {"period_end": "2026-01-31", "value": 2}],
            "B": [{"period_end": "2026-01-31", "value": 1},
                  {"period_end": "2026-02-28", "value": 2}],
        })


def test_lagged_correlation_defines_leading_series_direction():
    result = lagged_correlation([1, 2, 3, 4, 5], [0, 1, 2, 3, 4], max_lag=1)
    assert result["results"][1]["lag_periods"] == 1
    assert result["results"][1]["correlation"] == pytest.approx(1.0)
    assert result["causality_claimed"] is False


def test_shock_transmission_includes_real_flow_series_only_when_supplied():
    result = macro_shock_transmission_analysis(
        "POLICY_RATE", "FX_MARKET", [1, 2, 3, 4, 5],
        [5, 4, 3, 2, 1], "monthly", max_lag=1,
        capital_flow_series_code="CAPITAL_FLOWS",
        capital_flow_values=[10, 12, 14, 16, 18],
    )
    assert result["shock_to_target"]["results"][0]["correlation"] == pytest.approx(-1.0)
    assert result["shock_to_capital_flow"] is not None
    assert result["synthetic_data_used"] is False
    assert result["causality_claimed"] is False


def test_shock_transmission_requires_named_capital_flow_series():
    with pytest.raises(MacroInputError):
        macro_shock_transmission_analysis(
            "RATE", "FX", [1, 2, 3], [3, 2, 1], "monthly",
            capital_flow_values=[1, 2, 3],
        )


def test_derived_macro_metrics_use_explicit_inputs():
    result = derive_macro_metrics({
        "nominal_rate": 0.30, "inflation_rate": 0.20,
        "long_bond_yield": 0.25, "short_bond_yield": 0.20,
        "exports": 150, "imports": 120,
        "budget_balance": -30, "gdp": 300,
    })
    assert result["status"] == "calculated"
    assert result["metrics"]["trade_balance"] == 30
    assert result["metrics"]["budget_balance_to_gdp"] == pytest.approx(-0.1)
    assert result["metrics"]["yield_curve_slope"] == pytest.approx(0.05)


def test_derived_metrics_do_not_invent_missing_values():
    result = derive_macro_metrics({"nominal_rate": 0.2})
    assert result["status"] == "unavailable"
    assert result["metrics"] == {}


def test_transmission_analysis_is_persisted_with_causality_disabled(repo):
    repo.register_series("POLICY_RATE", "IR", "monthly")
    result = macro_shock_transmission_analysis(
        "POLICY_RATE", "FX_MARKET", [1, 2, 3, 4], [4, 3, 2, 1], "monthly", 1
    )
    analysis_id = repo.persist_transmission_analysis({
        "shock_series_code": "POLICY_RATE",
        "target_series_code": "FX_MARKET",
        "frequency": "monthly", "max_lag": 1, "sample_count": 4,
        **result,
    }, {"source": "official-source-references", "observation_ids": []})
    row = repo.database.execute(
        "SELECT causality_claimed,provenance_json FROM macro_transmission_analyses WHERE analysis_id=?",
        (analysis_id,),
    )[0]
    assert row["causality_claimed"] == 0
    assert "observation_ids" in row["provenance_json"]


def test_repository_health_and_coverage(repo):
    repo.register_series("GDP_REAL", "IR", "quarterly")
    assert repo.health_check()["ok"] is True
    coverage = repo.coverage_report()
    assert coverage[0]["source_status"] == "awaiting_source"
    assert coverage[0]["observation_count"] == 0
