"""Stage 10 microstructure gaps: order-book quality, depth, pressure and
execution quality helpers that had no test reference at all.

Targets: `best_bid_ask`, `weighted_depth`, `participation_rate`,
`market_impact`, `auction_imbalance`, `book_pressure_by_level`,
`order_book_quality`, `liquidity_feature_availability`,
`iceberg_detection_status`, `execution_quality_report`.

Every test uses a small explicit synthetic order book so the arithmetic can be
checked by hand. The module is required to reject invalid books and to report
unavailable microstructure features instead of inventing them.
"""

from __future__ import annotations

import pytest

from src.market_intelligence.microstructure import (
    auction_imbalance,
    best_bid_ask,
    book_pressure_by_level,
    execution_quality_report,
    iceberg_detection_status,
    liquidity_feature_availability,
    market_impact,
    order_book_quality,
    participation_rate,
    slippage,
    weighted_depth,
)

BIDS = [(100.0, 10.0), (99.0, 20.0), (98.0, 30.0)]
ASKS = [(101.0, 15.0), (102.0, 25.0), (103.0, 35.0)]


def test_best_bid_ask_returns_the_top_of_book():
    assert best_bid_ask(BIDS, ASKS) == {"bid": 100.0, "ask": 101.0}


def test_best_bid_ask_rejects_empty_crossed_and_unsorted_books():
    with pytest.raises(ValueError, match="both sides are required"):
        best_bid_ask([], ASKS)
    with pytest.raises(ValueError, match="crossed or locked"):
        best_bid_ask([(102.0, 1.0)], [(101.0, 1.0)])
    with pytest.raises(ValueError, match="bids must be sorted descending"):
        best_bid_ask([(99.0, 1.0), (100.0, 1.0)], ASKS)
    with pytest.raises(ValueError, match="asks must be sorted ascending"):
        best_bid_ask(BIDS, [(102.0, 1.0), (101.0, 1.0)])


def test_weighted_depth_discounts_levels_further_from_the_reference():
    expected = 10.0 / 1.0 + 20.0 / 1.01 + 30.0 / 1.02

    assert weighted_depth(BIDS, 100.0) == pytest.approx(expected)
    assert weighted_depth(BIDS, 100.0) > weighted_depth(BIDS, 90.0)
    with pytest.raises(ValueError, match="side must be bid or ask"):
        weighted_depth(BIDS, 100.0, side="middle")
    with pytest.raises(ValueError, match="reference_price must be positive"):
        weighted_depth(BIDS, 0.0)


def test_participation_rate_is_quantity_over_market_volume():
    assert participation_rate(50, 1000) == pytest.approx(0.05)
    with pytest.raises(ValueError, match="invalid quantity or market volume"):
        participation_rate(-1, 1000)
    with pytest.raises(ValueError, match="invalid quantity or market volume"):
        participation_rate(10, 0)
    with pytest.raises(ValueError, match="must be numeric, not boolean"):
        participation_rate(True, 1000)


def test_market_impact_matches_slippage_in_both_directions():
    buy = market_impact(100.0, 101.0, "buy")
    sell = market_impact(100.0, 99.0, "sell")

    assert buy == slippage(100.0, 101.0, "buy")
    assert buy["absolute"] == pytest.approx(1.0)
    assert buy["bps"] == pytest.approx(100.0)
    assert sell["absolute"] == pytest.approx(1.0)
    assert sell["bps"] == pytest.approx(100.0)
    assert market_impact(100.0, 99.0, "buy")["absolute"] == pytest.approx(-1.0)


def test_auction_imbalance_is_the_normalized_volume_imbalance():
    assert auction_imbalance(60, 40) == pytest.approx(0.2)
    assert auction_imbalance(0, 0) is None
    with pytest.raises(ValueError, match="invalid volumes"):
        auction_imbalance(-1, 5)


def test_book_pressure_by_level_groups_depth_and_reports_imbalance():
    pressure = book_pressure_by_level(BIDS, ASKS, level_groups=(1, 3))

    assert pressure["1"] == {
        "bid_depth": pytest.approx(10.0),
        "ask_depth": pytest.approx(15.0),
        "imbalance": pytest.approx(-0.2),
    }
    assert pressure["3"]["bid_depth"] == pytest.approx(60.0)
    assert pressure["3"]["ask_depth"] == pytest.approx(75.0)
    assert pressure["3"]["imbalance"] == pytest.approx(-15.0 / 135.0)


def test_book_pressure_by_level_rejects_invalid_level_groups():
    with pytest.raises(ValueError, match="level groups must be positive integers"):
        book_pressure_by_level(BIDS, ASKS, level_groups=(0,))
    with pytest.raises(ValueError, match="level groups must be positive integers"):
        book_pressure_by_level(BIDS, ASKS, level_groups=(True,))


def test_order_book_quality_reports_measured_values_and_adapter_duty():
    quality = order_book_quality(BIDS, ASKS)

    assert quality["valid"] is True
    assert quality["best_bid"] == 100.0
    assert quality["best_ask"] == 101.0
    assert quality["spread"] == pytest.approx(1.0)
    assert quality["relative_spread"] == pytest.approx(1.0 / 100.5)
    assert quality["bid_levels"] == 3
    assert quality["ask_levels"] == 3
    assert quality["bid_depth"] == pytest.approx(60.0)
    assert quality["ask_depth"] == pytest.approx(75.0)
    assert quality["depth_imbalance"] == pytest.approx(-15.0 / 135.0)
    assert quality["feed_timestamp_validation"] == "must be performed by the data adapter"


def test_liquidity_feature_availability_never_claims_hidden_liquidity():
    availability = liquidity_feature_availability(
        has_order_book=True, has_timestamped_trades=False, has_order_level_feed=True
    )

    assert availability["order_book_metrics"] is True
    assert availability["trade_flow_metrics"] is False
    assert availability["order_level_metrics"] is True
    assert availability["hidden_liquidity"]["available"] is False
    assert availability["hidden_liquidity"]["value"] is None
    assert "OHLCV" in availability["hidden_liquidity"]["reason"]


def test_iceberg_detection_requires_history_and_never_returns_a_result():
    without_history = iceberg_detection_status(True, False)
    with_history = iceberg_detection_status(True, True)

    assert without_history["available"] is False
    assert with_history["available"] is True
    for status in (without_history, with_history):
        assert status["result"] is None
        assert status["automated_detection_implemented"] is False
        assert "order-level event history" in status["reason"].lower()


def test_execution_quality_report_adds_participation_when_volume_is_supplied():
    report = execution_quality_report(
        100.0, [101.0, 102.0], [10.0, 20.0], side="buy", market_volume=300.0
    )

    assert report["executed_quantity"] == pytest.approx(30.0)
    assert report["participation_rate"] == pytest.approx(0.1)
    assert report["market_volume_provided"] is True
    assert report["average_execution_price"] == pytest.approx((101.0 * 10 + 102.0 * 20) / 30)
    assert report["shortfall"] == pytest.approx((101.0 * 10 + 102.0 * 20) / 30 - 100.0)
    assert report["shortfall_bps"] == pytest.approx(report["shortfall"] / 100.0 * 10000)


def test_execution_quality_report_leaves_participation_unknown_without_volume():
    report = execution_quality_report(100.0, [101.0], [10.0])

    assert report["executed_quantity"] == pytest.approx(10.0)
    assert report["participation_rate"] is None
    assert report["market_volume_provided"] is False
    with pytest.raises(ValueError, match="matching non-empty arrays"):
        execution_quality_report(100.0, [101.0, 102.0], [10.0])
