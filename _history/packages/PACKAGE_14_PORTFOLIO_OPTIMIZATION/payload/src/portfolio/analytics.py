"""Portfolio benchmark, CAPM, factor and active-share analytics."""
from math import sqrt

def _paired(a,b):
    if len(a)!=len(b) or len(a)<3: raise ValueError('aligned series with >=3 observations required')
    return [float(x) for x in a],[float(x) for x in b]

def capm_beta(asset_returns, market_returns):
    a,m=_paired(asset_returns,market_returns); am=sum(a)/len(a); mm=sum(m)/len(m)
    var=sum((x-mm)**2 for x in m)/(len(m)-1)
    if var==0: raise ValueError('market variance is zero')
    return sum((a[i]-am)*(m[i]-mm) for i in range(len(a)))/(len(a)-1)/var

def active_share(portfolio_weights, benchmark_weights):
    if set(portfolio_weights)!=set(benchmark_weights): raise ValueError('portfolio and benchmark universes must match')
    if abs(sum(portfolio_weights.values())-1)>1e-6 or abs(sum(benchmark_weights.values())-1)>1e-6: raise ValueError('weights must each sum to 1')
    return 0.5*sum(abs(portfolio_weights[k]-benchmark_weights[k]) for k in portfolio_weights)

def tracking_error(portfolio_returns, benchmark_returns, periods_per_year=252):
    p,b=_paired(portfolio_returns,benchmark_returns); d=[p[i]-b[i] for i in range(len(p))]; avg=sum(d)/len(d)
    return sqrt(sum((x-avg)**2 for x in d)/(len(d)-1))*sqrt(periods_per_year)

def _solve(a,b):
    n=len(a); aug=[list(map(float,a[i]))+[float(b[i])] for i in range(n)]
    for c in range(n):
        pivot=max(range(c,n),key=lambda r:abs(aug[r][c]))
        if abs(aug[pivot][c])<1e-12: raise ValueError('singular factor design matrix')
        aug[c],aug[pivot]=aug[pivot],aug[c]; q=aug[c][c]; aug[c]=[x/q for x in aug[c]]
        for r in range(n):
            if r==c: continue
            f=aug[r][c]; aug[r]=[aug[r][j]-f*aug[c][j] for j in range(n+1)]
    return [aug[i][-1] for i in range(n)]

def fama_french_three_factor(asset_excess, market_excess, smb, hml):
    lens={len(x) for x in (asset_excess,market_excess,smb,hml)}
    if len(lens)!=1 or next(iter(lens))<5: raise ValueError('four aligned factor series with >=5 observations required')
    y=list(map(float,asset_excess)); cols=[[1.0]*len(y),list(map(float,market_excess)),list(map(float,smb)),list(map(float,hml))]
    x=list(zip(*cols)); xtx=[[sum(row[i]*row[j] for row in x) for j in range(4)] for i in range(4)]
    xty=[sum(x[t][i]*y[t] for t in range(len(y))) for i in range(4)]; beta=_solve(xtx,xty)
    fitted=[sum(x[t][j]*beta[j] for j in range(4)) for t in range(len(y))]; residual=[y[t]-fitted[t] for t in range(len(y))]
    return {'alpha':beta[0],'market_beta':beta[1],'smb_beta':beta[2],'hml_beta':beta[3],'observations':len(y),'residual_std_error':sqrt(sum(e*e for e in residual)/(len(y)-4)),'status':'ESTIMATED_OLS'}

def factor_style_allocation(weights, asset_exposures):
    if set(weights)!=set(asset_exposures): raise ValueError('weights and exposure assets must match')
    if abs(sum(weights.values())-1)>1e-6: raise ValueError('weights must sum to 1')
    factors=set().union(*(set(v) for v in asset_exposures.values()))
    return {f:sum(weights[a]*asset_exposures[a].get(f,0.0) for a in weights) for f in sorted(factors)}
