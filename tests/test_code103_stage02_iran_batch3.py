import pytest
from src.indicators.stage02_iran_batch3 import (
    IranIndicatorBatch3InputError, turnover_to_market_cap_ratio,
    suspicious_volume_flag, volume_to_monthly_average_ratio,
    active_buyer_code_count, active_seller_code_count,
)

def test_turnover_to_market_cap_ratio_and_null_denominator():
    assert turnover_to_market_cap_ratio([10, 5, None], [100, 0, 20]) == [0.1, None, None]

def test_suspicious_volume_is_a_threshold_flag_not_a_signal():
    assert suspicious_volume_flag([300, 299, None, 100], [100, 100, 100, 0]) == [1.0, 0.0, None, None]
    assert suspicious_volume_flag([250], [100], threshold=2.5) == [1.0]

def test_monthly_volume_ratio():
    assert volume_to_monthly_average_ratio([120, 80, 10], [100, 0, None]) == [1.2, None, None]

def test_active_code_counts_are_integer_source_values():
    assert active_buyer_code_count([12, None]) == [12, None]
    assert active_seller_code_count([8]) == [8]
    with pytest.raises(IranIndicatorBatch3InputError):
        active_buyer_code_count([1.5])

def test_validation_rejects_bad_units_and_thresholds():
    with pytest.raises(IranIndicatorBatch3InputError):
        turnover_to_market_cap_ratio([10], [-1])
    with pytest.raises(IranIndicatorBatch3InputError):
        suspicious_volume_flag([10], [1], threshold=0)
    with pytest.raises(IranIndicatorBatch3InputError):
        volume_to_monthly_average_ratio([1, 2], [1])
