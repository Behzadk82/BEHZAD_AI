import pytest

from src.paper_trading.fill_simulator import simulate_virtual_rebalance
from src.paper_trading.ledger import VirtualPortfolioLedger
from src.paper_trading.reconciliation import reconcile_virtual_ledger
from src.paper_trading.risk_limits import validate_virtual_risk_limits


def test_virtual_ledger_hash_chain_idempotency_and_reconciliation():
    ledger = VirtualPortfolioLedger(starting_cash=10000, currency="IRR", ledger_id="test-ledger")
    buy = ledger.record_fill(
        idempotency_key="buy-1", instrument_id="A", side="buy",
        quantity=10, price=100, fee=10,
        timestamp="2026-12-25T10:00:00Z",
    )
    assert buy["status"] == "recorded"
    assert ledger.snapshot()["cash"] == pytest.approx(8990)
    assert ledger.snapshot()["positions"]["A"] == 10

    duplicate = ledger.record_fill(
        idempotency_key="buy-1", instrument_id="A", side="buy",
        quantity=10, price=100, fee=10,
        timestamp="2026-12-25T10:00:00Z",
    )
    assert duplicate["status"] == "duplicate"
    assert ledger.snapshot()["positions"]["A"] == 10
    with pytest.raises(ValueError, match="different fill payload"):
        ledger.record_fill(
            idempotency_key="buy-1", instrument_id="A", side="buy",
            quantity=9, price=100, fee=10,
            timestamp="2026-12-25T10:00:00Z",
        )

    ledger.record_fill(
        idempotency_key="sell-1", instrument_id="A", side="sell",
        quantity=5, price=110, fee=5,
        timestamp="2026-12-25T11:00:00Z",
    )
    assert ledger.snapshot()["cash"] == pytest.approx(9535)
    assert ledger.snapshot()["positions"]["A"] == 5
    assert ledger.verify_chain()["status"] == "VALID"
    assert reconcile_virtual_ledger(ledger)["status"] == "RECONCILED"


def test_virtual_ledger_rejects_insufficient_cash_oversell_and_excess_fee():
    ledger = VirtualPortfolioLedger(starting_cash=1000, currency="IRR")
    with pytest.raises(ValueError, match="insufficient virtual cash"):
        ledger.record_fill(
            idempotency_key="buy-large", instrument_id="A", side="buy",
            quantity=20, price=100, fee=0,
            timestamp="2026-12-25T10:00:00Z",
        )
    with pytest.raises(ValueError, match="exceeds virtual position"):
        ledger.record_fill(
            idempotency_key="sell", instrument_id="A", side="sell",
            quantity=1, price=100, fee=0,
            timestamp="2026-12-25T10:00:00Z",
        )
    with pytest.raises(ValueError, match="must not exceed fill notional"):
        ledger.record_fill(
            idempotency_key="buy-fee", instrument_id="A", side="buy",
            quantity=1, price=10, fee=11,
            timestamp="2026-12-25T10:00:00Z",
        )


def test_virtual_risk_limits_gate_position_cash_and_turnover():
    result = validate_virtual_risk_limits(
        {"A": 0.9, "CASH": 0.1},
        max_position_weight=0.5,
        min_cash_weight=0.2,
        max_turnover=0.5,
        observed_turnover=0.7,
    )
    assert result["status"] == "BLOCKED"
    assert "max_position_weight_exceeded:A" in result["violations"]
    assert "minimum_cash_weight_not_met" in result["violations"]
    assert "maximum_turnover_exceeded" in result["violations"]


def test_next_bar_virtual_rebalance_simulates_fills_and_reconciles():
    ledger = VirtualPortfolioLedger(starting_cash=10000, currency="IRR", ledger_id="paper-1")
    result = simulate_virtual_rebalance(
        ledger,
        target_weights={"A": 0.5, "B": 0.3, "CASH": 0.2},
        next_bar_prices={"A": 100, "B": 50},
        signal_at="2026-12-25T10:00:00Z",
        execution_at="2026-12-25T11:00:00Z",
        fee_bps=10, slippage_bps=5,
        max_position_weight=0.6,
        min_cash_weight=0.1,
        max_turnover=0.9,
    )
    assert result["status"] == "SIMULATED"
    assert result["execution_timing"] == "next_bar_open_simulation"
    assert result["signal_at"] < result["execution_at"]
    assert len(result["fills"]) == 2
    assert result["portfolio_after"]["positions"]["A"] > 0
    assert result["portfolio_after"]["positions"]["B"] > 0
    assert result["portfolio_after"]["cash"] > 0
    assert result["reconciliation"]["status"] == "RECONCILED"
    assert result["real_order_submission"] is False
    assert result["brokerage_connection"] is False


def test_virtual_rebalance_blocks_risk_breach_and_invalid_execution_order():
    ledger = VirtualPortfolioLedger(starting_cash=10000, currency="IRR")
    blocked = simulate_virtual_rebalance(
        ledger,
        target_weights={"A": 0.9, "CASH": 0.1},
        next_bar_prices={"A": 100},
        signal_at="2026-12-25T10:00:00Z",
        execution_at="2026-12-25T11:00:00Z",
        max_position_weight=0.5,
    )
    assert blocked["status"] == "BLOCKED_BY_RISK_LIMITS"
    assert blocked["fills"] == []
    assert ledger.snapshot()["cash"] == 10000

    with pytest.raises(ValueError, match="after the signal"):
        simulate_virtual_rebalance(
            ledger,
            target_weights={"A": 0.5, "CASH": 0.5},
            next_bar_prices={"A": 100},
            signal_at="2026-12-25T11:00:00Z",
            execution_at="2026-12-25T10:00:00Z",
        )



def test_virtual_rebalance_blocks_post_cost_cash_reserve_breach_before_writes():
    ledger = VirtualPortfolioLedger(starting_cash=10000, currency="IRR")
    result = simulate_virtual_rebalance(
        ledger,
        target_weights={"A": 0.99, "CASH": 0.01},
        next_bar_prices={"A": 100},
        signal_at="2026-12-25T10:00:00Z",
        execution_at="2026-12-25T11:00:00Z",
        fee_bps=10, slippage_bps=5,
        max_position_weight=1.0,
        min_cash_weight=0.01,
    )
    assert result["status"] == "BLOCKED_POST_COST_RISK_LIMITS"
    assert result["fills"] == []
    assert "post_cost_minimum_cash_weight_not_met" in result["risk_gate"]["violations"]
    assert ledger.snapshot()["cash"] == 10000



def test_virtual_ledger_detects_hash_chain_tampering():
    ledger = VirtualPortfolioLedger(starting_cash=5000, currency="IRR")
    ledger.events[0]["cash_delta"] = 4000
    assert ledger.verify_chain()["status"] == "INVALID"
    assert ledger.reconcile()["status"] == "DISCREPANCY"
