"""Deterministic OHLCV indicator calculations. No trading signals are generated."""
from __future__ import annotations
import math
from typing import Iterable

class IndicatorInputError(ValueError): pass

def _nums(values, name="values"):
    if isinstance(values, (str, bytes)):
        raise IndicatorInputError(f"{name} must be a numeric sequence")
    try:
        iterator = iter(values)
    except TypeError as exc:
        raise IndicatorInputError(f"{name} must be a numeric sequence") from exc
    out=[]
    for x in iterator:
        if x is None: out.append(None); continue
        if isinstance(x, bool):
            raise IndicatorInputError(f"{name} contains a boolean, not a numeric observation")
        try: v=float(x)
        except (TypeError,ValueError,OverflowError): raise IndicatorInputError(f"{name} contains a non-numeric value")
        if not math.isfinite(v): raise IndicatorInputError(f"{name} contains a non-finite value")
        out.append(v)
    return out

def _period(p):
    if isinstance(p, bool) or not isinstance(p,int) or p < 1: raise IndicatorInputError("period must be a positive integer")

def sma(values, period):
    _period(period); x=_nums(values); out=[None]*len(x)
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if all(v is not None for v in w): out[i]=sum(w)/period
    return out

def ema(values, period):
    _period(period); x=_nums(values); out=[None]*len(x)
    seed=None
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if all(v is not None for v in w):
            seed=sum(w)/period; out[i]=seed; start=i+1; break
    else: return out
    alpha=2/(period+1); prev=seed
    for i in range(start,len(x)):
        if x[i] is None: prev=None; continue
        if prev is None:
            # Restart only after a complete contiguous seed window.
            w=x[i-period+1:i+1] if i-period+1>=0 else []
            if len(w)==period and all(v is not None for v in w):
                prev=sum(w)/period; out[i]=prev
        else:
            prev=alpha*x[i]+(1-alpha)*prev; out[i]=prev
    return out

def wma(values, period):
    _period(period); x=_nums(values); out=[None]*len(x); den=period*(period+1)/2
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if all(v is not None for v in w): out[i]=sum(v*(j+1) for j,v in enumerate(w))/den
    return out

def _aligned(high,low,close):
    h,l,c=map(_nums,(high,low,close))
    if not (len(h)==len(l)==len(c)): raise IndicatorInputError("OHLC arrays must have equal length")
    for i,(a,b,d) in enumerate(zip(h,l,c)):
        if None not in (a,b,d) and (a < b or d < 0 or d < b or d > a):
            raise IndicatorInputError(f"invalid OHLC relationship at index {i}")
    return h,l,c

def rsi(close, period=14):
    _period(period); x=_nums(close); out=[None]*len(x)
    if len(x)<=period: return out
    gains=[]; losses=[]
    for i in range(1,len(x)):
        if x[i] is None or x[i-1] is None: gains.append(None); losses.append(None)
        else:
            d=x[i]-x[i-1]; gains.append(max(d,0)); losses.append(max(-d,0))
        if i==period and all(v is not None for v in gains[:period]):
            ag=sum(gains[:period])/period; al=sum(losses[:period])/period
            out[i]=100.0 if al==0 and ag>0 else (50.0 if al==0 and ag==0 else 100-100/(1+ag/al))
        elif i>period:
            if gains[i-1] is None: ag=al=None
            elif ag is not None:
                ag=(ag*(period-1)+gains[i-1])/period; al=(al*(period-1)+losses[i-1])/period
            if ag is not None:
                out[i]=100.0 if al==0 and ag>0 else (50.0 if al==0 and ag==0 else 100-100/(1+ag/al))
    return out

def macd(close, fast=12, slow=26, signal=9):
    _period(fast); _period(slow); _period(signal)
    if fast>=slow: raise IndicatorInputError("MACD fast period must be less than slow period")
    a,b=ema(close,fast),ema(close,slow)
    line=[None if x is None or y is None else x-y for x,y in zip(a,b)]
    sig=ema(line,signal)
    hist=[None if x is None or y is None else x-y for x,y in zip(line,sig)]
    return {"macd":line,"signal":sig,"histogram":hist}

def stochastic(high,low,close,k_period=14,d_period=3):
    _period(k_period); _period(d_period); h,l,c=_aligned(high,low,close)
    k=[None]*len(c)
    for i in range(k_period-1,len(c)):
        hh=h[i-k_period+1:i+1]; ll=l[i-k_period+1:i+1]
        if c[i] is None or any(v is None for v in hh+ll): continue
        lo,hi=min(ll),max(hh); k[i]=50.0 if hi==lo else 100*(c[i]-lo)/(hi-lo)
    return {"k":k,"d":sma(k,d_period)}

def true_range(high,low,close):
    h,l,c=_aligned(high,low,close); out=[]
    for i in range(len(c)):
        if h[i] is None or l[i] is None or c[i] is None: out.append(None); continue
        if i==0 or c[i-1] is None: out.append(h[i]-l[i])
        else: out.append(max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])))
    return out

def atr(high,low,close,period=14):
    _period(period); tr=true_range(high,low,close); out=[None]*len(tr)
    if len(tr)<period: return out
    for i in range(period-1,len(tr)):
        w=tr[i-period+1:i+1]
        if all(v is not None for v in w): out[i]=sum(w)/period; break
    else: return out
    prev=out[i]
    for j in range(i+1,len(tr)):
        if tr[j] is None: prev=None
        elif prev is None:
            w=tr[j-period+1:j+1]
            if len(w)==period and all(v is not None for v in w): prev=sum(w)/period; out[j]=prev
        else: prev=(prev*(period-1)+tr[j])/period; out[j]=prev
    return out

def bollinger(close,period=20,multiplier=2.0):
    _period(period)
    if isinstance(multiplier, bool):
        raise IndicatorInputError("multiplier must be a finite positive number")
    try:
        multiplier=float(multiplier)
    except (TypeError,ValueError,OverflowError) as exc:
        raise IndicatorInputError("multiplier must be a finite positive number") from exc
    if not math.isfinite(multiplier) or multiplier<=0:
        raise IndicatorInputError("multiplier must be a finite positive number")
    x=_nums(close); mid=sma(x,period); upper=[None]*len(x); lower=[None]*len(x); width=[None]*len(x)
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if any(v is None for v in w): continue
        m=mid[i]; sd=math.sqrt(sum((v-m)**2 for v in w)/period)
        upper[i]=m+multiplier*sd; lower[i]=m-multiplier*sd
        width[i]=None if m==0 else (upper[i]-lower[i])/abs(m)
    return {"middle":mid,"upper":upper,"lower":lower,"width":width}

def roc(close,period=12):
    _period(period); x=_nums(close); out=[None]*len(x)
    for i in range(period,len(x)):
        a,b=x[i],x[i-period]
        if a is not None and b not in (None,0): out[i]=100*(a/b-1)
    return out

def obv(close,volume):
    c,v=_nums(close),_nums(volume,"volume")
    if len(c)!=len(v): raise IndicatorInputError("close and volume arrays must have equal length")
    if any(value is not None and value < 0 for value in v):
        raise IndicatorInputError("volume cannot be negative")
    out=[None]*len(c); running=0.0
    for i in range(len(c)):
        if c[i] is None or v[i] is None: continue
        if v[i]<0: raise IndicatorInputError("volume cannot be negative")
        if i and c[i-1] is not None:
            if c[i]>c[i-1]: running+=v[i]
            elif c[i]<c[i-1]: running-=v[i]
        out[i]=running
    return out

def adl(high,low,close,volume):
    h,l,c=_aligned(high,low,close); v=_nums(volume,"volume")
    if len(v)!=len(c): raise IndicatorInputError("OHLCV arrays must have equal length")
    if any(value is not None and value < 0 for value in v):
        raise IndicatorInputError("volume cannot be negative")
    out=[None]*len(c); running=0.0
    for i,(a,b,d,q) in enumerate(zip(h,l,c,v)):
        if None in (a,b,d,q): continue
        if q<0: raise IndicatorInputError("volume cannot be negative")
        mfm=0.0 if a==b else ((d-b)-(a-d))/(a-b)
        running+=mfm*q; out[i]=running
    return out

def support_resistance(high,low,window=20):
    _period(window); h,l=_nums(high,"high"),_nums(low,"low")
    if len(h)!=len(l): raise IndicatorInputError("high and low arrays must have equal length")
    sup=[None]*len(h); res=[None]*len(h)
    for i in range(window,len(h)):
        hw=h[i-window:i]; lw=l[i-window:i]
        if all(x is not None for x in hw+lw):
            res[i]=max(hw); sup[i]=min(lw)
    return {"support":sup,"resistance":res}

INDICATORS = {
 "SMA":("trend","close", "period", "Simple moving average"),
 "EMA":("trend","close", "period", "Exponential moving average"),
 "WMA":("trend","close", "period", "Weighted moving average"),
 "MACD":("momentum","close","fast,slow,signal","Moving average convergence divergence"),
 "RSI":("momentum","close","period","Relative strength index"),
 "STOCHASTIC":("momentum","high,low,close","k_period,d_period","Stochastic oscillator"),
 "ROC":("momentum","close","period","Rate of change"),
 "ATR":("volatility","high,low,close","period","Average true range"),
 "BOLLINGER":("volatility","close","period,multiplier","Bollinger bands"),
 "OBV":("volume","close,volume","none","On-balance volume"),
 "ADL":("volume","high,low,close,volume","none","Accumulation/distribution line"),
 "SUPPORT_RESISTANCE":("price_structure","high,low","window","Rolling support and resistance"),
}
