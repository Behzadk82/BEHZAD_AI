"""Dependency-free quantitative/statistical models for BEHZAD_AI.

Methods return explicit diagnostics and limitations; no market data is fabricated.
"""
from __future__ import annotations
import math
import statistics


def _v(x, minimum=1):
    a=[float(z) for z in x]
    if len(a)<minimum or any(not math.isfinite(z) for z in a):
        raise ValueError(f"at least {minimum} finite observations required")
    return a

def _mean(x): return sum(x)/len(x)
def _var(x):
    if len(x)<2: raise ValueError("at least two observations required")
    m=_mean(x); return sum((z-m)**2 for z in x)/(len(x)-1)
def _dot(a,b): return sum(x*y for x,y in zip(a,b))
def _solve(A,b):
    n=len(b); M=[list(map(float,A[i]))+[float(b[i])] for i in range(n)]
    for i in range(n):
        k=max(range(i,n),key=lambda r:abs(M[r][i]))
        if abs(M[k][i])<1e-12: raise ValueError("singular design matrix")
        M[i],M[k]=M[k],M[i]; d=M[i][i]; M[i]=[v/d for v in M[i]]
        for r in range(n):
            if r!=i:
                q=M[r][i]; M[r]=[M[r][c]-q*M[i][c] for c in range(n+1)]
    return [M[i][-1] for i in range(n)]
def _ols(X,y):
    p=len(X[0]); xtx=[[sum(row[i]*row[j] for row in X) for j in range(p)] for i in range(p)]
    ridge=max((xtx[i][i] for i in range(p)),default=1.0)*1e-10
    for i in range(p): xtx[i][i]+=ridge
    xty=[sum(row[i]*v for row,v in zip(X,y)) for i in range(p)]
    beta=_solve(xtx,xty); fitted=[_dot(row,beta) for row in X]
    resid=[v-f for v,f in zip(y,fitted)]
    return beta,fitted,resid

def difference(x,d=1):
    a=_v(x,2)
    if not isinstance(d,int) or d<0 or d>=len(a): raise ValueError("invalid differencing order")
    for _ in range(d): a=[a[i]-a[i-1] for i in range(1,len(a))]
    return a

def ar(values,p=1):
    x=_v(values,p+3); y=x[p:]; X=[[1.0]+[x[t-j-1] for j in range(p)] for t in range(p,len(x))]
    b,f,r=_ols(X,y); return {"model":"AR","order":p,"coefficients":b,"fitted":f,"residuals":r,"forecast":b[0]+sum(b[j+1]*x[-j-1] for j in range(p)),"nobs":len(y),"method":"OLS conditional least squares"}

def ma(values,q=1):
    x=_v(values,q+4); m=_mean(x); e=[z-m for z in x]; theta=[0.0]*q
    # Conditional least-squares coordinate descent on lagged residuals.
    for _ in range(120):
        fitted=[m+sum(theta[j]*e[t-j-1] for j in range(q)) for t in range(q,len(x))]
        err=[x[t]-fitted[t-q] for t in range(q,len(x))]
        for j in range(q):
            xx=[e[t-j-1] for t in range(q,len(x))]
            den=_dot(xx,xx)
            if den>1e-12:
                other=[sum(theta[k]*e[t-k-1] for k in range(q) if k!=j) for t in range(q,len(x))]
                theta[j]=max(-2.0,min(2.0,_dot(xx,[x[t]-m-other[i] for i,t in enumerate(range(q,len(x)))])/den))
        e=[x[t]-(m+sum(theta[j]*e[t-j-1] for j in range(min(q,t)))) for t in range(len(x))]
    return {"model":"MA","order":q,"mean":m,"theta":theta,"residuals":e,"forecast":m,"nobs":len(x),"method":"conditional iterative least squares; approximate"}

def arma(values,p=1,q=1):
    x=_v(values,max(p,q)+5); fit=ar(x,p); e=fit['residuals']; m=fit['coefficients'][0]
    # AR fit with residual lag terms as a deterministic conditional approximation.
    start=max(p,q); y=x[start:]; X=[[1.0]+[x[t-j-1] for j in range(p)]+[e[t-j-1] for j in range(q) if t-j-1>=0] for t in range(start,len(x))]
    b,f,r=_ols(X,y)
    return {"model":"ARMA","p":p,"q":q,"coefficients":b,"fitted":f,"residuals":r,"forecast":b[0]+sum(b[j+1]*x[-j-1] for j in range(p)),"nobs":len(y),"method":"conditional OLS approximation"}

def arima(values,p=1,d=1,q=0,seasonal_period=None):
    x=_v(values,8); z=difference(x,d)
    base=arma(z,p,q) if q else ar(z,p)
    if seasonal_period:
        if not isinstance(seasonal_period,int) or seasonal_period<2 or len(x)<=seasonal_period: raise ValueError("invalid seasonal period")
        seasonal=[x[i]-x[i-seasonal_period] for i in range(seasonal_period,len(x))]
        base['seasonal_difference_order']=1; base['seasonal_period']=seasonal_period; base['seasonal_sample_size']=len(seasonal)
    base.update({"model":"SARIMA" if seasonal_period else "ARIMA","d":d,"original_nobs":len(x),"limitations":"conditional estimation; seasonal component is first-difference diagnostic, not full SARIMAX likelihood"})
    return base

def garch(values,p=1,q=1,variant='GARCH',omega=None,alpha=None,beta=None):
    x=_v(values, max(12,p+q+5)); m=_mean(x); r=[z-m for z in x]; v=_var(r)
    if variant not in ('GARCH','EGARCH','GJR-GARCH'): raise ValueError("unsupported GARCH variant")
    # Stable constrained starting parameters; disclose as initialization, not MLE.
    omega=float(omega if omega is not None else max(v*.05,1e-12)); a=float(alpha if alpha is not None else .08); b=float(beta if beta is not None else .88)
    if omega<=0 or a<0 or b<0 or a+b>=.999: raise ValueError("require omega>0, alpha,beta>=0 and alpha+beta<0.999")
    h=[v]*len(r)
    for t in range(1,len(r)):
        shock=r[t-1]**2
        if variant=='GJR-GARCH' and r[t-1]<0: shock*=1.5
        if variant=='EGARCH':
            logh=math.log(max(h[t-1],1e-15)); h[t]=math.exp(max(-30,min(30,math.log(omega)+a*(abs(r[t-1])/math.sqrt(h[t-1])-math.sqrt(2/math.pi))+b*logh)))
        else: h[t]=omega+a*shock+b*h[t-1]
    return {"model":variant,"omega":omega,"alpha":a,"beta":b,"conditional_variance":h,"forecast_variance":omega+a*r[-1]**2+b*h[-1],"nobs":len(x),"estimation":"constrained initialization / recursion; not maximum-likelihood fit"}

def var(data,lags=1):
    if not isinstance(data,dict) or len(data)<2: raise ValueError("data must map >=2 variable names to equal-length series")
    names=list(data); cols=[_v(data[n],lags+4) for n in names]; n=len(cols[0])
    if any(len(c)!=n for c in cols): raise ValueError("all series must have equal length")
    Y=[[cols[j][t] for j in range(len(names))] for t in range(lags,n)]
    X=[[1.0]+[cols[j][t-k-1] for k in range(lags) for j in range(len(names))] for t in range(lags,n)]
    coeff=[]; fitted=[]; residual=[]
    for j in range(len(names)):
        b,f,r=_ols(X,[row[j] for row in Y]); coeff.append(b); fitted.append(f); residual.append(r)
    last=[cols[j][-k-1] for k in range(lags) for j in range(len(names))]
    forecasts={name:coeff[j][0]+_dot(coeff[j][1:],last) for j,name in enumerate(names)}
    return {"model":"VAR","variables":names,"lags":lags,"coefficients":{n:coeff[i] for i,n in enumerate(names)},"forecast":forecasts,"residuals":{n:residual[i] for i,n in enumerate(names)},"nobs":len(Y),"method":"equation-by-equation OLS"}

def vecm(data,lags=1,rank=1):
    base=var(data,lags); names=base['variables'];
    if not 1<=rank<len(names): raise ValueError("cointegration rank must be between 1 and number of variables - 1")
    return {"model":"VECM","variables":names,"lags":lags,"cointegration_rank_assumption":rank,"short_run_var":base,"error_correction_term":"not estimated: supply a validated cointegrating vector to estimate alpha/beta","status":"partial; rank is user-specified, not tested"}

def engle_granger(x,y):
    a,b=_v(x,8),_v(y,8)
    if len(a)!=len(b): raise ValueError("series lengths differ")
    X=[[1.0,z] for z in a]; beta,fit,res=_ols(X,b); dr=difference(res)
    # AR(1) residual persistence coefficient; no p-value claimed.
    phi=_dot(res[:-1],res[1:])/_dot(res[:-1],res[:-1]) if _dot(res[:-1],res[:-1]) else 0.0
    return {"method":"Engle-Granger residual diagnostic","intercept":beta[0],"slope":beta[1],"residuals":res,"residual_ar1":phi,"residual_difference_variance":_var(dr),"cointegration_decision":"undetermined_without finite-sample critical values / ADF inference","nobs":len(a)}

def pca(matrix,components=1,iterations=100,tolerance=1e-10):
    if not matrix or not isinstance(matrix[0],(list,tuple)): raise ValueError("matrix required")
    rows=[_v(r,len(matrix[0])) for r in matrix]; p=len(rows[0])
    if any(len(r)!=p for r in rows) or len(rows)<3: raise ValueError("rectangular matrix with >=3 rows required")
    if not 1<=components<=p: raise ValueError("invalid component count")
    means=[_mean([r[j] for r in rows]) for j in range(p)]; centered=[[r[j]-means[j] for j in range(p)] for r in rows]
    cov=[[sum(r[i]*r[j] for r in centered)/(len(rows)-1) for j in range(p)] for i in range(p)]
    vectors=[]; vals=[]
    for c in range(components):
        v=[1.0/(j+1+c) for j in range(p)]
        for _ in range(iterations):
            w=[_dot(row,v) for row in cov]; norm=math.sqrt(_dot(w,w))
            if norm<1e-14: break
            w=[z/norm for z in w]
            if min(math.sqrt(sum((w[j]-v[j])**2 for j in range(p))),math.sqrt(sum((w[j]+v[j])**2 for j in range(p))))<tolerance: v=w; break
            v=w
        lam=_dot(v,[ _dot(row,v) for row in cov]); vectors.append(v); vals.append(max(0.0,lam))
        for i in range(p):
            for j in range(p): cov[i][j]-=lam*v[i]*v[j]
    total=sum(sum(row[j]**2 for row in centered)/(len(rows)-1) for j in range(p))
    return {"model":"PCA","means":means,"loadings":vectors,"eigenvalues":vals,"explained_variance_ratio":[z/total if total else 0 for z in vals],"scores":[[_dot(r,v) for v in vectors] for r in centered],"nobs":len(rows),"method":"covariance power iteration"}

def factor_analysis(matrix,factors=1):
    out=pca(matrix,factors); out['model']='FA_INITIALIZATION'; out['interpretation']='PCA loading initialization only; not maximum-likelihood factor analysis'; return out

def pcr(X,y,components=1):
    fit=pca(X,components); scores=fit['scores']; yy=_v(y,3)
    if len(yy)!=len(scores): raise ValueError("X/y length mismatch")
    b,pred,res=_ols([[1.0]+r for r in scores],yy)
    return {"model":"PCR","pca":fit,"regression_coefficients":b,"predictions":pred,"residuals":res,"r_squared":None if _var(yy)==0 else 1-sum(z*z for z in res)/sum((z-_mean(yy))**2 for z in yy)}

def markov_transition(states):
    s=list(states)
    if len(s)<2: raise ValueError("at least two states required")
    labels=list(dict.fromkeys(s)); counts={a:{b:0 for b in labels} for a in labels}
    for a,b in zip(s,s[1:]): counts[a][b]+=1
    probs={a:{b:(n/sum(row.values()) if sum(row.values()) else None) for b,n in row.items()} for a,row in counts.items()}
    return {"model":"MARKOV_CHAIN","states":labels,"transition_counts":counts,"transition_probabilities":probs,"n_transitions":len(s)-1}

def hmm_gaussian(values,states=2,iterations=30):
    x=_v(values,states*3); ordered=sorted(x); means=[ordered[int((i+.5)*len(x)/states)] for i in range(states)]; vars_=[max(_var(x),1e-8)]*states; weights=[1/states]*states
    for _ in range(iterations):
        resp=[]
        for z in x:
            row=[weights[k]*math.exp(-.5*(z-means[k])**2/vars_[k])/math.sqrt(2*math.pi*vars_[k]) for k in range(states)]; sm=sum(row) or 1
            resp.append([v/sm for v in row])
        for k in range(states):
            nk=sum(r[k] for r in resp)
            if nk>1e-8:
                means[k]=sum(resp[i][k]*x[i] for i in range(len(x)))/nk
                vars_[k]=max(1e-8,sum(resp[i][k]*(x[i]-means[k])**2 for i in range(len(x)))/nk); weights[k]=nk/len(x)
    path=[max(range(states),key=lambda k:r[k]) for r in resp]
    return {"model":"GAUSSIAN_MIXTURE_REGIMES","means":means,"variances":vars_,"weights":weights,"state_path":path,"posterior":resp,"limitation":"independent mixture states; not a Markov-switching HMM transition model"}

def kalman_filter(observations,process_variance=1e-5,measurement_variance=1e-2,initial_state=None,initial_variance=1.0):
    y=_v(observations); q=float(process_variance); r=float(measurement_variance)
    if q<0 or r<=0 or initial_variance<=0: raise ValueError("invalid Kalman variances")
    x=y[0] if initial_state is None else float(initial_state); p=float(initial_variance); states=[]; variances=[]
    for z in y:
        pp=p+q; k=pp/(pp+r); x=x+k*(z-x); p=(1-k)*pp; states.append(x); variances.append(p)
    return {"model":"KALMAN_LOCAL_LEVEL","filtered_state":states,"state_variance":variances,"forecast":states[-1],"parameters":{"Q":q,"R":r}}

def evt_tail(values,threshold_quantile=.9):
    x=_v(values,10)
    if not .5<threshold_quantile<1: raise ValueError("threshold quantile must be in (.5,1)")
    u=sorted(x)[min(len(x)-1,int(threshold_quantile*(len(x)-1)))]; excess=[z-u for z in x if z>u]
    if len(excess)<3: raise ValueError("at least three threshold exceedances required")
    m=_mean(excess); v=_var(excess); shape=.5*(1-m*m/v) if v else 0.0; scale=m*(1-shape)
    return {"model":"EVT_POT_MOMENT_ESTIMATE","threshold":u,"exceedances":len(excess),"shape_estimate":shape,"scale_estimate":scale,"tail_mean_excess":m,"limitation":"method-of-moments approximation; validate threshold and tail inference"}

def gaussian_copula_correlation(x,y):
    a,b=_v(x,5),_v(y,5)
    if len(a)!=len(b): raise ValueError("series lengths differ")
    # Rank transform to normal-score approximation using inverse-normal-free centered ranks.
    def ranks(z):
        order=sorted(range(len(z)),key=lambda i:z[i]); out=[0.0]*len(z)
        for rank,i in enumerate(order): out[i]=(rank+.5)/len(z)-.5
        return out
    ra,rb=ranks(a),ranks(b); den=math.sqrt(_dot(ra,ra)*_dot(rb,rb)); rho=_dot(ra,rb)/den if den else 0
    return {"model":"GAUSSIAN_COPULA_RANK_CORRELATION","rho":max(-.999,min(.999,rho)),"nobs":len(a),"limitation":"rank-correlation proxy; not a fitted copula likelihood"}

def bayesian_normal_mean(values,prior_mean=0.0,prior_variance=1.0,observation_variance=None):
    x=_v(values,2); pv=float(prior_variance); ov=float(observation_variance if observation_variance is not None else _var(x))
    if pv<=0 or ov<=0: raise ValueError("prior and observation variances must be positive")
    post_var=1/(1/pv+len(x)/ov); post_mean=post_var*(float(prior_mean)/pv+sum(x)/ov)
    return {"model":"BAYESIAN_NORMAL_MEAN","posterior_mean":post_mean,"posterior_variance":post_var,"credible_interval_95":[post_mean-1.96*math.sqrt(post_var),post_mean+1.96*math.sqrt(post_var)],"prior":{"mean":prior_mean,"variance":pv},"observations":len(x)}

def panel_fixed_effects(data):
    """One-way entity fixed-effects OLS; data rows contain entity,x,y."""
    if not data: raise ValueError("panel rows required")
    entities=list(dict.fromkeys(r['entity'] for r in data)); groups={e:[r for r in data if r['entity']==e] for e in entities}
    if len(entities)<2 or any(len(v)<2 for v in groups.values()): raise ValueError(">=2 entities and >=2 rows/entity required")
    xbar={e:_mean([float(r['x']) for r in rows]) for e,rows in groups.items()}; ybar={e:_mean([float(r['y']) for r in rows]) for e,rows in groups.items()}
    xx=[float(r['x'])-xbar[r['entity']] for r in data]; yy=[float(r['y'])-ybar[r['entity']] for r in data]; den=_dot(xx,xx)
    if den<=1e-12: raise ValueError("within-entity x has no variation")
    slope=_dot(xx,yy)/den; intercepts={e:ybar[e]-slope*xbar[e] for e in entities}
    return {"model":"PANEL_ENTITY_FIXED_EFFECTS","slope":slope,"entity_intercepts":intercepts,"entities":len(entities),"observations":len(data),"limitation":"one regressor, one-way entity FE; no clustered inference"}

def cross_sectional_regression(rows):
    if not rows: raise ValueError("cross-sectional rows required")
    X=[[1.0]+[float(v) for v in r['x']] for r in rows]; y=_v([r['y'] for r in rows],3)
    b,f,res=_ols(X,y); return {"model":"CROSS_SECTIONAL_OLS","coefficients":b,"fitted":f,"residuals":res,"observations":len(y)}
