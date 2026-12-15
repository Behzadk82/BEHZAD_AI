"""Phase 02.8 - Cycle and time-series indicators."""
from __future__ import annotations
import math


class CycleInputError(ValueError):
    pass


def _x(values):
    out=[None if z is None else float(z) for z in values]
    if any(z is not None and not math.isfinite(z) for z in out):
        raise CycleInputError("non-finite input")
    return out


def _valid(values):
    return [z for z in values if z is not None]


def _mean(x):
    return sum(x)/len(x) if x else 0.0


def _ema(x,period):
    if period<1: raise CycleInputError("period must be positive")
    out=[None]*len(x); alpha=2/(period+1); prev=None
    for i,z in enumerate(x):
        if z is None: prev=None; continue
        prev=z if prev is None else alpha*z+(1-alpha)*prev
        out[i]=prev
    return out


def ehlers_mesa(values,fast=10,slow=30):
    x=_x(values)
    f=_ema(x,fast); s=_ema(x,slow)
    return [None if a is None or b is None else a-b for a,b in zip(f,s)]


def hilbert_transform(values):
    x=_x(values); out=[None]*len(x)
    # Four-sample FIR approximation; not a full analytic-signal FFT.
    for i in range(6,len(x)):
        w=x[i-6:i+1]
        if any(z is None for z in w): continue
        out[i]=(0.0962*w[0]+0.5769*w[2]-0.5769*w[4]-0.0962*w[6])
    return out


def sinewave_indicator(values,period=20):
    x=_x(values)
    if period<4: raise CycleInputError("period must be >= 4")
    out=[None]*len(x)
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if any(z is None for z in w): continue
        m=_mean(w); amp=max(w)-min(w)
        out[i]=0.0 if amp==0 else math.sin(2*math.pi*(w[-1]-m)/amp)
    return out


def fisher_cycle(values,period=10):
    x=_x(values)
    if period<2: raise CycleInputError("period must be >= 2")
    out=[None]*len(x); prev=0.0
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if any(z is None for z in w): continue
        lo,hi=min(w),max(w)
        v=0 if hi==lo else 2*((w[-1]-lo)/(hi-lo)-.5)
        v=max(-.999,min(.999,.33*v+.67*prev))
        prev=v
        out[i]=.5*math.log((1+v)/(1-v))
    return out


def spectral_analysis(values):
    x=_valid(_x(values))
    n=len(x)
    if n<4: raise CycleInputError("at least four observations required")
    mean=_mean(x); centered=[z-mean for z in x]
    result=[]
    for k in range(1,n//2+1):
        re=sum(v*math.cos(2*math.pi*k*i/n) for i,v in enumerate(centered))
        im=sum(v*math.sin(2*math.pi*k*i/n) for i,v in enumerate(centered))
        power=re*re+im*im
        result.append({"frequency":k/n,"period":n/k,"power":power})
    return sorted(result,key=lambda z:z["power"],reverse=True)


def fourier_transform(values):
    x=_valid(_x(values)); n=len(x)
    if n<2: raise CycleInputError("at least two observations required")
    out=[]
    for k in range(n):
        re=sum(v*math.cos(2*math.pi*k*i/n) for i,v in enumerate(x))
        im=-sum(v*math.sin(2*math.pi*k*i/n) for i,v in enumerate(x))
        out.append({"frequency":k/n,"real":re,"imag":im,
                    "magnitude":math.hypot(re,im)})
    return out


def wavelet_analysis(values,scales=(2,4,8)):
    x=_x(values); out={}
    for scale in scales:
        if scale<1: raise CycleInputError("scales must be positive")
        row=[None]*len(x)
        for i in range(2*scale,len(x)):
            w=x[i-2*scale:i+1]
            if any(z is None for z in w): continue
            row[i]=sum(w[j]*(-1 if j<scale else 1)
                       for j in range(2*scale+1))/(2*scale+1)
        out[str(scale)]=row
    return out


def seasonal_cycle(values,period):
    x=_x(values)
    if period<2: raise CycleInputError("period must be >= 2")
    buckets=[[] for _ in range(period)]
    for i,z in enumerate(x):
        if z is not None: buckets[i%period].append(z)
    return [None if not b else _mean(b) for b in buckets]


def time_series_decomposition(values,period):
    x=_x(values)
    if period<2: raise CycleInputError("period must be >= 2")
    trend=[None]*len(x)
    half=period//2
    for i in range(half,len(x)-half):
        w=x[i-half:i+half+1]
        if all(z is not None for z in w): trend[i]=_mean(w)
    seasonal=[0.0]*period
    groups=[[] for _ in range(period)]
    for i,z in enumerate(x):
        if z is not None and trend[i] is not None:
            groups[i%period].append(z-trend[i])
    seasonal=[_mean(g) if g else 0.0 for g in groups]
    season=[seasonal[i%period] for i in range(len(x))]
    residual=[None if x[i] is None or trend[i] is None
              else x[i]-trend[i]-season[i] for i in range(len(x))]
    return {"trend":trend,"seasonal":season,"residual":residual}


def cycle_oscillator(values,short_period=10,long_period=30):
    if short_period>=long_period:
        raise CycleInputError("short_period must be smaller than long_period")
    return ehlers_mesa(values,short_period,long_period)


def calendar_seasonality(values,timestamps,group="month"):
    if len(values)!=len(timestamps):
        raise CycleInputError("values and timestamps lengths differ")
    buckets={}
    for value,stamp in zip(values,timestamps):
        if value is None: continue
        if not isinstance(stamp,dict):
            raise CycleInputError("timestamps must be date component dictionaries")
        key=stamp.get(group)
        if key is None: raise CycleInputError(f"timestamp missing {group}")
        buckets.setdefault(str(key),[]).append(float(value))
    return {k:{"count":len(v),"mean":_mean(v)} for k,v in sorted(buckets.items())}


INDICATORS={
"EHLERS_MESA":("cycles","values","fast,slow","EMA spread cycle approximation"),
"HILBERT_TRANSFORM":("cycles","values","none","FIR Hilbert transform approximation"),
"SINEWAVE_INDICATOR":("cycles","values","period","Normalized sinewave cycle"),
"FISHER_CYCLE":("cycles","values","period","Fisher cycle transform"),
"SPECTRAL_ANALYSIS":("cycles","values","none","Discrete spectral power analysis"),
"FOURIER_TRANSFORM":("cycles","values","none","Discrete Fourier transform"),
"WAVELET_ANALYSIS":("cycles","values","scales","Multi-scale Haar-like transform"),
"SEASONAL_CYCLE":("cycles","values","period","Position-based seasonal means"),
"TIME_SERIES_DECOMPOSITION":("cycles","values","period","Additive trend seasonal residual decomposition"),
"CYCLE_OSCILLATOR":("cycles","values","short,long","Short-long EMA cycle oscillator"),
"CALENDAR_SEASONALITY":("cycles","values,timestamps","group","Calendar-group seasonality"),
}
FUNCTIONS={
"EHLERS_MESA":ehlers_mesa,"HILBERT_TRANSFORM":hilbert_transform,
"SINEWAVE_INDICATOR":sinewave_indicator,"FISHER_CYCLE":fisher_cycle,
"SPECTRAL_ANALYSIS":spectral_analysis,"FOURIER_TRANSFORM":fourier_transform,
"WAVELET_ANALYSIS":wavelet_analysis,"SEASONAL_CYCLE":seasonal_cycle,
"TIME_SERIES_DECOMPOSITION":time_series_decomposition,
"CYCLE_OSCILLATOR":cycle_oscillator,"CALENDAR_SEASONALITY":calendar_seasonality,
}


# BEHZAD_PHASE_02_9_DOMINANT_CYCLE_ESTIMATE
def dominant_cycle_estimate(values, min_lag=5, max_lag=30):
    """Estimate the dominant cycle length using rolling autocorrelation."""
    values = [float(v) for v in values]

    if not isinstance(min_lag, int) or not isinstance(max_lag, int):
        raise TypeError("min_lag and max_lag must be integers")
    if min_lag < 2 or max_lag < min_lag:
        raise ValueError("Invalid lag range")

    result = []

    for end in range(len(values)):
        window = values[:end + 1]
        upper = min(max_lag, len(window) // 2)

        if upper < min_lag:
            result.append(None)
            continue

        best_lag = None
        best_corr = -float("inf")

        for lag in range(min_lag, upper + 1):
            left = window[:-lag]
            right = window[lag:]

            if len(left) < 3:
                continue

            mean_left = sum(left) / len(left)
            mean_right = sum(right) / len(right)

            a = [v - mean_left for v in left]
            b = [v - mean_right for v in right]

            numerator = sum(x * y for x, y in zip(a, b))
            denominator = math.sqrt(
                sum(x * x for x in a) * sum(y * y for y in b)
            )

            if denominator == 0:
                continue

            corr = numerator / denominator

            if corr > best_corr:
                best_corr = corr
                best_lag = lag

        result.append(float(best_lag) if best_lag is not None else None)

    return result


INDICATORS["DOMINANT_CYCLE_ESTIMATE"] = (
    "cycles",
    "values",
    "min_lag,max_lag",
    "Rolling dominant cycle length estimated by autocorrelation",
)
FUNCTIONS["DOMINANT_CYCLE_ESTIMATE"] = dominant_cycle_estimate
