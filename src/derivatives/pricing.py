"""Derivative pricing utilities with explicit assumptions and validation."""
from math import exp, log, sqrt, erf, pi, isfinite


def _finite(name,x):
    if isinstance(x,bool) or not isinstance(x,(int,float)):
        raise ValueError(f'{name} must be numeric')
    if not isfinite(x):
        raise ValueError(f'{name} must be finite')
    return float(x)


def _positive(name,x):
    value=_finite(name,x)
    if value<=0: raise ValueError(f'{name} must be positive')
    return value


def forward_price(spot, rate, maturity, dividend_yield=0.0):
    spot=_positive('spot',spot)
    rate=_finite('rate',rate)
    dividend_yield=_finite('dividend_yield',dividend_yield)
    maturity=_finite('maturity',maturity)
    if maturity<0: raise ValueError('maturity must be non-negative')
    return spot*exp((rate-dividend_yield)*maturity)

def swap_fixed_rate(discount_factors, accrual_fractions):
    if not isinstance(discount_factors,(list,tuple)) or not isinstance(accrual_fractions,(list,tuple)):
        raise ValueError('aligned non-empty schedules required')
    if not discount_factors or len(discount_factors)!=len(accrual_fractions): raise ValueError('aligned non-empty schedules required')
    discount_factors=[_finite('discount_factor',x) for x in discount_factors]
    accrual_fractions=[_finite('accrual_fraction',x) for x in accrual_fractions]
    if any(x<=0 for x in discount_factors) or any(x<=0 for x in accrual_fractions): raise ValueError('discount factors and accruals must be positive')
    annuity=sum(d*a for d,a in zip(discount_factors,accrual_fractions))
    if annuity<=0: raise ValueError('invalid annuity')
    return (1-discount_factors[-1])/annuity

def _cdf(x): return 0.5*(1+erf(x/sqrt(2)))
def _pdf(x): return exp(-0.5*x*x)/sqrt(2*pi)

def black_scholes(spot,strike,rate,volatility,maturity,option='call',dividend_yield=0.0):
    spot=_positive('spot',spot); strike=_positive('strike',strike); volatility=_positive('volatility',volatility)
    rate=_finite('rate',rate); dividend_yield=_finite('dividend_yield',dividend_yield); maturity=_finite('maturity',maturity)
    if maturity<=0: raise ValueError('maturity must be positive')
    if option not in ('call','put'): raise ValueError('option must be call or put')
    srt=volatility*sqrt(maturity); d1=(log(spot/strike)+(rate-dividend_yield+0.5*volatility**2)*maturity)/srt; d2=d1-srt
    disc_s=spot*exp(-dividend_yield*maturity); disc_k=strike*exp(-rate*maturity)
    if option=='call': price=disc_s*_cdf(d1)-disc_k*_cdf(d2); delta=exp(-dividend_yield*maturity)*_cdf(d1); theta=(-disc_s*_pdf(d1)*volatility/(2*sqrt(maturity))-rate*disc_k*_cdf(d2)+dividend_yield*disc_s*_cdf(d1))/365
    else: price=disc_k*_cdf(-d2)-disc_s*_cdf(-d1); delta=exp(-dividend_yield*maturity)*(_cdf(d1)-1); theta=(-disc_s*_pdf(d1)*volatility/(2*sqrt(maturity))+rate*disc_k*_cdf(-d2)-dividend_yield*disc_s*_cdf(-d1))/365
    gamma=exp(-dividend_yield*maturity)*_pdf(d1)/(spot*srt); vega=disc_s*_pdf(d1)*sqrt(maturity)/100
    rho=(strike*maturity*exp(-rate*maturity)*(_cdf(d2) if option=='call' else -_cdf(-d2)))/100
    return {'price':price,'delta':delta,'gamma':gamma,'vega_per_1vol_point':vega,'theta_per_day':theta,'rho_per_1rate_point':rho,'model':'BLACK_SCHOLES','assumptions':['European exercise','constant volatility','continuous rates and dividend yield']}

def implied_volatility(market_price,spot,strike,rate,maturity,option='call',dividend_yield=0.0,tolerance=1e-8,max_iterations=200):
    market_price=_positive('market_price',market_price)
    tolerance=_positive('tolerance',tolerance)
    if isinstance(max_iterations,bool) or not isinstance(max_iterations,int) or max_iterations<1: raise ValueError('max_iterations must be a positive integer')
    lo,hi=1e-6,5.0
    for _ in range(max_iterations):
        mid=(lo+hi)/2; value=black_scholes(spot,strike,rate,mid,maturity,option,dividend_yield)['price']
        if abs(value-market_price)<tolerance: return mid
        if value>market_price: hi=mid
        else: lo=mid
    raise ValueError('implied volatility did not converge; check quote, model and bounds')

def validate_option_quote(underlying, strike, maturity, bid, ask, last=None):
    fields={'underlying':underlying,'strike':strike,'maturity':maturity,'bid':bid,'ask':ask}
    if last is not None: fields['last']=last
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) for v in fields.values()):
        return {'valid':False,'issues':['NON_FINITE_OR_NON_NUMERIC_INPUT'],'mid':None}
    issues=[]
    if underlying<=0 or strike<=0: issues.append('NON_POSITIVE_UNDERLYING_OR_STRIKE')
    if maturity<=0: issues.append('NON_POSITIVE_MATURITY')
    if bid<0 or ask<0 or ask<bid: issues.append('INVALID_BID_ASK')
    if last is not None and last<0: issues.append('NEGATIVE_LAST_PRICE')
    return {'valid':not issues,'issues':issues,'mid':(bid+ask)/2 if not issues else None}
