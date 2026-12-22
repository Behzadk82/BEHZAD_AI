import pytest
from src.indicators.stage02_iran_batch5 import free_float_change,volume_to_free_float_ratio,dividend_adjusted_return,equal_weight_index_return,rolling_symbol_index_correlation,IranIndicatorBatch5InputError

def test_free_float_change():
 x=free_float_change([100,120,None,90]); assert x["free_float_change_shares"]==[None,20.0,None,None]; assert x["free_float_change_pct"][0] is None and x["free_float_change_pct"][1] == pytest.approx(0.2) and x["free_float_change_pct"][2:] == [None,None]
def test_volume_float_ratio():
 assert volume_to_free_float_ratio([10,20],[100,0])==[0.1,None]
 with pytest.raises(IranIndicatorBatch5InputError): volume_to_free_float_ratio([1],[2,3])
def test_dividend_return():
 out=dividend_adjusted_return([100,110],[None,5]); assert out[0] is None and out[1] == pytest.approx(0.15)
def test_equal_weight(): assert equal_weight_index_return([[0.1,0.2],[0.3,None]])==[0.2,0.2]
def test_rolling_corr():
 out=rolling_symbol_index_correlation([1,2,3],[2,4,6],3); assert out[:2]==[None,None]; assert out[2]==pytest.approx(1.0)
def test_zero_variance(): assert rolling_symbol_index_correlation([1,1,1],[2,3,4],3)[2] is None
