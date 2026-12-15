"""BEHZAD_AI Phase 02.2 - Momentum indicators."""
from __future__ import annotations
import math


class MomentumInputError(ValueError):
    pass


def _v(values, name="values"):
    try:
        x = [None if z is None else float(z) for z in values]
    except (TypeError, ValueError) as exc:
        raise MomentumInputError(f"{name} must contain numbers or null") from exc
    if any(z is not None and not math.isfinite(z) for z in x):
        raise MomentumInputError(f"{name} contains non-finite values")
    return x


def _same(*xs):
    if len({len(x) for x in xs}) > 1:
        raise MomentumInputError("input series must have equal length")


def _p(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise MomentumInputError("period must be a positive integer")


def _sma(x, n):
    _p(n)
    out = [None] * len(x)
    for i in range(n - 1, len(x)):
        w = x[i-n+1:i+1]
        if all(v is not None for v in w):
            out[i] = sum(w) / n
    return out


def _ema(x, n):
    _p(n)
    out = [None] * len(x)
    alpha = 2 / (n + 1)
    run = []
    for i, v in enumerate(x):
        if v is None:
            run = []
            continue
        if out[i-1] is not None if i else False:
            out[i] = alpha*v + (1-alpha)*out[i-1]
        else:
            run.append(v)
            if len(run) == n:
                out[i] = sum(run)/n
                run = []
    return out


def _wilder(x, n):
    _p(n)
    out = [None] * len(x)
    run = []
    for i, v in enumerate(x):
        if v is None:
            run = []
            continue
        if i and out[i-1] is not None:
            out[i] = (out[i-1]*(n-1)+v)/n
        else:
            run.append(v)
            if len(run) == n:
                out[i] = sum(run)/n
                run = []
    return out


def _rsi(x, n=14):
    _p(n)
    gains = [None]*len(x)
    losses = [None]*len(x)
    for i in range(1, len(x)):
        if x[i] is None or x[i-1] is None:
            continue
        d = x[i]-x[i-1]
        gains[i] = max(d, 0)
        losses[i] = max(-d, 0)
    ag, al = _wilder(gains, n), _wilder(losses, n)
    out = [None]*len(x)
    for i in range(len(x)):
        if ag[i] is None or al[i] is None:
            continue
        if al[i] == 0:
            out[i] = 100.0 if ag[i] > 0 else 50.0
        else:
            out[i] = 100 - 100/(1+ag[i]/al[i])
    return out


def _roc(x, n):
    _p(n)
    out = [None]*len(x)
    for i in range(n, len(x)):
        if x[i] is not None and x[i-n] not in (None, 0):
            out[i] = 100*(x[i]/x[i-n]-1)
    return out


def _streak(x):
    out = [None]*len(x)
    count = 0
    for i in range(1, len(x)):
        if x[i] is None or x[i-1] is None:
            count = 0
            continue
        if x[i] > x[i-1]:
            count = count+1 if count > 0 else 1
        elif x[i] < x[i-1]:
            count = count-1 if count < 0 else -1
        else:
            count = 0
        out[i] = float(count)
    return out


def _percent_rank(x, period):
    _p(period)
    out = [None]*len(x)
    for i in range(period, len(x)):
        current = x[i]
        window = x[i-period:i]
        if current is None or any(v is None for v in window):
            continue
        out[i] = 100*sum(v < current for v in window)/period
    return out


def stochastic_rsi(close, rsi_period=14, stoch_period=14,
                   k_smooth=3, d_smooth=3):
    x = _v(close, "close")
    for n in (rsi_period, stoch_period, k_smooth, d_smooth):
        _p(n)
    r = _rsi(x, rsi_period)
    raw = [None]*len(x)
    for i in range(stoch_period-1, len(x)):
        w = r[i-stoch_period+1:i+1]
        if any(v is None for v in w):
            continue
        lo, hi = min(w), max(w)
        raw[i] = 0.0 if hi == lo else 100*(r[i]-lo)/(hi-lo)
    k = _sma(raw, k_smooth)
    d = _sma(k, d_smooth)
    return {"stoch_rsi": raw, "k": k, "d": d}


def williams_r(high, low, close, period=14):
    h, l, c = _v(high), _v(low), _v(close)
    _same(h, l, c); _p(period)
    out = [None]*len(c)
    for i in range(period-1, len(c)):
        hh, ll = h[i-period+1:i+1], l[i-period+1:i+1]
        if any(v is None for v in hh+ll) or c[i] is None:
            continue
        den = max(hh)-min(ll)
        out[i] = 0.0 if den == 0 else -100*(max(hh)-c[i])/den
    return out


def cci(high, low, close, period=20, constant=0.015):
    h, l, c = _v(high), _v(low), _v(close)
    _same(h, l, c); _p(period)
    if constant <= 0:
        raise MomentumInputError("constant must be positive")
    tp = [None if None in (a,b,d) else (a+b+d)/3
          for a,b,d in zip(h,l,c)]
    out = [None]*len(c)
    for i in range(period-1, len(c)):
        w = tp[i-period+1:i+1]
        if any(v is None for v in w):
            continue
        mean = sum(w)/period
        dev = sum(abs(v-mean) for v in w)/period
        out[i] = 0.0 if dev == 0 else (tp[i]-mean)/(constant*dev)
    return out


def momentum(close, period=10):
    x = _v(close, "close"); _p(period)
    out = [None]*len(x)
    for i in range(period, len(x)):
        if x[i] is not None and x[i-period] is not None:
            out[i] = x[i]-x[i-period]
    return out


def macd_histogram(close, fast=12, slow=26, signal=9):
    x = _v(close, "close")
    _p(fast); _p(slow); _p(signal)
    if fast >= slow:
        raise MomentumInputError("fast must be smaller than slow")
    a, b = _ema(x, fast), _ema(x, slow)
    line = [None if u is None or v is None else u-v
            for u,v in zip(a,b)]
    sig = _ema(line, signal)
    hist = [None if u is None or v is None else u-v
            for u,v in zip(line,sig)]
    return {"macd": line, "signal": sig, "histogram": hist}


def tsi(close, long_period=25, short_period=13, signal_period=7):
    x = _v(close, "close")
    for n in (long_period, short_period, signal_period):
        _p(n)
    if long_period < short_period:
        raise MomentumInputError("long_period must be >= short_period")
    change = [None]*len(x)
    for i in range(1, len(x)):
        if x[i] is not None and x[i-1] is not None:
            change[i] = x[i]-x[i-1]
    abs_change = [None if v is None else abs(v) for v in change]
    num = _ema(_ema(change, long_period), short_period)
    den = _ema(_ema(abs_change, long_period), short_period)
    line = [None if a is None or b in (None, 0) else 100*a/b
            for a,b in zip(num,den)]
    return {"tsi": line, "signal": _ema(line, signal_period)}


def ultimate_oscillator(high, low, close, short=7, medium=14, long=28):
    h,l,c = _v(high),_v(low),_v(close)
    _same(h,l,c)
    for n in (short,medium,long): _p(n)
    if not short < medium < long:
        raise MomentumInputError("periods must satisfy short < medium < long")
    bp=[None]*len(c); tr=[None]*len(c)
    for i in range(len(c)):
        if None in (h[i],l[i],c[i]):
            continue
        prev = c[i-1] if i and c[i-1] is not None else c[i]
        bp[i] = c[i]-min(l[i],prev)
        tr[i] = max(h[i],prev)-min(l[i],prev)
    out=[None]*len(c)
    for i in range(long-1,len(c)):
        vals=[]
        for n in (short,medium,long):
            b=bp[i-n+1:i+1]; t=tr[i-n+1:i+1]
            if any(v is None for v in b+t) or sum(t)==0:
                vals=[]; break
            vals.append(sum(b)/sum(t))
        if vals:
            out[i]=100*(4*vals[0]+2*vals[1]+vals[2])/7
    return out


def fisher_transform(high, low, period=10):
    h,l=_v(high),_v(low); _same(h,l); _p(period)
    raw=[None]*len(h); value=0.0; fish=0.0
    out=[None]*len(h)
    for i in range(period-1,len(h)):
        hh=h[i-period+1:i+1]; ll=l[i-period+1:i+1]
        if any(v is None for v in hh+ll):
            value=0.0; fish=0.0
            continue
        hi,lo=max(hh),min(ll)
        mid=(h[i]+l[i])/2
        norm=0.0 if hi==lo else 2*((mid-lo)/(hi-lo)-0.5)
        value=max(-0.999,min(0.999,0.33*norm+0.67*value))
        fish=0.5*math.log((1+value)/(1-value))+0.5*fish
        raw[i]=value; out[i]=fish
    return {"fisher":out,"normalized":raw}


def relative_vigor_index(open_=None, high=None, low=None, close=None, period=10, signal=4, **kwargs):
    # Accept both the source field name `open` and legacy Python-safe `open_`.
    if open_ is None and "open" in kwargs:
        open_ = kwargs.pop("open")
    if kwargs:
        raise TypeError(f"unexpected keyword argument(s): {', '.join(sorted(kwargs))}")
    if open_ is None:
        raise MomentumInputError("open series is required")
    o,h,l,c=map(_v,(open_,high,low,close))
    _same(o,h,l,c); _p(period); _p(signal)
    num=[None]*len(c); den=[None]*len(c)
    for i in range(len(c)):
        if None in (o[i],h[i],l[i],c[i]): continue
        num[i]=c[i]-o[i]; den[i]=h[i]-l[i]
    n=_sma(num,period); d=_sma(den,period)
    rvi=[None if a is None or b in (None,0) else a/b
         for a,b in zip(n,d)]
    return {"rvi":rvi,"signal":_sma(rvi,signal)}


def cmo(close, period=14):
    x=_v(close,"close"); _p(period)
    up=[None]*len(x); dn=[None]*len(x)
    for i in range(1,len(x)):
        if x[i] is None or x[i-1] is None: continue
        d=x[i]-x[i-1]; up[i]=max(d,0); dn[i]=max(-d,0)
    a,b=_sma(up,period),_sma(dn,period)
    return [None if u is None or v is None else
            (0.0 if u+v==0 else 100*(u-v)/(u+v))
            for u,v in zip(a,b)]


def awesome_oscillator(high, low, fast=5, slow=34):
    h,l=_v(high),_v(low); _same(h,l); _p(fast); _p(slow)
    if fast>=slow: raise MomentumInputError("fast must be smaller than slow")
    med=[None if a is None or b is None else (a+b)/2
         for a,b in zip(h,l)]
    a,b=_sma(med,fast),_sma(med,slow)
    return [None if u is None or v is None else u-v
            for u,v in zip(a,b)]


def accelerator_oscillator(high, low, fast=5, slow=34, signal=5):
    ao=awesome_oscillator(high,low,fast,slow)
    avg=_sma(ao,signal)
    return [None if a is None or b is None else a-b
            for a,b in zip(ao,avg)]


def kst(close, r1=10, r2=15, r3=20, r4=30,
        s1=10, s2=10, s3=10, s4=15, signal=9):
    x=_v(close,"close")
    periods=(r1,r2,r3,r4,s1,s2,s3,s4,signal)
    for n in periods: _p(n)
    rocs=[_roc(x,n) for n in (r1,r2,r3,r4)]
    smoothed=[_sma(z,n) for z,n in zip(rocs,(s1,s2,s3,s4))]
    line=[None]*len(x)
    for i in range(len(x)):
        vals=[z[i] for z in smoothed]
        if all(v is not None for v in vals):
            line[i]=vals[0]+2*vals[1]+3*vals[2]+4*vals[3]
    return {"kst":line,"signal":_sma(line,signal)}


def dpo(close, period=20):
    x=_v(close,"close"); _p(period)
    avg=_sma(x,period)
    shift=period//2+1
    out=[None]*len(x)
    for i in range(shift,len(x)):
        if x[i-shift] is not None and avg[i] is not None:
            out[i]=x[i-shift]-avg[i]
    return out


def ppo(close, fast=12, slow=26, signal=9):
    x=_v(close,"close"); _p(fast); _p(slow); _p(signal)
    if fast>=slow: raise MomentumInputError("fast must be smaller than slow")
    a,b=_ema(x,fast),_ema(x,slow)
    line=[None if u is None or v in (None,0) else
          100*(u-v)/v for u,v in zip(a,b)]
    sig=_ema(line,signal)
    hist=[None if u is None or v is None else u-v
          for u,v in zip(line,sig)]
    return {"ppo":line,"signal":sig,"histogram":hist}


def balance_of_power(open_, high, low, close):
    o,h,l,c=map(_v,(open_,high,low,close))
    _same(o,h,l,c)
    out=[None]*len(c)
    for i in range(len(c)):
        if None in (o[i],h[i],l[i],c[i]): continue
        den=h[i]-l[i]
        out[i]=0.0 if den==0 else (c[i]-o[i])/den
    return out


def elder_ray(high, low, close, period=13):
    h,l,c=map(_v,(high,low,close)); _same(h,l,c); _p(period)
    ema=_ema(c,period)
    bull=[None]*len(c); bear=[None]*len(c)
    for i in range(len(c)):
        if None in (h[i],l[i],ema[i]): continue
        bull[i]=h[i]-ema[i]
        bear[i]=l[i]-ema[i]
    return {"bull_power":bull,"bear_power":bear,"ema":ema}


def connors_rsi(close, rsi_period=3, streak_period=2,
                rank_period=100):
    x=_v(close,"close")
    for n in (rsi_period,streak_period,rank_period): _p(n)
    a=_rsi(x,rsi_period)
    b=_rsi(_streak(x),streak_period)
    c=_percent_rank(_roc(x,1),rank_period)
    out=[None]*len(x)
    for i in range(len(x)):
        if None not in (a[i],b[i],c[i]):
            out[i]=(a[i]+b[i]+c[i])/3
    return {"connors_rsi":out,"price_rsi":a,
            "streak_rsi":b,"percent_rank":c}


def relative_momentum_index(close, period=14, momentum_period=5):
    x=_v(close,"close"); _p(period); _p(momentum_period)
    change=[None]*len(x)
    for i in range(momentum_period,len(x)):
        if x[i] is not None and x[i-momentum_period] is not None:
            change[i]=x[i]-x[i-momentum_period]
    gains=[None if v is None else max(v,0) for v in change]
    losses=[None if v is None else max(-v,0) for v in change]
    ag,al=_wilder(gains,period),_wilder(losses,period)
    out=[None]*len(x)
    for i in range(len(x)):
        if ag[i] is None or al[i] is None: continue
        out[i]=100.0 if al[i]==0 and ag[i]>0 else (
            50.0 if al[i]==0 else 100-100/(1+ag[i]/al[i]))
    return out


def qstick(open_, close, period=8):
    o,c=map(_v,(open_,close)); _same(o,c); _p(period)
    diff=[None if a is None or b is None else b-a
          for a,b in zip(o,c)]
    return _sma(diff,period)


def smi_ergodic(close, long_period=25, short_period=13,
                signal_period=7):
    x=_v(close,"close")
    for n in (long_period,short_period,signal_period): _p(n)
    if long_period<short_period:
        raise MomentumInputError("long_period must be >= short_period")
    change=[None]*len(x)
    for i in range(1,len(x)):
        if x[i] is not None and x[i-1] is not None:
            change[i]=x[i]-x[i-1]
    absolute=[None if v is None else abs(v) for v in change]
    n=_ema(_ema(change,long_period),short_period)
    d=_ema(_ema(absolute,long_period),short_period)
    line=[None if a is None or b in (None,0) else 100*a/b
          for a,b in zip(n,d)]
    return {"smi_ergodic":line,"signal":_ema(line,signal_period)}


def price_oscillator(close, fast=12, slow=26, mode="percentage"):
    x=_v(close,"close"); _p(fast); _p(slow)
    if fast>=slow: raise MomentumInputError("fast must be smaller than slow")
    a,b=_ema(x,fast),_ema(x,slow)
    if mode not in ("percentage","absolute"):
        raise MomentumInputError("mode must be percentage or absolute")
    out=[None]*len(x)
    for i,(u,v) in enumerate(zip(a,b)):
        if u is None or v is None: continue
        if mode=="percentage":
            if v!=0: out[i]=100*(u-v)/v
        else:
            out[i]=u-v
    return out


INDICATORS = {
    "STOCHASTIC_RSI":("momentum","close","rsi_period,stoch_period,k_smooth,d_smooth","Stochastic RSI with K and D"),
    "WILLIAMS_R":("momentum","high,low,close","period","Williams Percent Range"),
    "CCI":("momentum","high,low,close","period,constant","Commodity Channel Index"),
    "MOMENTUM":("momentum","close","period","Price momentum difference"),
    "MACD_HISTOGRAM":("momentum","close","fast,slow,signal","MACD line, signal and histogram"),
    "TSI":("momentum","close","long_period,short_period,signal_period","True Strength Index"),
    "ULTIMATE_OSCILLATOR":("momentum","high,low,close","short,medium,long","Ultimate Oscillator"),
    "FISHER_TRANSFORM":("momentum","high,low","period","Fisher Transform"),
    "RVI":("momentum","open,high,low,close","period,signal","Relative Vigor Index"),
    "CMO":("momentum","close","period","Chande Momentum Oscillator"),
    "AWESOME_OSCILLATOR":("momentum","high,low","fast,slow","Awesome Oscillator"),
    "ACCELERATOR_OSCILLATOR":("momentum","high,low","fast,slow,signal","Accelerator Oscillator"),
    "KST":("momentum","close","r1,r2,r3,r4,s1,s2,s3,s4,signal","Know Sure Thing"),
    "DPO":("momentum","close","period","Detrended Price Oscillator"),
    "PPO":("momentum","close","fast,slow,signal","Percentage Price Oscillator"),
    "BALANCE_OF_POWER":("momentum","open,high,low,close","none","Balance of Power"),
    "ELDER_RAY":("momentum","high,low,close","period","Bull and Bear Power"),
    "CONNORS_RSI":("momentum","close","rsi_period,streak_period,rank_period","Connors RSI composite"),
    "RMI":("momentum","close","period,momentum_period","Relative Momentum Index"),
    "QSTICK":("momentum","open,close","period","Qstick"),
    "SMI_ERGODIC":("momentum","close","long_period,short_period,signal_period","SMI Ergodic oscillator"),
    "PRICE_OSCILLATOR":("momentum","close","fast,slow,mode","Moving average price oscillator"),
}

FUNCTIONS = {
    "STOCHASTIC_RSI":stochastic_rsi,
    "WILLIAMS_R":williams_r,
    "CCI":cci,
    "MOMENTUM":momentum,
    "MACD_HISTOGRAM":macd_histogram,
    "TSI":tsi,
    "ULTIMATE_OSCILLATOR":ultimate_oscillator,
    "FISHER_TRANSFORM":fisher_transform,
    "RVI":relative_vigor_index,
    "CMO":cmo,
    "AWESOME_OSCILLATOR":awesome_oscillator,
    "ACCELERATOR_OSCILLATOR":accelerator_oscillator,
    "KST":kst,
    "DPO":dpo,
    "PPO":ppo,
    "BALANCE_OF_POWER":balance_of_power,
    "ELDER_RAY":elder_ray,
    "CONNORS_RSI":connors_rsi,
    "RMI":relative_momentum_index,
    "QSTICK":qstick,
    "SMI_ERGODIC":smi_ergodic,
    "PRICE_OSCILLATOR":price_oscillator,
}
