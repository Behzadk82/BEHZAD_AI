import math
import pytest
from src.indicators.stage02_iran_batch4 import (
    queue_buy_sell_state, buy_sell_order_volume_ratio,
    retail_institutional_ownership_change, order_power_ratio,
    block_trade_value, IranIndicatorBatch4InputError,
)

def test_queue_state_uses_snapshot_values_and_preserves_nulls():
    out=queue_buy_sell_state([100,50,None,0],[20,100,10,0])
    assert out['queue_imbalance'] == pytest.approx([80/120,-50/150,None,None])
    assert out['queue_state'] == ['buy_queue','sell_queue',None,'empty']

def test_buy_sell_order_volume_ratio():
    assert buy_sell_order_volume_ratio([200,100,None],[100,0,20]) == [2.0,None,None]

def test_ownership_change_keeps_retail_and_institutional_separate():
    out=retail_institutional_ownership_change([20,10],[5,20],[8,7],[10,2])
    assert out == {'retail_net_change':[15,-10],'institutional_net_change':[-2,5]}

def test_order_power_ratio_uses_average_trade_values():
    assert order_power_ratio([1000,100],[10,0],[500,20],[5,2]) == [1.0,None]

def test_block_trade_value_is_source_passthrough_and_validated():
    assert block_trade_value([1000,None,250]) == [1000.0,None,250.0]
    with pytest.raises(IranIndicatorBatch4InputError): block_trade_value([-1])

def test_rejects_misaligned_and_nonfinite_data():
    with pytest.raises(IranIndicatorBatch4InputError): buy_sell_order_volume_ratio([1,2],[1])
    with pytest.raises(IranIndicatorBatch4InputError): block_trade_value([math.inf])
