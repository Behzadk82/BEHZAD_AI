"""Phase 02.9 - Advanced and composite indicators."""
from __future__ import annotations
import functools
import inspect
import math


class IndicatorInputError(ValueError):
    """Raised when a composite indicator receives unusable input."""


_PERIOD_PARAMS = {"period", "fast", "slow", "signal", "smooth", "channel", "average"}
_SERIES_PARAMS = {"close", "high", "low", "volume", "open_", "values", "x", "y"}


def _check_period(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise IndicatorInputError(f"{name} must be a positive integer")


def _check_series(value, name):
    try:
        series = [None if item is None else float(item) for item in value]
    except (TypeError, ValueError) as exc:
        raise IndicatorInputError(f"{name} must be a numeric series") from exc
    if any(item is not None and not math.isfinite(item) for item in series):
        raise IndicatorInputError(f"{name} contains non-finite values")
    return series


def _validated(function):
    """Validate series and period arguments before the indicator body runs.

    The other indicator families reject non-finite values and non-positive
    periods; without this guard the composite family silently produced
    None-filled output for the same invalid input.
    """
    signature = inspect.signature(function)

    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        for name, value in list(bound.arguments.items()):
            if name in _PERIOD_PARAMS:
                _check_period(value, name)
            elif name in _SERIES_PARAMS:
                bound.arguments[name] = _check_series(value, name)
        return function(*bound.args, **bound.kwargs)

    return wrapper


def _x(v):
    return [None if z is None else float(z) for z in v]


def _ema(x,p):
    if p<1: raise ValueError("period must be positive")
    a=2/(p+1); out=[None]*len(x); prev=None
    for i,z in enumerate(x):
        if z is None: prev=None; continue
        prev=z if prev is None else a*z+(1-a)*prev
        out[i]=prev
    return out


def _sma(x,p):
    out=[None]*len(x)
    if p<1: raise ValueError("period must be positive")
    for i in range(p-1,len(x)):
        w=x[i-p+1:i+1]
        if all(z is not None for z in w): out[i]=sum(w)/p
    return out


def _atr(h,l,c,p=14):
    tr=[None]*len(c)
    for i in range(len(c)):
        if h[i] is None or l[i] is None: continue
        tr[i]=h[i]-l[i] if i==0 or c[i-1] is None else max(
            h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))
    return _sma(tr,p)


def _bb(x,p=20,mult=2):
    mid=_sma(x,p); up=[None]*len(x); lo=[None]*len(x)
    for i in range(p-1,len(x)):
        w=x[i-p+1:i+1]
        if any(z is None for z in w): continue
        mean=sum(w)/p
        sd=math.sqrt(sum((z-mean)**2 for z in w)/p)
        up[i]=mean+mult*sd; lo[i]=mean-mult*sd
    return up,mid,lo


@_validated
def ttm_squeeze(close,high,low,period=20):
    c,h,l=map(_x,(close,high,low))
    bu,_,bl=_bb(c,period,2)
    atr=_atr(h,l,c,period); mid=_sma(c,period)
    ku=[None]*len(c); kl=[None]*len(c); squeeze=[None]*len(c)
    for i in range(len(c)):
        if None in (mid[i],atr[i],bu[i],bl[i]): continue
        ku[i]=mid[i]+1.5*atr[i]; kl[i]=mid[i]-1.5*atr[i]
        squeeze[i]=bl[i]>kl[i] and bu[i]<ku[i]
    return {"squeeze":squeeze,"bb_upper":bu,"bb_lower":bl,
            "kc_upper":ku,"kc_lower":kl}


@_validated
def squeeze_pro(close,high,low,period=20):
    c,h,l=map(_x,(close,high,low))
    bu,_,bl=_bb(c,period,2); atr=_atr(h,l,c,period); mid=_sma(c,period)
    out=[]
    for i in range(len(c)):
        if None in (bu[i],bl[i],atr[i],mid[i]):
            out.append(None); continue
        width=bu[i]-bl[i]
        out.append({"tight":width<2*atr[i],"normal":width<3*atr[i],
                    "wide":width<4*atr[i]})
    return out


@_validated
def qqe(close,period=14,smooth=5,factor=4.236):
    x=_x(close); d=[None]+[None if x[i] is None or x[i-1] is None else x[i]-x[i-1] for i in range(1,len(x))]
    rsi=[None]*len(x)
    for i in range(period,len(x)):
        w=d[i-period+1:i+1]
        if any(z is None for z in w): continue
        gain=sum(max(z,0) for z in w)/period
        loss=sum(max(-z,0) for z in w)/period
        rsi[i]=100 if loss==0 else 100-100/(1+gain/loss)
    rs=_ema(rsi,smooth)
    delta=[None if z is None else abs(z) for z in rs]
    band=_ema(delta,period)
    return {"rsi":rs,"trailing_band":[None if z is None else z*factor for z in band]}


@_validated
def ssl_hybrid(high,low,close,period=10):
    h,l,c=map(_x,(high,low,close))
    hi=_sma(h,period); lo=_sma(l,period)
    state=0; up=[]; down=[]
    for i,z in enumerate(c):
        if z is None or hi[i] is None or lo[i] is None:
            up.append(None); down.append(None); continue
        if z>hi[i]: state=1
        elif z<lo[i]: state=-1
        up.append(hi[i] if state==1 else None)
        down.append(lo[i] if state==-1 else None)
    return {"ssl_up":up,"ssl_down":down}


@_validated
def wavetrend(high,low,close,channel=10,average=21):
    h,l,c=map(_x,(high,low,close))
    ap=[None if any(z is None for z in q) else sum(q)/3 for q in zip(h,l,c)]
    esa=_ema(ap,channel)
    dev=[None if ap[i] is None or esa[i] is None else abs(ap[i]-esa[i]) for i in range(len(c))]
    d=_ema(dev,channel)
    ci=[None if any(z is None for z in q) or q[1]==0 else (q[0]-q[2])/(.015*q[1]) for q in zip(ap,d,esa)]
    wt1=_ema(ci,average); wt2=_sma(wt1,4)
    return {"wt1":wt1,"wt2":wt2}


@_validated
def vfi(high,low,close,volume,period=20):
    h,l,c,v=map(_x,(high,low,close,volume))
    if len({len(z) for z in (h,l,c,v)})!=1: raise ValueError("series lengths differ")
    out=[None]*len(c)
    for i in range(period,len(c)):
        if any(z is None for z in c[i-period:i+1]+v[i-period:i+1]): continue
        mf=c[i]-c[i-1]
        avg=sum(v[i-period:i])/period
        out[i]=0 if avg==0 else (1 if mf>0 else -1 if mf<0 else 0)*v[i]/avg
    return out


@_validated
def vortex_trend(high,low,close,period=14):
    h,l,c=map(_x,(high,low,close)); n=len(c)
    if len(h)!=n or len(l)!=n: raise ValueError("series lengths differ")
    plus=[None]*n; minus=[None]*n
    for i in range(period,n):
        if any(z is None for z in h[i-period:i+1]+l[i-period:i+1]+c[i-period:i+1]): continue
        tr=sum(max(h[j]-l[j],abs(h[j]-c[j-1]),abs(l[j]-c[j-1])) for j in range(i-period+1,i+1))
        if tr==0: continue
        vp=sum(abs(h[j]-l[j-1]) for j in range(i-period+1,i+1))
        vm=sum(abs(l[j]-h[j-1]) for j in range(i-period+1,i+1))
        plus[i]=vp/tr; minus[i]=vm/tr
    return {"positive":plus,"negative":minus}


@_validated
def elder_impulse_system(close,fast=13,slow=26):
    c=_x(close); e1=_ema(c,fast); e2=_ema(c,slow)
    mac=[None if a is None or b is None else a-b for a,b in zip(e1,e2)]
    slope=[None]+[None if mac[i] is None or mac[i-1] is None else mac[i]-mac[i-1] for i in range(1,len(c))]
    return ["neutral" if a is None or b is None else "bullish" if a>0 and b>0 else "bearish" if a<0 and b<0 else "mixed" for a,b in zip(mac,slope)]


@_validated
def impulse_macd(close,fast=12,slow=26,signal=9):
    c=_x(close); a=_ema(c,fast); b=_ema(c,slow)
    m=[None if x is None or y is None else x-y for x,y in zip(a,b)]
    s=_ema(m,signal)
    return {"macd":m,"signal":s,"histogram":[None if x is None or y is None else x-y for x,y in zip(m,s)]}


@_validated
def trend_trigger_factor(high,low,period=15):
    h,l=map(_x,(high,low)); out=[None]*len(h)
    for i in range(period,len(h)):
        if any(z is None for z in h[i-period:i+1]+l[i-period:i+1]): continue
        bull=max(h[i-period+1:i+1])-min(l[i-period:i])
        bear=max(h[i-period:i])-min(l[i-period+1:i+1])
        out[i]=100*(bull-bear)/(bull+bear) if bull+bear else 0
    return out


@_validated
def vpci(close,volume,period=20):
    c,v=map(_x,(close,volume)); out=[None]*len(c)
    for i in range(period-1,len(c)):
        pc=c[i-period+1:i+1]; pv=v[i-period+1:i+1]
        if any(z is None for z in pc+pv): continue
        vm=sum(p*q for p,q in zip(pc,pv))/sum(pv) if sum(pv) else None
        sm=sum(pc)/period
        out[i]=None if vm is None or sm==0 else (vm-sm)/sm*100
    return out


@_validated
def relative_volume_at_time(volume,period=20):
    v=_x(volume); out=[None]*len(v)
    for i in range(period,len(v)):
        w=v[i-period:i]
        if v[i] is not None and all(z is not None for z in w):
            m=sum(w)/period
            out[i]=None if m==0 else v[i]/m
    return out


@_validated
def alphatrend(high,low,close,period=14,multiplier=1.0):
    h,l,c=map(_x,(high,low,close)); a=_atr(h,l,c,period)
    out=[None]*len(c); trend=None
    for i in range(len(c)):
        if c[i] is None or a[i] is None: continue
        candidate=c[i]-a[i]*multiplier if i and c[i]>c[i-1] else c[i]+a[i]*multiplier
        trend=candidate if trend is None else max(trend,candidate) if c[i]>trend else min(trend,candidate)
        out[i]=trend
    return out


@_validated
def halftrend(high,low,close,period=6):
    h,l,c=map(_x,(high,low,close)); hh=_sma(h,period); ll=_sma(l,period)
    out=[None]*len(c); direction=1
    for i in range(len(c)):
        if c[i] is None or hh[i] is None or ll[i] is None: continue
        if c[i]>hh[i]: direction=1
        elif c[i]<ll[i]: direction=-1
        out[i]={"direction":direction,"line":ll[i] if direction==1 else hh[i]}
    return out


@_validated
def ut_bot(high,low,close,period=10,multiplier=2.0):
    h,l,c=map(_x,(high,low,close)); a=_atr(h,l,c,period)
    out=[None]*len(c); stop=None
    for i in range(len(c)):
        if c[i] is None or a[i] is None: continue
        candidate=c[i]-multiplier*a[i]
        stop=candidate if stop is None else max(stop,candidate) if c[i]>stop else c[i]+multiplier*a[i]
        out[i]=stop
    return out


@_validated
def chandelier_exit(high,low,close,period=22,multiplier=3.0):
    h,l,c=map(_x,(high,low,close)); a=_atr(h,l,c,period)
    long=[None]*len(c); short=[None]*len(c)
    for i in range(period-1,len(c)):
        if a[i] is None or any(z is None for z in h[i-period+1:i+1]+l[i-period+1:i+1]): continue
        long[i]=max(h[i-period+1:i+1])-multiplier*a[i]
        short[i]=min(l[i-period+1:i+1])+multiplier*a[i]
    return {"long_exit":long,"short_exit":short}


@_validated
def atr_trailing_stop(high,low,close,period=14,multiplier=3.0):
    return chandelier_exit(high,low,close,period,multiplier)


@_validated
def range_filter(high,low,close,period=14,multiplier=1.0):
    h,l,c=map(_x,(high,low,close)); a=_atr(h,l,c,period)
    out=[None]*len(c); prev=None
    for i in range(len(c)):
        if c[i] is None or a[i] is None: continue
        if prev is None: prev=c[i]
        else:
            width=a[i]*multiplier
            prev=max(prev,c[i]-width) if c[i]>prev else min(prev,c[i]+width)
        out[i]=prev
    return out


@_validated
def adaptive_trend_indicator(close,fast=2,slow=30,period=10):
    c=_x(close); out=[None]*len(c)
    for i in range(period,len(c)):
        w=c[i-period:i+1]
        if any(z is None for z in w): continue
        change=abs(w[-1]-w[0]); volatility=sum(abs(w[j]-w[j-1]) for j in range(1,len(w)))
        er=0 if volatility==0 else change/volatility
        sc=(er*(2/(fast+1)-2/(slow+1))+2/(slow+1))**2
        out[i]=w[-2] if out[i-1] is None else out[i-1]+sc*(w[-1]-out[i-1])
    return out


@_validated
def machine_learning_trend_classifier(features,model=None):
    if model is None or not callable(getattr(model,"predict",None)):
        raise ValueError("trained model with predict() is required; no synthetic ML prediction")
    predictions=model.predict(features)
    return {"predictions":list(predictions),"model_type":type(model).__name__}


INDICATORS={
"TTM_SQUEEZE":("composite","close,high,low","period","TTM squeeze approximation"),
"SQUEEZE_PRO":("composite","close,high,low","period","Multi-threshold squeeze"),
"QQE":("composite","close","period,smooth,factor","QQE-style smoothed RSI bands"),
"SSL_HYBRID":("composite","high,low,close","period","SSL moving-average trend state"),
"WAVETREND":("composite","high,low,close","channel,average","WaveTrend oscillator"),
"VFI":("composite","high,low,close,volume","period","Simplified volume force index"),
"VORTEX_TREND":("composite","high,low,close","period","Vortex trend movement"),
"ELDER_IMPULSE_SYSTEM":("composite","close","fast,slow","Elder impulse state"),
"IMPULSE_MACD":("composite","close","fast,slow,signal","MACD impulse"),
"TREND_TRIGGER_FACTOR":("composite","high,low","period","Trend trigger factor"),
"VPCI":("composite","close,volume","period","Volume price confirmation"),
"RELATIVE_VOLUME_AT_TIME":("composite","volume","period","Relative volume against prior observations"),
"ALPHATREND":("composite","high,low,close","period,multiplier","AlphaTrend-style trailing line"),
"HALFTREND":("composite","high,low,close","period","HalfTrend-style direction"),
"UT_BOT":("composite","high,low,close","period,multiplier","ATR-based UT trailing stop"),
"CHANDELIER_EXIT":("composite","high,low,close","period,multiplier","Chandelier exit levels"),
"ATR_TRAILING_STOP":("composite","high,low,close","period,multiplier","ATR trailing exit levels"),
"RANGE_FILTER":("composite","high,low,close","period,multiplier","ATR range filter"),
"ADAPTIVE_TREND_INDICATOR":("composite","close","fast,slow,period","Adaptive efficiency-ratio trend"),
"MACHINE_LEARNING_TREND_CLASSIFIER":("composite","features","trained_model","Requires externally trained model"),
}
FUNCTIONS={
"TTM_SQUEEZE":ttm_squeeze,"SQUEEZE_PRO":squeeze_pro,"QQE":qqe,
"SSL_HYBRID":ssl_hybrid,"WAVETREND":wavetrend,"VFI":vfi,
"VORTEX_TREND":vortex_trend,"ELDER_IMPULSE_SYSTEM":elder_impulse_system,
"IMPULSE_MACD":impulse_macd,"TREND_TRIGGER_FACTOR":trend_trigger_factor,
"VPCI":vpci,"RELATIVE_VOLUME_AT_TIME":relative_volume_at_time,
"ALPHATREND":alphatrend,"HALFTREND":halftrend,"UT_BOT":ut_bot,
"CHANDELIER_EXIT":chandelier_exit,"ATR_TRAILING_STOP":atr_trailing_stop,
"RANGE_FILTER":range_filter,"ADAPTIVE_TREND_INDICATOR":adaptive_trend_indicator,
"MACHINE_LEARNING_TREND_CLASSIFIER":machine_learning_trend_classifier,
}
