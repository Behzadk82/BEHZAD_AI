import math
import pytest
from src.indicators.stage02_iran_batch5_code105 import (
    free_float_change, volume_to_free_float_ratio, dividend_adjusted_return,
    equal_weight_index_return, rolling_symbol_index_correlation,
    IranIndicatorBatch5InputError,
)


def test_free_float_change_absolute_and_percent_with_nulls():
    out = free_float_change([100, 0, None], [125, 10, 20])
    assert out["free_float_change_shares"] == [25.0, 10.0, None]
    assert out["free_float_change_percent"] == [25.0, None, None]


def test_volume_to_free_float_ratio_and_zero_denominator():
    assert volume_to_free_float_ratio([25, 10, None], [100, 0, 50]) == [0.25, None, None]


def test_dividend_adjusted_return_with_initial_close_and_missing_values():
    assert dividend_adjusted_return([105, 110, None], [2, 1, 0], previous_close=100) == pytest.approx([0.07, 0.05714285714285714, None])
    assert dividend_adjusted_return([105, 110], [2, 1]) == [None, pytest.approx(6 / 105)]


def test_equal_weight_index_return_requires_complete_constituent_set():
    out = equal_weight_index_return({"AAA": [0.1, 0.0], "BBB": [0.0, None]})
    assert out["equal_weight_return"] == [0.05, None]
    assert out["constituent_count"] == [2, 2]


def test_rolling_symbol_index_correlation():
    out = rolling_symbol_index_correlation([1, 2, 3, 4], [2, 4, 6, 8], window=3)
    assert out[:2] == [None, None]
    assert out[2:] == pytest.approx([1.0, 1.0])


def test_rejects_bad_data_and_alignment():
    with pytest.raises(IranIndicatorBatch5InputError): free_float_change([1], [-1])
    with pytest.raises(IranIndicatorBatch5InputError): volume_to_free_float_ratio([1, 2], [1])
    with pytest.raises(IranIndicatorBatch5InputError): dividend_adjusted_return([1], [math.inf])
    with pytest.raises(IranIndicatorBatch5InputError): equal_weight_index_return({})
    with pytest.raises(IranIndicatorBatch5InputError): rolling_symbol_index_correlation([1], [1], window=1)
