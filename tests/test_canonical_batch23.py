import pytest
from src.indicators.canonical_batch23 import *
def test_all():
    assert buying_power_real(100, 50)["value"] == 2.0
    assert selling_power_real(100, 50)["value"] == 0.5
    assert avg_buy_sell_ratio(100, 50)["value"] == 2.0
    assert real_volume_buy_sell_ratio(100, 50)["value"] == 2.0
    assert inst_volume_buy_sell_ratio(100, 50)["value"] == 2.0
    assert net_real_money_inflow(100, 50, 10)["value"] == 500
    assert net_real_money_outflow(100, 50, 10)["value"] == -500
    assert smart_money_inflow_real(100, 50, 10)["value"] == 500
    assert smart_money_outflow_real(100, 50, 10)["value"] == 0
    assert real_inst_ownership_ratio(100, 50)["value"] == 2.0
    assert major_shareholders_change(100, 50)["change_pct"] == 1.0
    assert volume_to_monthly_avg(100, 50)["value"] == 2.0
    assert volume_to_base_volume(100, 50)["value"] == 2.0
    assert base_volume_fulfillment_pct(100, 50)["value"] == 200.0
    assert daily_trade_value(10, 100)["value"] == 1000
    assert small_trade_value(10, 100)["value"] == 1000
    assert value_to_monthly_avg(100, 50)["value"] == 2.0
    assert suspicious_volume(1000, 200)["is_suspicious"] == True
    assert suspicious_trade_value(10, 1000, 200)["is_suspicious"] == True
    assert buyers_sellers_ratio(100, 50)["value"] == 2.0
    assert per_capita_trades_ratio(100, 50)["value"] == 2.0
    assert active_buyers_sellers_ratio(100, 50)["value"] == 2.0
    assert buy_queue_index(100, 50)["value"] == 2.0
    assert sell_queue_index(100, 50)["value"] == 2.0
    assert buy_sell_queue_power_ratio(100, 50)["value"] == 2.0
    assert buy_queue_stability(5, 10)["value"] == 0.5
    assert sell_queue_stability(5, 10)["value"] == 0.5
    assert supply_demand_volume_ratio(100, 50)["value"] == 2.0
    assert supply_demand_value_ratio(100, 50)["value"] == 2.0
    assert order_changes(100, 50)["value"] == 50
    assert buy_pressure_index(100, 150)["value"] == 2/3
    assert sell_pressure_index(50, 150)["value"] == 1/3
    assert block_trade_ratio(100, 500)["value"] == 0.2
    assert wholesale_trade_ratio(100, 500)["value"] == 0.2
    assert closing_to_last_price_ratio(100, 100)["value"] == 1.0
    assert last_to_closing_gap(105, 100)["value"] == 5
    assert daily_volatility_pct(110, 100, 105)["value"] > 0
    assert range_used_pct(110, 100, 105)["value"] > 0
    r = consecutive_pos_neg_days([100, 101, 102, 101, 100])
    assert r["consecutive_pos"] == 0
    assert return_vs_total_index(0.05, 0.02)["value"] == 2.5
    assert return_vs_equal_index(0.05, 0.02)["value"] == 2.5
    assert relative_strength_vs_industry(0.05, 0.02)["value"] == pytest.approx(0.03, abs=1e-9)
    assert relative_strength_industry_vs_market(0.03, 0.01)["value"] == pytest.approx(0.02, abs=1e-9)
    assert turnover_to_free_float(1000, 500)["value"] == 2.0
    assert trade_value_to_market_cap(1000, 500)["value"] == 2.0
