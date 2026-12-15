"""BEHZAD_AI Phase 02.3 - Volatility indicators."""
from __future__ import annotations
import math


class VolatilityInputError(ValueError):
    pass


def _v(x, name="values"):
    try:
        out = [None if z is None else float(z) for z in x]
    except (TypeError, ValueError) as exc:
        raise VolatilityInputError(f"{name} must be numeric or null") from exc
    if any(z is not None and not math.isfinite(z) for z in out):
        raise VolatilityInputError(f"{name} contains non-finite values")
    return out


def _same(*x):
    if len({len(z) for z in x}) > 1:
        raise VolatilityInputError("series lengths differ")


def _p(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise VolatilityInputError("period must be a positive integer")


def _sma(x, n):
    _p(n)
    out = [None] * len(x)
    for i in range(n - 1, len(x)):
        w = x[i-n+1:i+1]
        if all(z is not None for z in w):
            out[i] = sum(w) / n
    return out


def _std(x, n):
    _p(n)
    out = [None] * len(x)
    for i in range(n - 1, len(x)):
        w = x[i-n+1:i+1]
        if all(z is not None for z in w):
            m = sum(w)/n
            out[i] = math.sqrt(sum((z-m)**2 for z in w)/n)
    return out


def _tr(h, l, c):
    out = [None]*len(c)
    for i in range(len(c)):
        if None in (h[i],l[i],c[i]):
            continue
        prev = c[i-1] if i and c[i-1] is not None else c[i]
        out[i] = max(h[i]-l[i],abs(h[i]-prev),abs(l[i]-prev))
    return out


def _atr(h,l,c,n):
    tr=_tr(h,l,c)
    out=[None]*len(c)
    seed=[]
    for i,v in enumerate(tr):
        if v is None:
            seed=[]
            continue
        if i and out[i-1] is not None:
            out[i]=(out[i-1]*(n-1)+v)/n
        else:
            seed.append(v)
            if len(seed)==n:
                out[i]=sum(seed)/n
                seed=[]
    return out


def bollinger_bandwidth(close, period=20, multiplier=2.0):
    x=_v(close); _p(period)
    if multiplier<=0:
        raise VolatilityInputError("multiplier must be positive")
    mid=_sma(x,period); sd=_std(x,period)
    out=[None]*len(x)
    for i in range(len(x)):
        if mid[i] is not None and sd[i] is not None and mid[i]!=0:
            out[i]=100*(2*multiplier*sd[i])/abs(mid[i])
    return out


def natr(high,low,close,period=14):
    h,l,c=map(_v,(high,low,close)); _same(h,l,c); _p(period)
    a=_atr(h,l,c,period)
    return [None if x is None or y in (None,0) else 100*x/abs(y)
            for x,y in zip(a,c)]


def chaikin_volatility(high,low,period=10,roc_period=10):
    h,l=map(_v,(high,low)); _same(h,l)
    _p(period); _p(roc_period)
    spread=[None if a is None or b is None else a-b
            for a,b in zip(h,l)]
    avg=_ema(spread,period)
    out=[None]*len(h)
    for i in range(roc_period,len(h)):
        if avg[i] is not None and avg[i-roc_period] not in (None,0):
            out[i]=100*(avg[i]/avg[i-roc_period]-1)
    return out


def _ema(x,n):
    _p(n)
    out=[None]*len(x); seed=[]; alpha=2/(n+1)
    for i,v in enumerate(x):
        if v is None:
            seed=[]
            continue
        if i and out[i-1] is not None:
            out[i]=alpha*v+(1-alpha)*out[i-1]
        else:
            seed.append(v)
            if len(seed)==n:
                out[i]=sum(seed)/n
                seed=[]
    return out


def historical_volatility(close,period=20,annualization=252):
    c=_v(close); _p(period)
    if annualization<=0:
        raise VolatilityInputError("annualization must be positive")
    r=[None]*len(c)
    for i in range(1,len(c)):
        if c[i] is not None and c[i-1] not in (None,0) and c[i]>0 and c[i-1]>0:
            r[i]=math.log(c[i]/c[i-1])
    s=_std(r,period)
    return [None if z is None else z*math.sqrt(annualization)*100 for z in s]


def parkinson_volatility(high,low,period=20,annualization=252):
    h,l=map(_v,(high,low)); _same(h,l); _p(period)
    if annualization<=0:
        raise VolatilityInputError("annualization must be positive")
    q=[None]*len(h)
    for i,(a,b) in enumerate(zip(h,l)):
        if a is not None and b is not None and a>0 and b>0 and a>=b:
            q[i]=math.log(a/b)**2/(4*math.log(2))
    s=_sma(q,period)
    return [None if z is None else math.sqrt(max(0,z*annualization))*100 for z in s]


def garman_klass_volatility(open_,high,low,close,period=20,annualization=252):
    o,h,l,c=map(_v,(open_,high,low,close)); _same(o,h,l,c); _p(period)
    if annualization<=0:
        raise VolatilityInputError("annualization must be positive")
    q=[None]*len(c)
    for i in range(len(c)):
        if None in (o[i],h[i],l[i],c[i]) or min(o[i],h[i],l[i],c[i])<=0:
            continue
        if h[i]<l[i]:
            continue
        q[i]=0.5*math.log(h[i]/l[i])**2-(2*math.log(2)-1)*math.log(c[i]/o[i])**2
    s=_sma(q,period)
    return [None if z is None else math.sqrt(max(0,z*annualization))*100 for z in s]


def rogers_satchell_volatility(open_,high,low,close,period=20,annualization=252):
    o,h,l,c=map(_v,(open_,high,low,close)); _same(o,h,l,c); _p(period)
    if annualization<=0:
        raise VolatilityInputError("annualization must be positive")
    q=[None]*len(c)
    for i in range(len(c)):
        if None in (o[i],h[i],l[i],c[i]) or min(o[i],h[i],l[i],c[i])<=0:
            continue
        q[i]=(math.log(h[i]/c[i])*math.log(h[i]/o[i])+
              math.log(l[i]/c[i])*math.log(l[i]/o[i]))
    s=_sma(q,period)
    return [None if z is None else math.sqrt(max(0,z*annualization))*100 for z in s]


def yang_zhang_volatility(open_,high,low,close,period=20,annualization=252):
    o,h,l,c=map(_v,(open_,high,low,close)); _same(o,h,l,c); _p(period)
    if period<2 or annualization<=0:
        raise VolatilityInputError("Yang-Zhang requires period >= 2 and positive annualization")
    overnight=[None]*len(c); close_open=[None]*len(c); rs=[None]*len(c)
    for i in range(1,len(c)):
        if None in (o[i],h[i],l[i],c[i],c[i-1]) or min(o[i],h[i],l[i],c[i],c[i-1])<=0:
            continue
        overnight[i]=math.log(o[i]/c[i-1])
        close_open[i]=math.log(c[i]/o[i])
        rs[i]=(math.log(h[i]/c[i])*math.log(h[i]/o[i])+
               math.log(l[i]/c[i])*math.log(l[i]/o[i]))
    out=[None]*len(c)
    k=0.34/(1.34+(period+1)/(period-1))
    for i in range(period,len(c)):
        a=overnight[i-period+1:i+1]
        b=close_open[i-period+1:i+1]
        d=rs[i-period+1:i+1]
        if any(z is None for z in a+b+d):
            continue
        def variance(z):
            m=sum(z)/len(z)
            return sum((v-m)**2 for v in z)/(len(z)-1)
        value=variance(a)+k*variance(b)+(1-k)*(sum(d)/period)
        out[i]=math.sqrt(max(0,value*annualization))*100
    return out


def ulcer_index(close,period=14):
    x=_v(close); _p(period)
    out=[None]*len(x)
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if any(z is None for z in w):
            continue
        peak=w[0]
        sq=[]
        for z in w:
            peak=max(peak,z)
            dd=0 if peak==0 else 100*(z-peak)/abs(peak)
            sq.append(dd*dd)
        out[i]=math.sqrt(sum(sq)/period)
    return out


def choppiness_index(high,low,close,period=14):
    h,l,c=map(_v,(high,low,close)); _same(h,l,c); _p(period)
    tr=_tr(h,l,c); out=[None]*len(c)
    for i in range(period-1,len(c)):
        a=tr[i-period+1:i+1]
        hh=h[i-period+1:i+1]; ll=l[i-period+1:i+1]
        if any(z is None for z in a+hh+ll):
            continue
        den=max(hh)-min(ll); total=sum(a)
        if den>0 and total>0:
            out[i]=100*math.log10(total/den)/math.log10(period)
    return out


def squeeze_momentum(high,low,close,bb_period=20,bb_mult=2.0,
                     kc_period=20,kc_mult=1.5):
    h,l,c=map(_v,(high,low,close)); _same(h,l,c)
    _p(bb_period); _p(kc_period)
    if bb_mult<=0 or kc_mult<=0:
        raise VolatilityInputError("multipliers must be positive")
    mid=_sma(c,bb_period); sd=_std(c,bb_period)
    kc_mid=_ema(c,kc_period); atr=_atr(h,l,c,kc_period)
    upper_bb=[None]*len(c); lower_bb=[None]*len(c)
    upper_kc=[None]*len(c); lower_kc=[None]*len(c)
    squeeze=[None]*len(c)
    for i in range(len(c)):
        if mid[i] is not None and sd[i] is not None:
            upper_bb[i]=mid[i]+bb_mult*sd[i]
            lower_bb[i]=mid[i]-bb_mult*sd[i]
        if kc_mid[i] is not None and atr[i] is not None:
            upper_kc[i]=kc_mid[i]+kc_mult*atr[i]
            lower_kc[i]=kc_mid[i]-kc_mult*atr[i]
        if None not in (upper_bb[i],lower_bb[i],upper_kc[i],lower_kc[i]):
            squeeze[i]=(lower_bb[i]>lower_kc[i] and upper_bb[i]<upper_kc[i])
    return {"upper_bb":upper_bb,"lower_bb":lower_bb,
            "upper_kc":upper_kc,"lower_kc":lower_kc,
            "squeeze_on":squeeze}


def average_range(high,low,period=14):
    h,l=map(_v,(high,low)); _same(h,l); _p(period)
    x=[None if a is None or b is None else a-b for a,b in zip(h,l)]
    return _sma(x,period)


def volatility_stop(high,low,close,period=20,multiplier=2.0):
    h,l,c=map(_v,(high,low,close)); _same(h,l,c); _p(period)
    if multiplier<=0:
        raise VolatilityInputError("multiplier must be positive")
    a=_atr(h,l,c,period)
    long=[None]*len(c); short=[None]*len(c); direction=[None]*len(c)
    for i in range(len(c)):
        if None in (a[i],h[i],l[i],c[i]):
            continue
        if i==0 or direction[i-1] is None:
            direction[i]=1
            long[i]=c[i]-multiplier*a[i]
            short[i]=c[i]+multiplier*a[i]
            continue
        prev=direction[i-1]
        if prev==1:
            long[i]=max(long[i-1] if long[i-1] is not None else -math.inf,
                        c[i]-multiplier*a[i])
            if c[i]<long[i]:
                direction[i]=-1
                short[i]=c[i]+multiplier*a[i]
            else:
                direction[i]=1
        else:
            short[i]=min(short[i-1] if short[i-1] is not None else math.inf,
                         c[i]+multiplier*a[i])
            if c[i]>short[i]:
                direction[i]=1
                long[i]=c[i]-multiplier*a[i]
            else:
                direction[i]=-1
    return {"long_stop":long,"short_stop":short,"direction":direction}


def mass_index(high,low,ema_period=9, sum_period=25):
    h,l=map(_v,(high,low)); _same(h,l)
    _p(ema_period); _p(sum_period)
    spread=[None if a is None or b is None else a-b for a,b in zip(h,l)]
    e1=_ema(spread,ema_period)
    e2=_ema(e1,ema_period)
    ratio=[None if a is None or b in (None,0) else a/b for a,b in zip(e1,e2)]
    out=[None]*len(h)
    for i in range(sum_period-1,len(h)):
        w=ratio[i-sum_period+1:i+1]
        if all(z is not None for z in w):
            out[i]=sum(w)
    return out


def vix_index(values):
    """Pass through an externally sourced VIX index series.
    This function does not calculate the CBOE VIX from OHLC."""
    return _v(values,"VIX source values")


INDICATORS = {
    "BOLLINGER_BANDWIDTH":("volatility","close","period,multiplier","Bollinger bandwidth percentage"),
    "NATR":("volatility","high,low,close","period","Normalized ATR percentage"),
    "CHAIKIN_VOLATILITY":("volatility","high,low","period,roc_period","Chaikin volatility"),
    "HISTORICAL_VOLATILITY":("volatility","close","period,annualization","Annualized close-to-close log volatility"),
    "PARKINSON_VOLATILITY":("volatility","high,low","period,annualization","Parkinson range volatility estimator"),
    "GARMAN_KLASS_VOLATILITY":("volatility","open,high,low,close","period,annualization","Garman Klass volatility estimator"),
    "ROGERS_SATCHELL_VOLATILITY":("volatility","open,high,low,close","period,annualization","Rogers Satchell volatility estimator"),
    "YANG_ZHANG_VOLATILITY":("volatility","open,high,low,close","period,annualization","Yang Zhang volatility estimator"),
    "ULCER_INDEX":("volatility","close","period","Ulcer drawdown index"),
    "VIX":("volatility","values","none","Externally sourced CBOE VIX index; not synthesized"),
    "CHOPPINESS_INDEX":("volatility","high,low,close","period","Choppiness index"),
    "SQUEEZE_MOMENTUM":("volatility","high,low,close","bb_period,bb_mult,kc_period,kc_mult","Bollinger versus Keltner squeeze state"),
    "AVERAGE_RANGE":("volatility","high,low","period","Average high-low range"),
    "VOLATILITY_STOP":("volatility","high,low,close","period,multiplier","ATR trailing volatility stop"),
    "MASS_INDEX":("volatility","high,low","ema_period,sum_period","Mass index"),
}

FUNCTIONS = {
    "BOLLINGER_BANDWIDTH":bollinger_bandwidth,
    "NATR":natr,
    "CHAIKIN_VOLATILITY":chaikin_volatility,
    "HISTORICAL_VOLATILITY":historical_volatility,
    "PARKINSON_VOLATILITY":parkinson_volatility,
    "GARMAN_KLASS_VOLATILITY":garman_klass_volatility,
    "ROGERS_SATCHELL_VOLATILITY":rogers_satchell_volatility,
    "YANG_ZHANG_VOLATILITY":yang_zhang_volatility,
    "ULCER_INDEX":ulcer_index,
    "VIX":vix_index,
    "CHOPPINESS_INDEX":choppiness_index,
    "SQUEEZE_MOMENTUM":squeeze_momentum,
    "AVERAGE_RANGE":average_range,
    "VOLATILITY_STOP":volatility_stop,
    "MASS_INDEX":mass_index,
}
