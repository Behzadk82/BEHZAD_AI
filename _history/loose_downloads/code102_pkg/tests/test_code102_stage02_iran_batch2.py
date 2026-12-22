import pytest
from src.indicators.stage02_iran_batch2 import (
    retail_buy_sell_volume_ratio, retail_money_inflow, retail_money_outflow,
    retail_net_cash_flow, retail_small_trade_value,
    IranIndicatorBatch2InputError,
)

def test_volume_ratio_and_zero_denominator():
    assert retail_buy_sell_volume_ratio([20, 10, None], [10, 0, 5]) == [2.0, None, None]

def test_inflow_outflow_and_signed_flow_are_distinct():
    buy, sell = [120, 80, 50], [90, 110, 50]
    assert retail_money_inflow(buy, sell) == [30, 0, 0]
    assert retail_money_outflow(buy, sell) == [0, 30, 0]
    assert retail_net_cash_flow(buy, sell) == [30, -30, 0]

def test_small_trade_turnover_excludes_block_trades():
    assert retail_small_trade_value([1000, None], [250, 10]) == [750, None]
    with pytest.raises(IranIndicatorBatch2InputError):
        retail_small_trade_value([100], [101])

def test_input_validation_and_alignment():
    with pytest.raises(IranIndicatorBatch2InputError):
        retail_buy_sell_volume_ratio([1, 2], [1])
    with pytest.raises(IranIndicatorBatch2InputError):
        retail_money_inflow([-1], [0])
