"""Portfolio construction primitives; caller must supply aligned real return series."""
from math import isfinite, sqrt


def _number(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _iterations(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("iterations must be a positive integer")
    return value


def _step(value):
    number = _number(value, "step")
    if number <= 0:
        raise ValueError("step must be positive")
    return number

def _validate_returns(returns):
    if not isinstance(returns, dict) or len(returns)<2: raise ValueError('at least two assets required')
    names=list(returns)
    lengths={len(returns[n]) for n in names}
    if len(lengths)!=1 or not lengths or next(iter(lengths))<2: raise ValueError('aligned return series with at least two observations required')
    rows=[]
    for n in names:
        rows.append([_number(x, f'returns.{n}') for x in returns[n]])
    return names, rows

def mean(xs): return sum(xs)/len(xs)
def covariance_matrix(returns):
    names, rows=_validate_returns(returns); means=[mean(x) for x in rows]; n=len(rows[0])-1
    return names, [[sum((rows[i][k]-means[i])*(rows[j][k]-means[j]) for k in range(n+1))/n for j in range(len(rows))] for i in range(len(rows))]

def equal_weight(assets):
    if len(assets)<1 or len(set(assets))!=len(assets): raise ValueError('unique non-empty assets required')
    return {a:1/len(assets) for a in assets}

def portfolio_metrics(weights, returns, risk_free_rate=0.0, periods_per_year=252):
    names, rows=_validate_returns(returns)
    if not isinstance(weights, dict) or set(weights)!=set(names): raise ValueError('weights and return assets must match')
    weights={n:_number(weights[n], f'weight.{n}') for n in names}
    if any(value<0 for value in weights.values()): raise ValueError('weights must be non-negative')
    if abs(sum(weights.values())-1)>1e-6: raise ValueError('weights must sum to 1')
    risk_free_rate=_number(risk_free_rate, 'risk_free_rate')
    periods=_number(periods_per_year, 'periods_per_year')
    if periods<=0: raise ValueError('periods_per_year must be positive')
    port=[sum(weights[n]*rows[i][k] for i,n in enumerate(names)) for k in range(len(rows[0]))]
    mu=mean(port); var=sum((x-mu)**2 for x in port)/(len(port)-1); vol=sqrt(max(var,0))
    annual_return=(1+mu)**periods-1 if mu>-1 else -1
    annual_vol=vol*sqrt(periods)
    sharpe=((annual_return-risk_free_rate)/annual_vol) if annual_vol else None
    return {'period_return_mean':mu,'annualized_return':annual_return,'annualized_volatility':annual_vol,'sharpe':sharpe,'observations':len(port),'assets':names}

def min_variance_weights(returns, iterations=4000, step=0.02):
    """Long-only simplex projected-gradient optimizer; deterministic numerical method."""
    names,cov=covariance_matrix(returns); n=len(names); w=[1/n]*n
    iterations=_iterations(iterations); step=_step(step)
    def project(v):
        # Euclidean projection onto probability simplex
        u=sorted(v,reverse=True); css=0; rho=0
        for i,x in enumerate(u,1):
            css+=x
            if x-(css-1)/i>0: rho=i
        theta=(sum(u[:rho])-1)/rho
        return [max(x-theta,0) for x in v]
    for _ in range(iterations):
        grad=[2*sum(cov[i][j]*w[j] for j in range(n)) for i in range(n)]
        w=project([w[i]-step*grad[i] for i in range(n)])
    return dict(zip(names,w))

def max_sharpe_weights(returns, risk_free_rate=0.0, iterations=5000, step=0.01):
    """Long-only projected gradient on daily mean-variance utility; not a solver guarantee."""
    names,rows=_validate_returns(returns); n=len(names); mu=[mean(x) for x in rows]
    risk_free_rate=_number(risk_free_rate, 'risk_free_rate'); iterations=_iterations(iterations); step=_step(step)
    if risk_free_rate<=-1: raise ValueError('risk_free_rate must be greater than -1')
    _,cov=covariance_matrix(returns); w=[1/n]*n
    def project(v):
        u=sorted(v,reverse=True); css=0; rho=0
        for i,x in enumerate(u,1):
            css+=x
            if x-(css-1)/i>0: rho=i
        t=(sum(u[:rho])-1)/rho
        return [max(x-t,0) for x in v]
    rf_period=(1+risk_free_rate)**(1/252)-1
    for _ in range(iterations):
        grad=[(mu[i]-rf_period)-0.02*sum(cov[i][j]*w[j] for j in range(n)) for i in range(n)]
        w=project([w[i]+step*grad[i] for i in range(n)])
    return dict(zip(names,w))

def risk_parity_weights(returns, iterations=3000, step=0.03):
    names,cov=covariance_matrix(returns); n=len(names); w=[1/n]*n
    iterations=_iterations(iterations); step=_step(step)
    for _ in range(iterations):
        mrc=[sum(cov[i][j]*w[j] for j in range(n)) for i in range(n)]
        rc=[max(w[i]*mrc[i],1e-14) for i in range(n)]; target=sum(rc)/n
        w=[max(w[i]*(1+step*(target-rc[i])/target),1e-12) for i in range(n)]
        s=sum(w); w=[x/s for x in w]
    return dict(zip(names,w))

def _transpose(a): return [list(x) for x in zip(*a)]
def _matmul(a,b):
    if not a or not b or len(a[0])!=len(b): raise ValueError('incompatible matrix dimensions')
    bt=_transpose(b)
    return [[sum(x*y for x,y in zip(row,col)) for col in bt] for row in a]
def _matvec(a,v):
    if not a or len(a[0])!=len(v): raise ValueError('incompatible matrix/vector dimensions')
    return [sum(x*y for x,y in zip(row,v)) for row in a]
def _inverse(a):
    n=len(a)
    if n==0 or any(len(row)!=n for row in a): raise ValueError('square matrix required')
    aug=[list(map(float,a[i]))+[float(i==j) for j in range(n)] for i in range(n)]
    for col in range(n):
        pivot=max(range(col,n),key=lambda r:abs(aug[r][col]))
        if abs(aug[pivot][col])<1e-14: raise ValueError('singular matrix')
        aug[col],aug[pivot]=aug[pivot],aug[col]
        scale=aug[col][col]; aug[col]=[x/scale for x in aug[col]]
        for row in range(n):
            if row==col: continue
            factor=aug[row][col]
            aug[row]=[aug[row][k]-factor*aug[col][k] for k in range(2*n)]
    return [row[n:] for row in aug]

def black_litterman_posterior(prior_returns, covariance, tau, views, view_matrix, omega):
    """Black-Litterman posterior mean: (tauΣ)^-1 + P'Ω^-1P; views Q are sourced inputs."""
    if not isinstance(prior_returns,(list,tuple)) or not prior_returns: raise ValueError('prior_returns are required')
    if not isinstance(views,(list,tuple)): raise ValueError('views must be a sequence')
    prior=[_number(v,'prior_returns') for v in prior_returns]; n=len(prior); k=len(views)
    tau=_number(tau, 'tau')
    if tau<=0: raise ValueError('tau must be positive')
    views=[_number(v,'views') for v in views]
    if len(covariance)!=n or any(len(row)!=n for row in covariance): raise ValueError('covariance dimensions must match prior')
    if len(view_matrix)!=k or any(len(row)!=n for row in view_matrix): raise ValueError('P dimensions must be k x n')
    if len(omega)!=k or any(len(row)!=k for row in omega): raise ValueError('Omega dimensions must be k x k')
    cov=[[_number(x,'covariance') for x in row] for row in covariance]
    p=[[_number(x,'view_matrix') for x in row] for row in view_matrix]
    om=[[_number(x,'omega') for x in row] for row in omega]
    scaled=[[tau*x for x in row] for row in cov]
    inv_tau_cov=_inverse(scaled); inv_omega=_inverse(om); pt=_transpose(p)
    projection=_matmul(_matmul(pt,inv_omega),p)
    precision=[[inv_tau_cov[i][j]+projection[i][j] for j in range(n)] for i in range(n)]
    rhs0=_matvec(inv_tau_cov,prior); rhs1=_matvec(_matmul(pt,inv_omega),views)
    posterior=_matvec(_inverse(precision),[rhs0[i]+rhs1[i] for i in range(n)])
    return {'posterior_returns':posterior,'method':'BLACK_LITTERMAN','tau':tau,'view_count':k}
