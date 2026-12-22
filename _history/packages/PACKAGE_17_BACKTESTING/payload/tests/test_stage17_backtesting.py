import pytest
from src.backtest.validation import validate_market_history, validate_signal_timing

def rows(): return [{'timestamp':'2026-01-01T00:00:00Z','close':100,'source_id':'src-a','adjustment_policy':'split_dividend_adjusted'},{'timestamp':'2026-01-02T00:00:00Z','close':101,'source_id':'src-a','adjustment_policy':'split_dividend_adjusted'}]
def test_sourced_history(): assert validate_market_history(rows())['valid']
def test_missing_source_rejected():
 x=rows(); x[0]['source_id']=''
 with pytest.raises(ValueError): validate_market_history(x)
def test_lookahead_rejected():
 with pytest.raises(ValueError): validate_signal_timing('2026-01-02T00:00:00Z','2026-01-01T00:00:00Z')
def test_mixed_adjustments_rejected():
 x=rows(); x[1]['adjustment_policy']='raw'
 with pytest.raises(ValueError): validate_market_history(x)
