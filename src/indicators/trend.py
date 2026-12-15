"""BEHZAD_AI Phase 02.1 - Trend indicators."""
from __future__ import annotations
import math


class IndicatorInputError(ValueError):
    pass


def _series(values, name="values"):
    try:
        out = [None if x is None else float(x) for x in values]
    except (TypeError, ValueError) as exc:
        raise IndicatorInputError(f"{name} must be numeric or null") from exc
    if any(x is not None and not math.isfinite(x) for x in out):
        raise IndicatorInputError(f"{name} contains non-finite values")
    return out


def _period(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise IndicatorInputError("period must be a positive integer")


def _same(*xs):
    if len({len(x) for x in xs}) > 1:
        raise IndicatorInputError("input series must have equal length")


def _ema(x, n):
    _period(n)
    out = [None] * len(x)
    alpha = 2.0 / (n + 1)
    seed = []
    for i, v in enumerate(x):
        if v is None:
            seed = []
            continue
        seed.append(v)
        if len(seed) < n:
            continue
        if len(seed) == n and out[i] is None:
            out[i] = sum(seed) / n
            seed = []
        elif i > 0 and out[i - 1] is not None:
            out[i] = alpha * v + (1 - alpha) * out[i - 1]
    return out


def _sma(x, n):
    _period(n)
    out = [None] * len(x)
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if all(v is not None for v in w):
            out[i] = sum(w) / n
    return out


def _wma(x, n):
    _period(n)
    out = [None] * len(x)
    den = n * (n + 1) / 2
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if all(v is not None for v in w):
            out[i] = sum((j + 1) * v for j, v in enumerate(w)) / den
    return out


def _rolling_mid(h, l, n):
    _period(n)
    out = [None] * len(h)
    for i in range(n - 1, len(h)):
        a, b = h[i-n+1:i+1], l[i-n+1:i+1]
        if all(v is not None for v in a + b):
            out[i] = (max(a) + min(b)) / 2
    return out


def _tr(h, l, c):
    out = [None] * len(c)
    for i in range(1, len(c)):
        if None not in (h[i], l[i], c[i-1]):
            out[i] = max(h[i]-l[i], abs(h[i]-c[i-1]),
                         abs(l[i]-c[i-1]))
    return out


def _atr(h, l, c, n):
    tr = _tr(h, l, c)
    out = [None] * len(c)
    if len(c) <= n:
        return out
    w = tr[1:n+1]
    if all(v is not None for v in w):
        out[n] = sum(w) / n
    for i in range(n+1, len(c)):
        if tr[i] is not None and out[i-1] is not None:
            out[i] = (out[i-1] * (n-1) + tr[i]) / n
    return out


def vwma(close, volume, period=20):
    c, v = _series(close, "close"), _series(volume, "volume")
    _same(c, v); _period(period)
    if any(x is not None and x < 0 for x in v):
        raise IndicatorInputError("volume cannot be negative")
    out = [None] * len(c)
    for i in range(period-1, len(c)):
        a, b = c[i-period+1:i+1], v[i-period+1:i+1]
        if any(x is None for x in a+b):
            continue
        den = sum(b)
        if den:
            out[i] = sum(x*y for x, y in zip(a, b)) / den
    return out


def smma(values, period=14):
    x = _series(values); _period(period)
    out = [None] * len(x)
    if len(x) < period:
        return out
    for i in range(period-1, len(x)):
        if i == period-1:
            w = x[:period]
            if all(v is not None for v in w):
                out[i] = sum(w)/period
        elif x[i] is not None and out[i-1] is not None:
            out[i] = (out[i-1]*(period-1)+x[i])/period
    return out


def dema(values, period=20):
    x = _series(values); _period(period)
    e1 = _ema(x, period)
    e2 = _ema(e1, period)
    return [None if a is None or b is None else 2*a-b
            for a, b in zip(e1, e2)]


def tema(values, period=20):
    x = _series(values); _period(period)
    e1 = _ema(x, period); e2 = _ema(e1, period); e3 = _ema(e2, period)
    return [None if None in (a,b,c) else 3*a-3*b+c
            for a,b,c in zip(e1,e2,e3)]


def hma(values, period=20):
    x = _series(values); _period(period)
    half = max(1, period//2); root = max(1, int(math.sqrt(period)))
    a, b = _wma(x, half), _wma(x, period)
    diff = [None if u is None or v is None else 2*u-v
            for u,v in zip(a,b)]
    return _wma(diff, root)


def zlema(values, period=20):
    x = _series(values); _period(period)
    lag = (period-1)//2
    adjusted = [None if x[i] is None or
                (i-lag >= 0 and x[i-lag] is None)
                else x[i] if i-lag < 0
                else 2*x[i]-x[i-lag] for i in range(len(x))]
    return _ema(adjusted, period)


def kama(values, period=10, fast=2, slow=30):
    x = _series(values); _period(period); _period(fast); _period(slow)
    if fast > slow:
        raise IndicatorInputError("fast must not exceed slow")
    out = [None]*len(x)
    f = 2/(fast+1); s = 2/(slow+1)
    for i in range(period, len(x)):
        w = x[i-period:i+1]
        if any(v is None for v in w):
            continue
        change = abs(x[i]-x[i-period])
        volatility = sum(abs(w[j]-w[j-1]) for j in range(1,len(w)))
        er = 0.0 if volatility == 0 else change/volatility
        sc = (er*(f-s)+s)**2
        if out[i-1] is None:
            out[i] = x[i]
        else:
            out[i] = out[i-1]+sc*(x[i]-out[i-1])
    return out


def alma(values, period=9, offset=0.85, sigma=6.0):
    x = _series(values); _period(period)
    if not 0 <= offset <= 1 or sigma <= 0:
        raise IndicatorInputError("invalid ALMA offset or sigma")
    m = offset*(period-1); s = period/sigma
    weights = [math.exp(-((i-m)**2)/(2*s*s)) for i in range(period)]
    den = sum(weights); out = [None]*len(x)
    for i in range(period-1,len(x)):
        w = x[i-period+1:i+1]
        if all(v is not None for v in w):
            out[i] = sum(a*b for a,b in zip(w,weights))/den
    return out


def mcginley_dynamic(values, period=14):
    x = _series(values); _period(period)
    out = [None]*len(x)
    for i,v in enumerate(x):
        if v is None:
            continue
        if i == 0 or out[i-1] is None or out[i-1] == 0:
            out[i] = v
        else:
            ratio = v/out[i-1]
            out[i] = out[i-1] + (v-out[i-1])/(period*ratio**4)
    return out


def supertrend(high, low, close, period=10, multiplier=3.0):
    h,l,c = map(_series,(high,low,close)); _same(h,l,c); _period(period)
    if multiplier <= 0:
        raise IndicatorInputError("multiplier must be positive")
    a = _atr(h,l,c,period)
    upper=[None]*len(c); lower=[None]*len(c)
    line=[None]*len(c); direction=[None]*len(c)
    for i in range(len(c)):
        if None in (h[i],l[i],c[i],a[i]):
            continue
        mid=(h[i]+l[i])/2
        bu=mid+multiplier*a[i]; bl=mid-multiplier*a[i]
        if i == 0 or upper[i-1] is None:
            upper[i],lower[i]=bu,bl
            direction[i]=1
            line[i]=bl
            continue
        upper[i] = bu if bu < upper[i-1] or c[i-1] > upper[i-1] else upper[i-1]
        lower[i] = bl if bl > lower[i-1] or c[i-1] < lower[i-1] else lower[i-1]
        prev=direction[i-1] or 1
        direction[i] = -1 if prev == 1 and c[i] < lower[i] else (
            1 if prev == -1 and c[i] > upper[i] else prev)
        line[i] = lower[i] if direction[i] == 1 else upper[i]
    return {"supertrend":line,"direction":direction,
            "upper_band":upper,"lower_band":lower}


def parabolic_sar(high, low, step=0.02, maximum=0.2):
    h,l=map(_series,(high,low)); _same(h,l)
    if step <= 0 or maximum < step:
        raise IndicatorInputError("invalid SAR acceleration parameters")
    n=len(h); out=[None]*n
    if n < 2: return out
    if any(v is None for v in h[:2]+l[:2]): return out
    up = (h[1]+l[1]) >= (h[0]+l[0])
    af=step; ep=max(h[0],h[1]) if up else min(l[0],l[1])
    sar=min(l[0],l[1]) if up else max(h[0],h[1])
    out[1]=sar
    for i in range(2,n):
        if None in (h[i],l[i],h[i-1],l[i-1]):
            continue
        sar=sar+af*(ep-sar)
        if up:
            sar=min(sar,l[i-1],l[i-2] if l[i-2] is not None else l[i-1])
            if l[i] < sar:
                up=False; sar=ep; ep=l[i]; af=step
            elif h[i] > ep:
                ep=h[i]; af=min(maximum,af+step)
        else:
            sar=max(sar,h[i-1],h[i-2] if h[i-2] is not None else h[i-1])
            if h[i] > sar:
                up=True; sar=ep; ep=h[i]; af=step
            elif l[i] < ep:
                ep=l[i]; af=min(maximum,af+step)
        out[i]=sar
    return out


def vortex(high, low, close, period=14):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c); _period(period)
    n=len(c); tr=_tr(h,l,c); plus=[None]*n; minus=[None]*n
    for i in range(1,n):
        if None not in (h[i],l[i],h[i-1],l[i-1]):
            plus[i]=abs(h[i]-l[i-1]); minus[i]=abs(l[i]-h[i-1])
    vp=[None]*n; vm=[None]*n
    for i in range(period,n):
        a=tr[i-period+1:i+1]; b=plus[i-period+1:i+1]; d=minus[i-period+1:i+1]
        if any(v is None for v in a+b+d): continue
        den=sum(a)
        if den:
            vp[i]=sum(b)/den; vm[i]=sum(d)/den
    return {"vortex_plus":vp,"vortex_minus":vm}


def dmi(high, low, close, period=14):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c); _period(period)
    n=len(c); tr=_tr(h,l,c); pd=[None]*n; md=[None]*n
    for i in range(1,n):
        if None in (h[i],l[i],h[i-1],l[i-1]):
            continue
        up=h[i]-h[i-1]; down=l[i-1]-l[i]
        pd[i]=up if up>down and up>0 else 0.0
        md[i]=down if down>up and down>0 else 0.0
    pdi=[None]*n; mdi=[None]*n; dx=[None]*n
    for i in range(period,n):
        a,b,t=pd[i-period+1:i+1],md[i-period+1:i+1],tr[i-period+1:i+1]
        if any(v is None for v in a+b+t): continue
        den=sum(t)
        if den:
            pdi[i]=100*sum(a)/den; mdi[i]=100*sum(b)/den
            z=pdi[i]+mdi[i]
            dx[i]=0 if z==0 else 100*abs(pdi[i]-mdi[i])/z
    return {"plus_di":pdi,"minus_di":mdi,"dx":dx}


def trix(values, period=15, signal_period=9):
    x=_series(values); _period(period); _period(signal_period)
    a=_ema(_ema(_ema(x,period),period),period)
    out=[None]*len(x)
    for i in range(1,len(x)):
        if a[i] is not None and a[i-1] not in (None,0):
            out[i]=100*(a[i]/a[i-1]-1)
    return {"trix":out,"signal":_ema(out,signal_period)}


def linear_regression_indicator(values, period=14):
    x=_series(values); _period(period)
    slope=[None]*len(x); intercept=[None]*len(x); r2=[None]*len(x)
    xx=list(range(period)); xm=sum(xx)/period
    den=sum((z-xm)**2 for z in xx)
    for i in range(period-1,len(x)):
        y=x[i-period+1:i+1]
        if any(v is None for v in y): continue
        ym=sum(y)/period
        m=sum((a-xm)*(b-ym) for a,b in zip(xx,y))/den
        b=ym-m*xm
        pred=[b+m*z for z in xx]
        ss=sum((v-ym)**2 for v in y)
        err=sum((v-p)**2 for v,p in zip(y,pred))
        slope[i]=m; intercept[i]=b
        r2[i]=1.0 if ss==0 and err==0 else (0.0 if ss==0 else max(0.0,1-err/ss))
    return {"slope":slope,"intercept":intercept,"r_squared":r2}


def moving_average_ribbon(values, periods=(5,10,20,30,50,100)):
    x=_series(values)
    if not periods or any(not isinstance(p,int) or p<1 for p in periods):
        raise IndicatorInputError("periods must be positive integers")
    return {f"sma_{p}":_sma(x,p) for p in periods}


def alligator(high, low, jaw=13, teeth=8, lips=5):
    h,l=map(_series,(high,low)); _same(h,l)
    median=[None if a is None or b is None else (a+b)/2 for a,b in zip(h,l)]
    return {"jaw":smma(median,jaw),"teeth":smma(median,teeth),
            "lips":smma(median,lips)}


def frama(high, low, close, period=16, long_period=198):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c)
    _period(period); _period(long_period)
    if period < 2 or period % 2:
        raise IndicatorInputError("FRAMA period must be an even integer")
    out=[None]*len(c); alpha_fast=2/(long_period+1)
    half=period//2
    for i in range(period-1,len(c)):
        hh=h[i-period+1:i+1]; ll=l[i-period+1:i+1]
        if any(v is None for v in hh+ll) or c[i] is None: continue
        r1=(max(hh[:half])-min(ll[:half]))/half
        r2=(max(hh[half:])-min(ll[half:]))/half
        r3=(max(hh)-min(ll))/period
        dim=1.0 if r1<=0 or r2<=0 or r3<=0 else (
            math.log((r1+r2)/r3)/math.log(2))
        alpha=math.exp(-4.6*(dim-1))
        alpha=min(1.0,max(alpha,alpha_fast))
        out[i]=c[i] if out[i-1] is None else alpha*c[i]+(1-alpha)*out[i-1]
    return out


def chande_kroll_stop(high, low, close, period=10, atr_period=10, multiplier=1.0):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c)
    _period(period); _period(atr_period)
    if multiplier <= 0: raise IndicatorInputError("multiplier must be positive")
    a=_atr(h,l,c,atr_period); n=len(c)
    long=[None]*n; short=[None]*n
    raw_long=[None]*n; raw_short=[None]*n
    for i in range(n):
        if a[i] is not None and h[i] is not None and l[i] is not None:
            raw_long[i]=h[i]-multiplier*a[i]
            raw_short[i]=l[i]+multiplier*a[i]
    for i in range(period-1,n):
        wl=raw_long[i-period+1:i+1]; ws=raw_short[i-period+1:i+1]
        if all(v is not None for v in wl+ws):
            long[i]=min(wl); short[i]=max(ws)
    return {"long_stop":long,"short_stop":short}


def coppock_curve(close, long_roc=14, short_roc=11, wma_period=10):
    c=_series(close); _period(long_roc); _period(short_roc); _period(wma_period)
    def roc(n):
        z=[None]*len(c)
        for i in range(n,len(c)):
            if c[i] is not None and c[i-n] not in (None,0):
                z[i]=100*(c[i]/c[i-n]-1)
        return z
    a,b=roc(long_roc),roc(short_roc)
    s=[None if x is None or y is None else x+y for x,y in zip(a,b)]
    return _wma(s,wma_period)


def schaff_trend_cycle(close, fast=23, slow=50, cycle=10, factor=0.5):
    c=_series(close); _period(fast); _period(slow); _period(cycle)
    if fast>=slow or not 0<factor<=1:
        raise IndicatorInputError("invalid STC parameters")
    macd=[None if a is None or b is None else a-b
          for a,b in zip(_ema(c,fast),_ema(c,slow))]
    def stoch(x):
        out=[None]*len(x)
        for i in range(cycle-1,len(x)):
            w=x[i-cycle+1:i+1]
            if any(v is None for v in w): continue
            lo,hi=min(w),max(w)
            out[i]=0 if hi==lo else 100*(x[i]-lo)/(hi-lo)
        return out
    k=stoch(macd)
    smooth=[None]*len(c)
    for i,v in enumerate(k):
        if v is not None:
            smooth[i]=v if i==0 or smooth[i-1] is None else (
                smooth[i-1]+factor*(v-smooth[i-1]))
    d=stoch(smooth)
    out=[None]*len(c)
    for i,v in enumerate(d):
        if v is not None:
            out[i]=v if i==0 or out[i-1] is None else (
                out[i-1]+factor*(v-out[i-1]))
    return out


def ssl_channel(high, low, close, period=10):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c); _period(period)
    hh=_sma(h,period); ll=_sma(l,period)
    up=[None]*len(c); dn=[None]*len(c); state=[None]*len(c)
    for i in range(len(c)):
        if None in (hh[i],ll[i],c[i]): continue
        if c[i]>hh[i]: state[i]=1
        elif c[i]<ll[i]: state[i]=-1
        elif i and state[i-1] is not None: state[i]=state[i-1]
        if state[i] is not None:
            up[i]=ll[i] if state[i]==1 else hh[i]
            dn[i]=hh[i] if state[i]==1 else ll[i]
    return {"ssl_up":up,"ssl_down":dn,"state":state}


def trend_magic(high, low, close, period=20, multiplier=1.0):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c); _period(period)
    if multiplier<=0: raise IndicatorInputError("multiplier must be positive")
    mid=_sma(c,period); a=_atr(h,l,c,period)
    line=[None]*len(c); state=[None]*len(c)
    for i in range(len(c)):
        if mid[i] is None or a[i] is None or c[i] is None: continue
        lower=mid[i]-multiplier*a[i]; upper=mid[i]+multiplier*a[i]
        if c[i]>upper: state[i]=1
        elif c[i]<lower: state[i]=-1
        elif i and state[i-1] is not None: state[i]=state[i-1]
        if state[i] is not None:
            line[i]=lower if state[i]==1 else upper
    return {"trend_magic":line,"direction":state}


INDICATORS = {
    "VWMA": ("trend","close,volume","period","Volume weighted moving average"),
    "SMMA": ("trend","values","period","Smoothed moving average"),
    "DEMA": ("trend","values","period","Double exponential moving average"),
    "TEMA": ("trend","values","period","Triple exponential moving average"),
    "HMA": ("trend","values","period","Hull moving average"),
    "ZLEMA": ("trend","values","period","Zero lag exponential moving average"),
    "KAMA": ("trend","values","period,fast,slow","Kaufman adaptive moving average"),
    "ALMA": ("trend","values","period,offset,sigma","Arnaud Legoux moving average"),
    "MCGINLEY_DYNAMIC": ("trend","values","period","McGinley dynamic"),
    "SUPERTREND": ("trend","high,low,close","period,multiplier","ATR based Supertrend"),
    "PARABOLIC_SAR": ("trend","high,low","step,maximum","Parabolic stop and reverse"),
    "VORTEX": ("trend","high,low,close","period","Vortex positive and negative lines"),
    "DMI": ("trend","high,low,close","period","Directional movement index"),
    "TRIX": ("trend","values","period,signal_period","Triple smoothed rate of change"),
    "LINEAR_REGRESSION_INDICATOR": ("trend","values","period","Rolling regression slope, intercept and R squared"),
    "MOVING_AVERAGE_RIBBON": ("trend","values","periods","Multiple simple moving averages"),
    "ALLIGATOR": ("trend","high,low","jaw,teeth,lips","Smoothed median price lines"),
    "FRAMA": ("trend","high,low,close","period,long_period","Fractal adaptive moving average"),
    "CHANDE_KROLL_STOP": ("trend","high,low,close","period,atr_period,multiplier","Chande Kroll trailing stop"),
    "COPPOCK_CURVE": ("trend","close","long_roc,short_roc,wma_period","Coppock momentum trend curve"),
    "SCHAFF_TREND_CYCLE": ("trend","close","fast,slow,cycle,factor","Schaff trend cycle"),
    "SSL_CHANNEL": ("trend","high,low,close","period","SSL channel"),
    "TREND_MAGIC": ("trend","high,low,close","period,multiplier","ATR and moving average trend line"),
}

FUNCTIONS = {
    "VWMA":vwma, "SMMA":smma, "DEMA":dema, "TEMA":tema, "HMA":hma,
    "ZLEMA":zlema, "KAMA":kama, "ALMA":alma,
    "MCGINLEY_DYNAMIC":mcginley_dynamic, "SUPERTREND":supertrend,
    "PARABOLIC_SAR":parabolic_sar, "VORTEX":vortex, "DMI":dmi,
    "TRIX":trix, "LINEAR_REGRESSION_INDICATOR":linear_regression_indicator,
    "MOVING_AVERAGE_RIBBON":moving_average_ribbon, "ALLIGATOR":alligator,
    "FRAMA":frama, "CHANDE_KROLL_STOP":chande_kroll_stop,
    "COPPOCK_CURVE":coppock_curve, "SCHAFF_TREND_CYCLE":schaff_trend_cycle,
    "SSL_CHANNEL":ssl_channel, "TREND_MAGIC":trend_magic,
}
