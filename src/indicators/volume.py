"""BEHZAD_AI Phase 02.4 - Volume indicators."""
from __future__ import annotations
import math


class VolumeInputError(ValueError):
    pass


def _v(x,name="values"):
    try:
        z=[None if a is None else float(a) for a in x]
    except (TypeError,ValueError) as exc:
        raise VolumeInputError(f"{name} must be numeric or null") from exc
    if any(a is not None and not math.isfinite(a) for a in z):
        raise VolumeInputError(f"{name} contains non-finite values")
    return z


def _same(*x):
    if len({len(z) for z in x})>1:
        raise VolumeInputError("series lengths differ")


def _p(n):
    if isinstance(n,bool) or not isinstance(n,int) or n<1:
        raise VolumeInputError("period must be a positive integer")


def _sma(x,n):
    _p(n); out=[None]*len(x)
    for i in range(n-1,len(x)):
        w=x[i-n+1:i+1]
        if all(z is not None for z in w):
            out[i]=sum(w)/n
    return out


def _ema(x,n):
    _p(n); out=[None]*len(x); seed=[]; alpha=2/(n+1)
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


def volume(values):
    return _v(values,"volume")


def volume_sma(values,period=20):
    x=_v(values,"volume"); _p(period)
    if any(z is not None and z<0 for z in x):
        raise VolumeInputError("volume cannot be negative")
    return _sma(x,period)


def chaikin_oscillator(high,low,close,volume_values,fast=3,slow=10):
    h,l,c,v=map(_v,(high,low,close,volume_values))
    _same(h,l,c,v); _p(fast); _p(slow)
    if fast>=slow:
        raise VolumeInputError("fast must be smaller than slow")
    ad=[0.0]*len(c); running=0.0
    for i in range(len(c)):
        if None in (h[i],l[i],c[i],v[i]):
            ad[i]=None
            continue
        den=h[i]-l[i]
        mfm=0.0 if den==0 else ((c[i]-l[i])-(h[i]-c[i]))/den
        running+=mfm*v[i]
        ad[i]=running
    a,b=_ema(ad,fast),_ema(ad,slow)
    return [None if x is None or y is None else x-y for x,y in zip(a,b)]


def _profile(price,volume_values,bins=24):
    p,v=_v(price,"price"),_v(volume_values,"volume")
    _same(p,v)
    if isinstance(bins,bool) or not isinstance(bins,int) or bins<1:
        raise VolumeInputError("bins must be a positive integer")
    pairs=[(a,b) for a,b in zip(p,v) if a is not None and b is not None]
    if not pairs:
        return {"levels":[],"poc":None,"total_volume":0.0}
    lo=min(a for a,b in pairs); hi=max(a for a,b in pairs)
    if hi==lo:
        return {"levels":[{"lower":lo,"upper":hi,"volume":sum(b for a,b in pairs)}],
                "poc":lo,"total_volume":sum(b for a,b in pairs)}
    width=(hi-lo)/bins
    levels=[0.0]*bins
    for price_,vol in pairs:
        if vol<0: raise VolumeInputError("volume cannot be negative")
        idx=min(bins-1,int((price_-lo)/width))
        levels[idx]+=vol
    result=[]
    for i,z in enumerate(levels):
        result.append({"lower":lo+i*width,"upper":lo+(i+1)*width,"volume":z})
    poc_index=max(range(bins),key=lambda i:levels[i])
    return {"levels":result,
            "poc":(result[poc_index]["lower"]+result[poc_index]["upper"])/2,
            "total_volume":sum(levels)}


def volume_profile(price,volume_values,bins=24):
    return _profile(price,volume_values,bins)


def fixed_range_volume_profile(price,volume_values,start,end,bins=24):
    p,v=_v(price),_v(volume_values); _same(p,v)
    if start<0 or end<start or end>=len(p):
        raise VolumeInputError("invalid fixed range indices")
    return _profile(p[start:end+1],v[start:end+1],bins)


def visible_range_volume_profile(price,volume_values,bins=24):
    return _profile(price,volume_values,bins)


def anchored_vwap(high,low,close,volume_values,anchor=0):
    h,l,c,v=map(_v,(high,low,close,volume_values)); _same(h,l,c,v)
    if isinstance(anchor,bool) or not isinstance(anchor,int) or not 0<=anchor<len(c):
        raise VolumeInputError("anchor must be a valid zero-based index")
    out=[None]*len(c); num=0.0; den=0.0
    for i in range(anchor,len(c)):
        if None in (h[i],l[i],c[i],v[i]):
            continue
        if v[i]<0: raise VolumeInputError("volume cannot be negative")
        tp=(h[i]+l[i]+c[i])/3
        num+=tp*v[i]; den+=v[i]
        if den:
            out[i]=num/den
    return out


def pvt(close,volume_values):
    c,v=map(_v,(close,volume_values)); _same(c,v)
    out=[None]*len(c); total=0.0
    for i in range(len(c)):
        if c[i] is None or v[i] is None:
            continue
        if v[i]<0: raise VolumeInputError("volume cannot be negative")
        if i and c[i-1] not in (None,0):
            total+=v[i]*(c[i]-c[i-1])/c[i-1]
        out[i]=total
    return out


def force_index(close,volume_values,period=13):
    c,v=map(_v,(close,volume_values)); _same(c,v); _p(period)
    raw=[None]*len(c)
    for i in range(1,len(c)):
        if None not in (c[i],c[i-1],v[i]):
            raw[i]=(c[i]-c[i-1])*v[i]
    return _ema(raw,period)


def ease_of_movement(high,low,volume_values,period=14,box_ratio=1e8):
    h,l,v=map(_v,(high,low,volume_values)); _same(h,l,v); _p(period)
    if box_ratio<=0: raise VolumeInputError("box_ratio must be positive")
    raw=[None]*len(h)
    for i in range(1,len(h)):
        if None in (h[i],l[i],h[i-1],l[i-1],v[i]):
            continue
        distance=((h[i]+l[i])/2)-((h[i-1]+l[i-1])/2)
        box=(v[i]/box_ratio)/(h[i]-l[i]) if h[i]!=l[i] else 0
        raw[i]=0.0 if box==0 else distance/box
    return _sma(raw,period)


def klinger_volume_oscillator(high,low,close,volume_values,
                              fast=34,slow=55,signal=13):
    h,l,c,v=map(_v,(high,low,close,volume_values)); _same(h,l,c,v)
    for n in (fast,slow,signal): _p(n)
    if fast>=slow: raise VolumeInputError("fast must be smaller than slow")
    trend=[None]*len(c); dm=[None]*len(c); cm=[None]*len(c)
    vf=[None]*len(c); prev_trend=1; prev_dm=0.0; prev_cm=0.0
    for i in range(len(c)):
        if None in (h[i],l[i],c[i],v[i]): continue
        current=h[i]+l[i]+c[i]
        dm[i]=h[i]-l[i]
        if i==0 or trend[i-1] is None:
            trend[i]=1; cm[i]=dm[i]
        else:
            prev=h[i-1]+l[i-1]+c[i-1]
            trend[i]=1 if current>prev else (-1 if current<prev else trend[i-1])
            cm[i]=prev_cm+dm[i] if trend[i]==prev_trend else dm[i]+prev_dm
        if cm[i] and cm[i]!=0:
            vf[i]=v[i]*abs(2*dm[i]/cm[i]-1)*trend[i]*100
        prev_trend=trend[i]; prev_dm=dm[i]; prev_cm=cm[i]
    a,b=_ema(vf,fast),_ema(vf,slow)
    line=[None if x is None or y is None else x-y for x,y in zip(a,b)]
    return {"klinger":line,"signal":_ema(line,signal)}


def negative_volume_index(close,volume_values):
    c,v=map(_v,(close,volume_values)); _same(c,v)
    out=[None]*len(c); value=1000.0
    for i in range(len(c)):
        if c[i] is None or v[i] is None: continue
        if i and c[i-1] not in (None,0) and v[i-1] is not None and v[i]<v[i-1]:
            value*=1+(c[i]-c[i-1])/c[i-1]
        out[i]=value
    return out


def positive_volume_index(close,volume_values):
    c,v=map(_v,(close,volume_values)); _same(c,v)
    out=[None]*len(c); value=1000.0
    for i in range(len(c)):
        if c[i] is None or v[i] is None: continue
        if i and c[i-1] not in (None,0) and v[i-1] is not None and v[i]>v[i-1]:
            value*=1+(c[i]-c[i-1])/c[i-1]
        out[i]=value
    return out


def volume_rate_of_change(volume_values,period=14):
    v=_v(volume_values); _p(period)
    out=[None]*len(v)
    for i in range(period,len(v)):
        if v[i] is not None and v[i-period] not in (None,0):
            out[i]=100*(v[i]/v[i-period]-1)
    return out


def relative_volume(volume_values,period=20):
    v=_v(volume_values); _p(period)
    avg=_sma(v,period)
    return [None if a is None or b in (None,0) else a/b
            for a,b in zip(v,avg)]


def volume_delta(buy_volume,sell_volume):
    b,s=map(_v,(buy_volume,sell_volume)); _same(b,s)
    out=[None]*len(b)
    for i in range(len(b)):
        if b[i] is not None and s[i] is not None:
            if b[i]<0 or s[i]<0: raise VolumeInputError("volumes cannot be negative")
            out[i]=b[i]-s[i]
    return out


def cumulative_volume_delta(buy_volume,sell_volume):
    d=volume_delta(buy_volume,sell_volume)
    out=[None]*len(d); total=0.0
    for i,x in enumerate(d):
        if x is not None:
            total+=x
            out[i]=total
    return out


def buy_sell_volume(buy_volume,sell_volume):
    b,s=map(_v,(buy_volume,sell_volume)); _same(b,s)
    if any(x is not None and x<0 for x in b+s):
        raise VolumeInputError("volumes cannot be negative")
    return {"buy_volume":b,"sell_volume":s}


def market_facilitation_index(high,low,volume_values):
    h,l,v=map(_v,(high,low,volume_values)); _same(h,l,v)
    out=[None]*len(h)
    for i in range(len(h)):
        if None in (h[i],l[i],v[i]): continue
        if v[i]<0: raise VolumeInputError("volume cannot be negative")
        out[i]=None if v[i]==0 else (h[i]-l[i])/v[i]
    return out


INDICATORS = {
    "VOLUME":("volume","volume_values","none","Raw traded volume series"),
    "VOLUME_SMA":("volume","volume_values","period","Simple moving average of volume"),
    "CHAIKIN_OSCILLATOR":("volume","high,low,close,volume_values","fast,slow","Chaikin accumulation distribution oscillator"),
    "VOLUME_PROFILE":("volume","price,volume_values","bins","Binned volume profile and point of control"),
    "FIXED_RANGE_VOLUME_PROFILE":("volume","price,volume_values","start,end,bins","Volume profile over explicit index range"),
    "VISIBLE_RANGE_VOLUME_PROFILE":("volume","price,volume_values","bins","Volume profile over supplied visible series"),
    "ANCHORED_VWAP":("volume","high,low,close,volume_values","anchor","VWAP from a specified index"),
    "PVT":("volume","close,volume_values","none","Price volume trend"),
    "FORCE_INDEX":("volume","close,volume_values","period","Elder Force Index"),
    "EASE_OF_MOVEMENT":("volume","high,low,volume_values","period,box_ratio","Ease of Movement"),
    "KLINGER_VOLUME_OSCILLATOR":("volume","high,low,close,volume_values","fast,slow,signal","Klinger volume oscillator"),
    "NVI":("volume","close,volume_values","none","Negative Volume Index"),
    "PVI":("volume","close,volume_values","none","Positive Volume Index"),
    "VOLUME_ROC":("volume","volume_values","period","Volume rate of change"),
    "RELATIVE_VOLUME":("volume","volume_values","period","Current volume divided by rolling average"),
    "VOLUME_DELTA":("volume","buy_volume,sell_volume","none","Buy minus sell volume from supplied classified data"),
    "CUMULATIVE_VOLUME_DELTA":("volume","buy_volume,sell_volume","none","Cumulative classified buy sell volume delta"),
    "BUY_SELL_VOLUME":("volume","buy_volume,sell_volume","none","Supplied buy and sell volume series"),
    "MARKET_FACILITATION_INDEX":("volume","high,low,volume_values","none","Market Facilitation Index"),
}

FUNCTIONS = {
    "VOLUME":volume,
    "VOLUME_SMA":volume_sma,
    "CHAIKIN_OSCILLATOR":chaikin_oscillator,
    "VOLUME_PROFILE":volume_profile,
    "FIXED_RANGE_VOLUME_PROFILE":fixed_range_volume_profile,
    "VISIBLE_RANGE_VOLUME_PROFILE":visible_range_volume_profile,
    "ANCHORED_VWAP":anchored_vwap,
    "PVT":pvt,
    "FORCE_INDEX":force_index,
    "EASE_OF_MOVEMENT":ease_of_movement,
    "KLINGER_VOLUME_OSCILLATOR":klinger_volume_oscillator,
    "NVI":negative_volume_index,
    "PVI":positive_volume_index,
    "VOLUME_ROC":volume_rate_of_change,
    "RELATIVE_VOLUME":relative_volume,
    "VOLUME_DELTA":volume_delta,
    "CUMULATIVE_VOLUME_DELTA":cumulative_volume_delta,
    "BUY_SELL_VOLUME":buy_sell_volume,
    "MARKET_FACILITATION_INDEX":market_facilitation_index,
}
