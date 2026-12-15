"""BEHZAD_AI Phase 02.5 - Price structure and support/resistance."""
from __future__ import annotations
import math


class PriceStructureError(ValueError):
    pass


def _series(x, name="values"):
    try:
        out = [None if z is None else float(z) for z in x]
    except (TypeError, ValueError) as exc:
        raise PriceStructureError(f"{name} must be numeric or null") from exc
    if any(z is not None and not math.isfinite(z) for z in out):
        raise PriceStructureError(f"{name} contains non-finite values")
    return out


def _same(*xs):
    if len({len(x) for x in xs}) > 1:
        raise PriceStructureError("series lengths differ")


def _period(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise PriceStructureError("period must be a positive integer")


def _ohlc(high, low, close):
    h, l, c = map(_series, (high, low, close))
    _same(h, l, c)
    for i, (a, b) in enumerate(zip(h, l)):
        if a is not None and b is not None and a < b:
            raise PriceStructureError(f"high below low at index {i}")
    return h, l, c


def pivot_points(high, low, close):
    h, l, c = map(_series, (high, low, close))
    _same(h, l, c)
    out = []
    for a, b, z in zip(h, l, c):
        if None in (a, b, z):
            out.append(None)
            continue
        p = (a+b+z)/3
        out.append({"pivot":p, "r1":2*p-b, "s1":2*p-a,
                    "r2":p+(a-b), "s2":p-(a-b),
                    "r3":a+2*(p-b), "s3":b-2*(a-p)})
    return out


def fibonacci_pivot_points(high, low, close):
    h, l, c = map(_series, (high, low, close))
    _same(h, l, c)
    out=[]
    for a,b,z in zip(h,l,c):
        if None in (a,b,z):
            out.append(None); continue
        p=(a+b+z)/3; r=a-b
        out.append({"pivot":p,"r1":p+.382*r,"r2":p+.618*r,
                    "r3":p+1.0*r,"s1":p-.382*r,
                    "s2":p-.618*r,"s3":p-1.0*r})
    return out


def camarilla_pivot_points(high, low, close):
    h,l,c=map(_series,(high,low,close)); _same(h,l,c)
    out=[]
    for a,b,z in zip(h,l,c):
        if None in (a,b,z):
            out.append(None); continue
        r=a-b
        out.append({"pivot":(a+b+z)/3,
                    "r1":z+r*1.1/12,"r2":z+r*1.1/6,
                    "r3":z+r*1.1/4,"r4":z+r*1.1/2,
                    "s1":z-r*1.1/12,"s2":z-r*1.1/6,
                    "s3":z-r*1.1/4,"s4":z-r*1.1/2})
    return out


def woodie_pivot_points(high, low, close, open_):
    h,l,c,o=map(_series,(high,low,close,open_)); _same(h,l,c,o)
    out=[]
    for a,b,z,w in zip(h,l,c,o):
        if None in (a,b,z,w):
            out.append(None); continue
        p=(a+b+2*w)/4
        out.append({"pivot":p,"r1":2*p-b,"s1":2*p-a,
                    "r2":p+a-b,"s2":p-a+b})
    return out


def demark_pivot_points(high, low, close, open_):
    h,l,c,o=map(_series,(high,low,close,open_)); _same(h,l,c,o)
    out=[]
    for a,b,z,w in zip(h,l,c,o):
        if None in (a,b,z,w):
            out.append(None); continue
        x= a+2*b+z if z<w else (2*a+b+z if z>w else a+b+2*z)
        p=x/4
        out.append({"pivot":p,"r1":x/2-b,"s1":x/2-a})
    return out


def fibonacci_retracement(start, end, ratios=(0.236,0.382,0.5,0.618,0.786)):
    start=float(start); end=float(end)
    if not all(math.isfinite(x) for x in (start,end)):
        raise PriceStructureError("anchors must be finite")
    return {str(r):end-(end-start)*float(r) for r in ratios}


def fibonacci_extension(a, b, c, ratios=(0.618,1.0,1.618,2.618)):
    a,b,c=map(float,(a,b,c))
    if not all(math.isfinite(x) for x in (a,b,c)):
        raise PriceStructureError("anchors must be finite")
    move=b-a
    return {str(r):c+move*float(r) for r in ratios}


def fibonacci_projection(a, b, c, ratios=(0.618,1.0,1.618,2.618)):
    return fibonacci_extension(a,b,c,ratios)


def fibonacci_time_zones(start_index, end_index, count=10):
    if start_index<0 or end_index<=start_index or count<1:
        raise PriceStructureError("invalid time-zone anchors")
    fib=[1,1]
    while len(fib)<count:
        fib.append(fib[-1]+fib[-2])
    span=end_index-start_index
    return [end_index+span*(x-1) for x in fib[:count]]


def zigzag(high, low, deviation=5.0):
    h,l=map(_series,(high,low)); _same(h,l)
    if deviation<=0:
        raise PriceStructureError("deviation must be positive")
    out=[None]*len(h)
    pivot=None; direction=0; extreme=None; extreme_i=None
    for i,(a,b) in enumerate(zip(h,l)):
        if a is None or b is None:
            continue
        if extreme is None:
            extreme=a; extreme_i=i; pivot=b
            continue
        if direction>=0 and a>=extreme:
            extreme=a; extreme_i=i
        if direction<=0 and b<=pivot:
            pivot=b
        if direction>=0 and pivot and (extreme-pivot)/abs(pivot)*100>=deviation:
            out[extreme_i]={"type":"high","price":extreme}
            direction=-1; pivot=b; extreme=b; extreme_i=i
        elif direction<=0 and extreme and (extreme-pivot)/abs(extreme)*100>=deviation:
            out[extreme_i]={"type":"low","price":pivot}
            direction=1; extreme=a; extreme_i=i
    if extreme_i is not None:
        out[extreme_i]={"type":"high" if direction>=0 else "low",
                        "price":extreme}
    return out


def fractals(high, low, left=2, right=2):
    h,l=map(_series,(high,low)); _same(h,l)
    _period(left); _period(right)
    highs=[None]*len(h); lows=[None]*len(l)
    for i in range(left,len(h)-right):
        wh=h[i-left:i+right+1]; wl=l[i-left:i+right+1]
        if all(x is not None for x in wh) and h[i]==max(wh):
            if wh.count(h[i])==1: highs[i]={"index":i,"price":h[i]}
        if all(x is not None for x in wl) and l[i]==min(wl):
            if wl.count(l[i])==1: lows[i]={"index":i,"price":l[i]}
    return {"fractal_high":highs,"fractal_low":lows}


def donchian_breakout(high, low, close, period=20):
    h,l,c=_ohlc(high,low,close); _period(period)
    upper=[None]*len(c); lower=[None]*len(c); signal=[None]*len(c)
    for i in range(period,len(c)):
        wh=h[i-period:i]; wl=l[i-period:i]
        if any(x is None for x in wh+wl) or c[i] is None:
            continue
        upper[i]=max(wh); lower[i]=min(wl)
        signal[i]=1 if c[i]>upper[i] else (-1 if c[i]<lower[i] else 0)
    return {"upper":upper,"lower":lower,"breakout":signal}


def support_resistance_zones(high, low, tolerance_pct=0.5, min_touches=2):
    h,l=map(_series,(high,low)); _same(h,l)
    if tolerance_pct<=0 or min_touches<1:
        raise PriceStructureError("invalid zone parameters")
    points=[x for x in h+l if x is not None]
    clusters=[]
    for price in sorted(points):
        match=next((z for z in clusters
                    if abs(price-z["center"])/max(abs(z["center"]),1e-12)*100
                    <=tolerance_pct),None)
        if match is None:
            clusters.append({"prices":[price],"center":price})
        else:
            match["prices"].append(price)
            match["center"]=sum(match["prices"])/len(match["prices"])
    return [{"lower":min(z["prices"]),"upper":max(z["prices"]),
             "center":z["center"],"touches":len(z["prices"])}
            for z in clusters if len(z["prices"])>=min_touches]


def automatic_trendlines(high, low, lookback=100):
    h,l=map(_series,(high,low)); _same(h,l); _period(lookback)
    points=[]
    for i in range(max(0,len(h)-lookback),len(h)):
        if h[i] is not None: points.append((i,h[i],"high"))
        if l[i] is not None: points.append((i,l[i],"low"))
    def line(kind):
        p=[x for x in points if x[2]==kind]
        if len(p)<2: return None
        a,b=p[-2],p[-1]
        slope=(b[1]-a[1])/(b[0]-a[0])
        return {"start":a,"end":b,"slope":slope,
                "intercept":a[1]-slope*a[0]}
    return {"resistance":line("high"),"support":line("low")}


def price_channels(high, low, period=20):
    h,l=map(_series,(high,low)); _same(h,l); _period(period)
    upper=[None]*len(h); lower=[None]*len(h); mid=[None]*len(h)
    for i in range(period-1,len(h)):
        wh=h[i-period+1:i+1]; wl=l[i-period+1:i+1]
        if any(x is None for x in wh+wl): continue
        upper[i]=max(wh); lower[i]=min(wl)
        mid[i]=(upper[i]+lower[i])/2
    return {"upper":upper,"lower":lower,"mid":mid}


def gann_fan(start_index, start_price, end_index, end_price, length):
    if end_index==start_index or length<1:
        raise PriceStructureError("invalid Gann anchors")
    slope=(end_price-start_price)/(end_index-start_index)
    return {name:[start_price+slope*factor*(i-start_index)
                  for i in range(length)]
            for name,factor in (("1x1",1),("2x1",2),("1x2",.5),
                                ("3x1",3),("1x3",1/3))}


def gann_square(anchor_index, anchor_price, steps=9, price_step=1.0):
    if steps<1 or price_step<=0:
        raise PriceStructureError("invalid Gann square parameters")
    return [{"index":anchor_index+i,"price":anchor_price+j*price_step}
            for i in range(steps+1) for j in range(-steps,steps+1)]


def andrews_pitchfork(p0, p1, p2, length):
    if length<1: raise PriceStructureError("length must be positive")
    x0,y0=map(float,p0); x1,y1=map(float,p1); x2,y2=map(float,p2)
    mx,my=(x1+x2)/2,(y1+y2)/2
    if mx==x0: raise PriceStructureError("median line has zero time span")
    slope=(my-y0)/(mx-x0)
    upper_slope=(y1-y0)/(x1-x0) if x1!=x0 else slope
    lower_slope=(y2-y0)/(x2-x0) if x2!=x0 else slope
    mid=[]; upper=[]; lower=[]
    for i in range(length):
        x=x0+i
        mid.append(y0+slope*(x-x0))
        upper.append(y1+upper_slope*(x-x1))
        lower.append(y2+lower_slope*(x-x2))
    return {"median":mid,"upper":upper,"lower":lower}


def median_lines(p0,p1,length):
    if isinstance(length,bool) or not isinstance(length,int) or length<1:
        raise PriceStructureError("length must be a positive integer")
    x0,y0=map(float,p0)
    x1,y1=map(float,p1)
    if not all(math.isfinite(v) for v in (x0,y0,x1,y1)):
        raise PriceStructureError("anchors must be finite")
    if x1==x0:
        raise PriceStructureError("anchors have same index")
    slope=(y1-y0)/(x1-x0)
    return [y0+slope*i for i in range(length)]


def market_structure(high, low, left=2, right=2):
    f=fractals(high,low,left,right)
    highs=f["fractal_high"]; lows=f["fractal_low"]
    out=[None]*len(highs)
    last_high=None; last_low=None
    for i in range(len(out)):
        if highs[i] is not None: last_high=highs[i]["price"]
        if lows[i] is not None: last_low=lows[i]["price"]
        if last_high is not None and last_low is not None:
            out[i]={"swing_high":last_high,"swing_low":last_low,
                    "break_up":None,"break_down":None}
    return {"structure":out,"fractals":f}


INDICATORS = {
    "PIVOT_POINTS":("price_structure","high,low,close","none","Classic pivot levels"),
    "FIBONACCI_PIVOT_POINTS":("price_structure","high,low,close","none","Fibonacci pivot levels"),
    "CAMARILLA_PIVOT_POINTS":("price_structure","high,low,close","none","Camarilla pivot levels"),
    "WOODIE_PIVOT_POINTS":("price_structure","high,low,close,open","none","Woodie pivot levels"),
    "DEMARK_PIVOT_POINTS":("price_structure","high,low,close,open","none","DeMark pivot levels"),
    "FIBONACCI_RETRACEMENT":("price_structure","start,end","ratios","Fibonacci retracement levels"),
    "FIBONACCI_EXTENSION":("price_structure","a,b,c","ratios","Fibonacci extension levels"),
    "FIBONACCI_PROJECTION":("price_structure","a,b,c","ratios","Fibonacci projection levels"),
    "FIBONACCI_TIME_ZONES":("price_structure","start_index,end_index","count","Fibonacci time zones"),
    "ZIGZAG":("price_structure","high,low","deviation","ZigZag swing points"),
    "FRACTALS":("price_structure","high,low","left,right","Bill Williams fractals"),
    "DONCHIAN_BREAKOUT":("price_structure","high,low,close","period","Donchian breakout"),
    "SUPPORT_RESISTANCE_ZONES":("price_structure","high,low","tolerance_pct,min_touches","Clustered price zones"),
    "AUTOMATIC_TRENDLINES":("price_structure","high,low","lookback","Pivot-derived trendlines"),
    "PRICE_CHANNELS":("price_structure","high,low","period","Rolling price channels"),
    "GANN_FAN":("price_structure","anchors,length","none","Parameterized Gann fan"),
    "GANN_SQUARE":("price_structure","anchor","steps,price_step","Parameterized Gann square"),
    "ANDREWS_PITCHFORK":("price_structure","three anchors","length","Andrews pitchfork"),
    "MEDIAN_LINES":("price_structure","two anchors","length","Median line projection"),
    "MARKET_STRUCTURE":("price_structure","high,low","left,right","Swing high/low structure"),
}

FUNCTIONS = {
    "PIVOT_POINTS":pivot_points,
    "FIBONACCI_PIVOT_POINTS":fibonacci_pivot_points,
    "CAMARILLA_PIVOT_POINTS":camarilla_pivot_points,
    "WOODIE_PIVOT_POINTS":woodie_pivot_points,
    "DEMARK_PIVOT_POINTS":demark_pivot_points,
    "FIBONACCI_RETRACEMENT":fibonacci_retracement,
    "FIBONACCI_EXTENSION":fibonacci_extension,
    "FIBONACCI_PROJECTION":fibonacci_projection,
    "FIBONACCI_TIME_ZONES":fibonacci_time_zones,
    "ZIGZAG":zigzag,
    "FRACTALS":fractals,
    "DONCHIAN_BREAKOUT":donchian_breakout,
    "SUPPORT_RESISTANCE_ZONES":support_resistance_zones,
    "AUTOMATIC_TRENDLINES":automatic_trendlines,
    "PRICE_CHANNELS":price_channels,
    "GANN_FAN":gann_fan,
    "GANN_SQUARE":gann_square,
    "ANDREWS_PITCHFORK":andrews_pitchfork,
    "MEDIAN_LINES":median_lines,
    "MARKET_STRUCTURE":market_structure,
}
