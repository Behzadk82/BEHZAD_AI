import pytest
from src.indicators import stage02_iran_batch1 as m

def test_buying_power_ratio():
    assert m.retail_vs_institutional_buying_power([1000], [10], [2000], [10]) == [0.5]

def test_selling_power_ratio():
    assert m.retail_vs_institutional_selling_power([900], [3], [600], [6]) == [3.0]

def test_retail_averages_and_count_ratio():
    assert m.retail_average_buy_value([100, None, 50], [2, 1, 0]) == [50.0, None, None]
    assert m.retail_average_sell_value([90], [3]) == [30.0]
    assert m.buyer_seller_count_ratio([12, 4], [6, 0]) == [2.0, None]

def test_invalid_counts_and_lengths_rejected():
    with pytest.raises(m.IranIndicatorInputError):
        m.retail_average_buy_value([100], [-1])
    with pytest.raises(m.IranIndicatorInputError):
        m.buyer_seller_count_ratio([1, 2], [1])
    with pytest.raises(m.IranIndicatorInputError):
        m.retail_average_buy_value([100], [1.5])
