import pytest

from src.strategy.adapter import to_backtest_signals
from src.strategy.attribution import attribute_strategy_returns
from src.strategy.contracts import validate_strategy_signal
from src.strategy.rules import build_strategy_weight_snapshots


HASH_A = "a" * 64
HASH_B = "b" * 64


def signal(signal_id, instrument, side, confidence, available, *, model="model-v1"):
    return {
        "signal_id": signal_id,
        "strategy_id": "momentum-research",
        "instrument_id": instrument,
        "model_id": model,
        "model_version": "1.2.0",
        "dataset_hash": HASH_A,
        "feature_schema_hash": HASH_B,
        "source_id": "research-pipeline",
        "side": side,
        "confidence": confidence,
        "generated_at": "2026-12-25T09:59:00Z",
        "available_at": available,
    }


def test_signal_contract_requires_lineage_and_valid_availability():
    valid = validate_strategy_signal(
        signal("sig-1", "A", "long", 0.8, "2026-12-25T10:00:00Z")
    )
    assert valid["signal_contract"] == "research_strategy_signal_v1"
    assert valid["order_submission"] is False
    invalid = signal("sig-2", "A", "long", 0.8, "2026-12-25T09:58:00Z")
    with pytest.raises(ValueError, match="before it was generated"):
        validate_strategy_signal(invalid)
    invalid = signal("sig-3", "A", "long", 1.2, "2026-12-25T10:00:00Z")
    with pytest.raises(ValueError, match="confidence"):
        validate_strategy_signal(invalid)


def test_hysteresis_rules_select_positions_and_preserve_cash_weight():
    signals = [
        signal("a0", "A", "long", 0.8, "2026-12-25T10:00:00Z"),
        signal("b0", "B", "long", 0.9, "2026-12-25T10:00:00Z"),
        signal("a1", "A", "long", 0.5, "2026-12-25T11:00:00Z"),
        signal("b1", "B", "flat", 0.0, "2026-12-25T11:00:00Z"),
        signal("a2", "A", "long", 0.3, "2026-12-25T12:00:00Z"),
        signal("c2", "C", "long", 0.95, "2026-12-25T12:00:00Z"),
        signal("c3", "C", "long", 0.99, "2026-12-25T13:00:00Z"),
    ]
    result = build_strategy_weight_snapshots(
        signals, universe=["A", "B", "C", "CASH"],
        entry_threshold=0.7, exit_threshold=0.4,
        max_positions=2, max_weight=0.4,
        as_of="2026-12-25T12:30:00Z",
    )
    assert result["status"] == "READY"
    assert len(result["snapshots"]) == 3
    assert result["excluded_future_signal_ids"] == ["c3"]
    first = result["snapshots"][0]
    assert first["weights"] == {"A": 0.4, "B": 0.4, "C": 0.0, "CASH": pytest.approx(0.2)}
    second = result["snapshots"][1]
    assert second["active_instruments"] == ["A"]
    assert second["cash_weight"] == pytest.approx(0.6)
    third = result["snapshots"][2]
    assert third["active_instruments"] == ["C"]
    assert sum(third["weights"].values()) == pytest.approx(1.0)
    assert third["future_signals_used"] is False


def test_strategy_to_backtest_adapter_validates_cash_and_chronology():
    snapshots = [
        {"signal_at": "2026-12-25T10:00:00Z", "weights": {"A": 0.6, "CASH": 0.4}},
        {"signal_at": "2026-12-25T11:00:00Z", "weights": {"A": 0.0, "CASH": 1.0}},
    ]
    result = to_backtest_signals(snapshots)
    assert result["execution_timing"] == "next_bar_open"
    assert result["cash_instrument_required"] is True
    assert result["signals"][0]["weights"]["CASH"] == 0.4
    with pytest.raises(ValueError, match="finite"):
        to_backtest_signals([
            {"signal_at": "2026-12-25T10:00:00Z", "weights": {"A": float("nan"), "CASH": 1.0}}
        ])
    with pytest.raises(ValueError, match="chronological"):
        to_backtest_signals([
            {"signal_at": "2026-12-25T11:00:00Z", "weights": {"A": 0.0, "CASH": 1.0}},
            {"signal_at": "2026-12-25T10:00:00Z", "weights": {"A": 0.6, "CASH": 0.4}},
        ])


def test_strategy_attribution_uses_prior_snapshot_and_model_lineage():
    snapshots = [{
        "signal_at": "2026-12-25T10:00:00Z",
        "weights": {"A": 0.6, "CASH": 0.4},
        "strategy_lineage": {
            "A": {"strategy_id": "momentum-research", "model_id": "model-v1"}
        },
    }]
    periods = [
        {"timestamp": "2026-12-25T11:00:00Z", "asset_returns": {"A": 0.1, "CASH": 0.0}},
        {"timestamp": "2026-12-25T12:00:00Z", "asset_returns": {"A": -0.05, "CASH": 0.0}},
    ]
    result = attribute_strategy_returns(snapshots, periods)
    assert result["periods"][0]["portfolio_return"] == pytest.approx(0.06)
    assert result["periods"][1]["portfolio_return"] == pytest.approx(-0.03)
    assert result["strategy_contributions"]["momentum-research"] == pytest.approx(0.03)
    assert result["model_contributions"]["model-v1"] == pytest.approx(0.03)


def test_strategy_attribution_requires_aligned_returns_and_timezones():
    with pytest.raises(ValueError, match="timezone"):
        attribute_strategy_returns(
            [{"signal_at": "2026-12-25T10:00:00", "weights": {"A": 1.0}}],
            [{"timestamp": "2026-12-25T11:00:00Z", "asset_returns": {"A": 0.1}}],
        )
