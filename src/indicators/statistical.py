"""Phase 02.7 - Statistical and mathematical indicators."""
from __future__ import annotations
import math
import random


class StatisticalInputError(ValueError):
    pass


def _v(values):
    try:
        x=[float(z) for z in values if z is not None]
    except (TypeError,ValueError) as e:
        raise StatisticalInputError("numeric series required") from e
    if any(not math.isfinite(z) for z in x):
        raise StatisticalInputError("non-finite value")
    return x


def _paired(a,b):
    x=[None if z is None else float(z) for z in a]
    y=[None if z is None else float(z) for z in b]
    if len(x)!=len(y): raise StatisticalInputError("series lengths differ")
    return [(u,v) for u,v in zip(x,y) if u is not None and v is not None]


def _mean(x):
    return sum(x)/len(x) if x else None


def _variance(x):
    if len(x)<2: return None
    m=_mean(x)
    return sum((z-m)**2 for z in x)/(len(x)-1)


def _cov(x,y):
    if len(x)!=len(y) or len(x)<2: return None
    mx,my=_mean(x),_mean(y)
    return sum((a-mx)*(b-my) for a,b in zip(x,y))/(len(x)-1)


def _corr(x,y):
    c=_cov(x,y); vx=_variance(x); vy=_variance(y)
    if c is None or not vx or not vy: return None
    return c/math.sqrt(vx*vy)


def _rolling(x,period,fn):
    if period<1: raise StatisticalInputError("period must be positive")
    out=[None]*len(x)
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if all(z is not None for z in w):
            out[i]=fn(w)
    return out


def standard_score(values,period=20):
    x=[None if z is None else float(z) for z in values]
    def f(w):
        s=math.sqrt(_variance(w) or 0)
        return 0.0 if s==0 else (w[-1]-_mean(w))/s
    return _rolling(x,period,f)


def linear_regression_slope(values,period=20):
    x=[None if z is None else float(z) for z in values]
    def f(w):
        n=len(w); xm=(n-1)/2; ym=_mean(w)
        den=sum((i-xm)**2 for i in range(n))
        return sum((i-xm)*(z-ym) for i,z in enumerate(w))/den
    return _rolling(x,period,f)


def r_squared(x,y):
    p=_paired(x,y); a=[z[0] for z in p]; b=[z[1] for z in p]
    c=_corr(a,b)
    return None if c is None else c*c


def correlation_coefficient(x,y,period=None):
    p=_paired(x,y)
    if period is None:
        return _corr([z[0] for z in p],[z[1] for z in p])
    if period<2: raise StatisticalInputError("period must be >= 2")
    out=[None]*len(p)
    for i in range(period-1,len(p)):
        w=p[i-period+1:i+1]
        out[i]=_corr([z[0] for z in w],[z[1] for z in w])
    return out


def covariance(x,y,period=None):
    p=_paired(x,y)
    if period is None:
        return _cov([z[0] for z in p],[z[1] for z in p])
    if period<2: raise StatisticalInputError("period must be >= 2")
    out=[None]*len(p)
    for i in range(period-1,len(p)):
        w=p[i-period+1:i+1]
        out[i]=_cov([z[0] for z in w],[z[1] for z in w])
    return out


def beta(asset_returns,benchmark_returns):
    p=_paired(asset_returns,benchmark_returns)
    a=[z[0] for z in p]; b=[z[1] for z in p]
    v=_variance(b)
    return None if not v else _cov(a,b)/v


def alpha(asset_returns,benchmark_returns,risk_free=0.0,periods=1):
    b=beta(asset_returns,benchmark_returns)
    p=_paired(asset_returns,benchmark_returns)
    if b is None or not p: return None
    ar=_mean([z[0] for z in p]); br=_mean([z[1] for z in p])
    return ar-risk_free/periods-b*(br-risk_free/periods)


def sharpe_ratio(returns,risk_free=0.0,annualization=252):
    x=_v(returns)
    if len(x)<2: return None
    sd=math.sqrt(_variance(x) or 0)
    return None if sd==0 else (_mean(x)-risk_free)*math.sqrt(annualization)/sd


def sortino_ratio(returns,target=0.0,annualization=252):
    x=_v(returns)
    if not x: return None
    downside=[min(0,z-target)**2 for z in x]
    dd=math.sqrt(sum(downside)/len(downside))
    return None if dd==0 else (_mean(x)-target)*math.sqrt(annualization)/dd


def information_ratio(asset_returns,benchmark_returns,annualization=252):
    p=_paired(asset_returns,benchmark_returns)
    if len(p)<2: return None
    active=[a-b for a,b in p]
    sd=math.sqrt(_variance(active) or 0)
    return None if sd==0 else _mean(active)/sd*math.sqrt(annualization)


def treynor_ratio(asset_returns,benchmark_returns,risk_free=0.0):
    b=beta(asset_returns,benchmark_returns)
    p=_paired(asset_returns,benchmark_returns)
    if b in (None,0) or not p: return None
    return (_mean([a for a,_ in p])-risk_free)/b


def maximum_drawdown(values):
    x=_v(values)
    if not x: return None
    peak=x[0]; worst=0.0
    for z in x:
        peak=max(peak,z)
        if peak!=0: worst=min(worst,(z-peak)/abs(peak))
    return worst


def calmar_ratio(returns,annualization=252):
    x=_v(returns)
    if not x: return None
    wealth=1.0; curve=[]
    for z in x:
        wealth*=1+z
        curve.append(wealth)
    dd=abs(maximum_drawdown(curve) or 0)
    annual=(wealth**(annualization/len(x))-1) if wealth>0 else None
    return None if not dd or annual is None else annual/dd


def hurst_exponent(values,max_lag=20):
    x=_v(values)
    lags=[]; tau=[]
    for lag in range(2,min(max_lag,len(x)//2)+1):
        dif=[x[i+lag]-x[i] for i in range(len(x)-lag)]
        sd=math.sqrt(_variance(dif) or 0)
        if sd>0: lags.append(math.log(lag)); tau.append(math.log(sd))
    if len(lags)<2: return None
    return _cov(lags,tau)/(_variance(lags) or 1e-12)


def entropy(values,bins=10):
    x=_v(values)
    if not x: return None
    if bins<2: raise StatisticalInputError("bins must be >= 2")
    lo,hi=min(x),max(x)
    if lo==hi: return 0.0
    counts=[0]*bins
    for z in x:
        i=min(bins-1,int((z-lo)/(hi-lo)*bins))
        counts[i]+=1
    n=len(x)
    return -sum((c/n)*math.log(c/n) for c in counts if c)


def fractal_dimension(values):
    x=_v(values)
    if len(x)<3: return None
    length=sum(abs(x[i]-x[i-1]) for i in range(1,len(x)))
    span=max(x)-min(x)
    if length==0 or span==0: return 1.0
    return 1+math.log(length/span)/math.log(len(x))


def rolling_volatility(returns,period=20,annualization=252):
    x=[None if z is None else float(z) for z in returns]
    return _rolling(x,period,lambda w:math.sqrt(_variance(w) or 0)*math.sqrt(annualization))


def skewness(values):
    x=_v(values); m=_mean(x)
    if len(x)<3: return None
    sd=math.sqrt(_variance(x) or 0)
    return None if sd==0 else sum(((z-m)/sd)**3 for z in x)/len(x)


def kurtosis(values):
    x=_v(values); m=_mean(x)
    if len(x)<4: return None
    sd=math.sqrt(_variance(x) or 0)
    return None if sd==0 else sum(((z-m)/sd)**4 for z in x)/len(x)-3


def percentile_rank(values,period=20):
    x=[None if z is None else float(z) for z in values]
    def f(w):
        return 100*sum(z<=w[-1] for z in w)/len(w)
    return _rolling(x,period,f)


def quantile_regression(x,y,quantile=.5):
    p=_paired(x,y)
    if not 0<quantile<1: raise StatisticalInputError("quantile must be between 0 and 1")
    if len(p)<2: return None
    a=[z[0] for z in p]; b=[z[1] for z in p]
    vx=_variance(a)
    if not vx: return None
    slope=_cov(a,b)/vx
    residual=[yy-slope*xx for xx,yy in p]
    residual.sort()
    intercept=residual[min(len(residual)-1,int(quantile*(len(residual)-1)))]
    return {"intercept":intercept,"slope":slope,
            "method":"OLS_slope_quantile_residual_intercept_approximation"}


def monte_carlo_simulation(returns,simulations=1000,horizon=20,seed=7):
    x=_v(returns)
    if not x or simulations<1 or horizon<1:
        raise StatisticalInputError("invalid Monte Carlo inputs")
    rng=random.Random(seed)
    paths=[]
    for _ in range(simulations):
        wealth=1.0
        for _ in range(horizon):
            wealth*=1+rng.choice(x)
        paths.append(wealth)
    paths.sort()
    return {"simulations":simulations,"horizon":horizon,
            "mean":_mean(paths),"median":paths[len(paths)//2],
            "p05":paths[int(.05*(len(paths)-1))],
            "p95":paths[int(.95*(len(paths)-1))],
            "seed":seed}


INDICATORS={
"STANDARD_SCORE":("statistical","values","period","Rolling standard score"),
"LINEAR_REGRESSION_SLOPE":("statistical","values","period","Rolling regression slope"),
"R_SQUARED":("statistical","x,y","none","Coefficient of determination"),
"CORRELATION_COEFFICIENT":("statistical","x,y","period","Pearson correlation"),
"COVARIANCE":("statistical","x,y","period","Sample covariance"),
"BETA":("statistical","asset,benchmark","none","Market beta"),
"ALPHA":("statistical","asset,benchmark","risk_free,periods","Jensen alpha"),
"SHARPE_RATIO":("statistical","returns","risk_free,annualization","Sharpe ratio"),
"SORTINO_RATIO":("statistical","returns","target,annualization","Sortino ratio"),
"INFORMATION_RATIO":("statistical","asset,benchmark","annualization","Information ratio"),
"TREYNOR_RATIO":("statistical","asset,benchmark","risk_free","Treynor ratio"),
"MAXIMUM_DRAWDOWN":("statistical","values","none","Maximum peak-to-trough drawdown"),
"CALMAR_RATIO":("statistical","returns","annualization","Calmar ratio"),
"HURST_EXPONENT":("statistical","values","max_lag","Hurst exponent estimate"),
"ENTROPY":("statistical","values","bins","Histogram entropy"),
"FRACTAL_DIMENSION":("statistical","values","none","Range variation dimension estimate"),
"ROLLING_VOLATILITY":("statistical","returns","period,annualization","Annualized rolling volatility"),
"SKEWNESS":("statistical","values","none","Sample skewness estimate"),
"KURTOSIS":("statistical","values","none","Excess kurtosis estimate"),
"PERCENTILE_RANK":("statistical","values","period","Rolling percentile rank"),
"QUANTILE_REGRESSION":("statistical","x,y","quantile","Approximate quantile regression"),
"MONTE_CARLO_SIMULATION":("statistical","returns","simulations,horizon,seed","Bootstrap return-path simulation"),
}
FUNCTIONS={k:globals()[k.lower()] for k in INDICATORS if k.lower() in globals()}
FUNCTIONS.update({
"STANDARD_SCORE":standard_score,"LINEAR_REGRESSION_SLOPE":linear_regression_slope,
"R_SQUARED":r_squared,"CORRELATION_COEFFICIENT":correlation_coefficient,
"COVARIANCE":covariance,"BETA":beta,"ALPHA":alpha,"SHARPE_RATIO":sharpe_ratio,
"SORTINO_RATIO":sortino_ratio,"INFORMATION_RATIO":information_ratio,
"TREYNOR_RATIO":treynor_ratio,"MAXIMUM_DRAWDOWN":maximum_drawdown,
"CALMAR_RATIO":calmar_ratio,"HURST_EXPONENT":hurst_exponent,"ENTROPY":entropy,
"FRACTAL_DIMENSION":fractal_dimension,"ROLLING_VOLATILITY":rolling_volatility,
"SKEWNESS":skewness,"KURTOSIS":kurtosis,"PERCENTILE_RANK":percentile_rank,
"QUANTILE_REGRESSION":quantile_regression,"MONTE_CARLO_SIMULATION":monte_carlo_simulation})
