import pytest
from src.derivatives.pricing import forward_price, swap_fixed_rate, black_scholes, implied_volatility, validate_option_quote
from src.derivatives.market_data import validate_contract, validate_vol_surface, term_structure

def test_forward_price(): assert forward_price(100,.05,1)==pytest.approx(105.1271096)
def test_swap_rate(): assert swap_fixed_rate([.99,.97],[.5,.5])>0
def test_black_scholes_call_put_parity():
    c=black_scholes(100,100,.03,.2,1,'call')['price']; p=black_scholes(100,100,.03,.2,1,'put')['price']
    assert c-p==pytest.approx(100-100*__import__('math').exp(-.03),abs=1e-8)
def test_greeks_signs():
    g=black_scholes(100,100,.03,.2,1); assert g['gamma']>0 and g['vega_per_1vol_point']>0 and 0<g['delta']<1
def test_implied_vol_roundtrip():
    px=black_scholes(100,105,.02,.31,.7,'call')['price']; assert implied_volatility(px,100,105,.02,.7,'call')==pytest.approx(.31,abs=1e-6)
def test_quote_validation(): assert validate_option_quote(100,100,1,2,3)['valid']
def test_contract_validation():
    r={'contract_code':'C1','underlying_code':'X','expiry_date':'2027-01-01','strike':100,'option_type':'CALL','multiplier':100,'source_id':'EXCHANGE','observed_at':'2026-12-14T10:00:00Z'}
    assert validate_contract(r)['valid']
def test_surface_validation_and_term_structure():
    pts=[{'expiry':'2027-01-01','strike':100,'implied_volatility':.2,'source_id':'x'},{'expiry':'2027-01-01','strike':110,'implied_volatility':.24,'source_id':'x'}]
    assert validate_vol_surface(pts)['valid']; assert term_structure(pts)[0]['median_iv']==pytest.approx(.22)
def test_empty_surface_rejected(): assert not validate_vol_surface([])['valid']
def test_invalid_option_type():
    r={'contract_code':'C1','underlying_code':'X','expiry_date':'2027','strike':100,'option_type':'WARRANT','multiplier':1,'source_id':'x','observed_at':'now'}
    assert not validate_contract(r)['valid']
