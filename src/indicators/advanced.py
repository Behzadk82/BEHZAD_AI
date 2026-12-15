"""Phase 02 ZIP 02 indicator extensions. Deterministic calculations; no signals."""
from __future__ import annotations
import math

class IndicatorInputError(ValueError):
    pass

def _v(xs, name='values'):
    try: out=[None if x is None else float(x) for x in xs]
    except (TypeError,ValueError) as e: raise IndicatorInputError(f'{name} must contain numeric values or null') from e
    if any(x is not None and not math.isfinite(x) for x in out): raise IndicatorInputError(f'{name} contains non-finite values')
    return out

def _same(*xs):
    if len({len(x) for x in xs})>1: raise IndicatorInputError('input series must have equal length')

def _p(p):
    if isinstance(p,bool) or not isinstance(p,int) or p<1: raise IndicatorInputError('period must be a positive integer')

def _aligned(high,low,close):
    h,l,c=map(_v,(high,low,close)); _same(h,l,c)
    for i,(a,b,d) in enumerate(zip(h,l,c)):
        if None not in (a,b,d) and (a<b or d<0): raise IndicatorInputError(f'invalid OHLC at index {i}')
    return h,l,c

def _rolling(xs,n,fn):
    _p(n); x=_v(xs); out=[None]*len(x)
    for i in range(n-1,len(x)):
        w=x[i-n+1:i+1]
        if all(v is not None for v in w): out[i]=fn(w)
    return out

def _mean(w): return sum(w)/len(w)
def _std(w):
    m=_mean(w); return math.sqrt(sum((v-m)**2 for v in w)/len(w))
def _returns(x):
    out=[None]*len(x)
    for i in range(1,len(x)):
        if x[i] is not None and x[i-1] not in (None,0): out[i]=x[i]/x[i-1]-1
    return out

def vwap(high,low,close,volume):
    h,l,c=_aligned(high,low,close); v=_v(volume,'volume'); _same(h,v); out=[None]*len(c); pv=vol=0.0
    for i,(a,b,d,q) in enumerate(zip(h,l,c,v)):
        if None in (a,b,d,q): continue
        if q<0: raise IndicatorInputError('volume cannot be negative')
        pv+=((a+b+d)/3)*q; vol+=q
        if vol: out[i]=pv/vol
    return out

def rolling_vwap(high,low,close,volume,period=20):
    _p(period); h,l,c=_aligned(high,low,close); v=_v(volume,'volume'); _same(h,v); out=[None]*len(c)
    for i in range(period-1,len(c)):
        w=list(zip(h[i-period+1:i+1],l[i-period+1:i+1],c[i-period+1:i+1],v[i-period+1:i+1]))
        if any(None in row for row in w): continue
        if any(row[3]<0 for row in w): raise IndicatorInputError('volume cannot be negative')
        vol=sum(row[3] for row in w)
        if vol: out[i]=sum(((a+b+d)/3)*q for a,b,d,q in w)/vol
    return out

def money_flow_index(high,low,close,volume,period=14):
    _p(period); h,l,c=_aligned(high,low,close); v=_v(volume,'volume'); _same(h,v)
    if any(q is not None and q<0 for q in v): raise IndicatorInputError('volume cannot be negative')
    tp=[None if None in (a,b,d) else (a+b+d)/3 for a,b,d in zip(h,l,c)]
    mf=[None if t is None or q is None else t*q for t,q in zip(tp,v)]
    pos=[0.0]*len(c); neg=[0.0]*len(c)
    for i in range(1,len(c)):
        if tp[i] is None or tp[i-1] is None or mf[i] is None: pos[i]=neg[i]=None
        elif tp[i]>tp[i-1]: pos[i]=mf[i]
        elif tp[i]<tp[i-1]: neg[i]=mf[i]
    out=[None]*len(c)
    for i in range(period,len(c)):
        a=pos[i-period+1:i+1]; b=neg[i-period+1:i+1]
        if any(x is None for x in a+b): continue
        ps,ns=sum(a),sum(b)
        out[i]=100.0 if ns==0 and ps>0 else (50.0 if ns==0 and ps==0 else 100-100/(1+ps/ns))
    return out

def chaikin_money_flow(high,low,close,volume,period=20):
    _p(period); h,l,c=_aligned(high,low,close); v=_v(volume,'volume'); _same(h,v); mfv=[]
    for a,b,d,q in zip(h,l,c,v):
        if None in (a,b,d,q): mfv.append(None)
        else:
            if q<0: raise IndicatorInputError('volume cannot be negative')
            mfv.append((0.0 if a==b else ((d-b)-(a-d))/(a-b))*q)
    out=[None]*len(c)
    for i in range(period-1,len(c)):
        m=mfv[i-period+1:i+1]; vv=v[i-period+1:i+1]
        if any(x is None for x in m+vv): continue
        den=sum(vv); out[i]=None if den==0 else sum(m)/den
    return out

def zscore(values,period=20):
    _p(period); x=_v(values); out=[None]*len(x)
    for i in range(period-1,len(x)):
        w=x[i-period+1:i+1]
        if any(v is None for v in w): continue
        sd=_std(w); out[i]=0.0 if sd==0 else (w[-1]-_mean(w))/sd
    return out

def rolling_std(values,period=20): return _rolling(values,period,_std)
def rolling_variance(values,period=20): return _rolling(values,period,lambda w:_std(w)**2)

def rolling_correlation(x,y,period=20):
    a,b=_v(x,'x'),_v(y,'y'); _same(a,b); _p(period); out=[None]*len(a)
    for i in range(period-1,len(a)):
        aa=a[i-period+1:i+1]; bb=b[i-period+1:i+1]
        if any(v is None for v in aa+bb): continue
        ma,mb=_mean(aa),_mean(bb); da=[v-ma for v in aa]; db=[v-mb for v in bb]
        den=math.sqrt(sum(v*v for v in da)*sum(v*v for v in db)); out[i]=None if den==0 else sum(u*v for u,v in zip(da,db))/den
    return out

def rolling_beta(asset,benchmark,period=60):
    a,b=_v(asset,'asset'),_v(benchmark,'benchmark'); _same(a,b); _p(period); ra,rb=_returns(a),_returns(b); out=[None]*len(a)
    for i in range(period,len(a)):
        aa=ra[i-period+1:i+1]; bb=rb[i-period+1:i+1]
        if any(v is None for v in aa+bb): continue
        mb=_mean(bb); ma=_mean(aa); var=sum((v-mb)**2 for v in bb)/period
        out[i]=None if var==0 else sum((u-ma)*(v-mb) for u,v in zip(aa,bb))/period/var
    return out

def autocorrelation(values,lag=1,period=30):
    _p(lag); _p(period); x=_v(values); out=[None]*len(x)
    for i in range(lag+period-1,len(x)):
        w=x[i-period-lag+1:i+1]; left=w[:period]; right=w[lag:lag+period]
        if any(v is None for v in left+right): continue
        ml,mr=_mean(left),_mean(right); dl=[v-ml for v in left]; dr=[v-mr for v in right]
        den=math.sqrt(sum(v*v for v in dl)*sum(v*v for v in dr)); out[i]=None if den==0 else sum(a*b for a,b in zip(dl,dr))/den
    return out

def dominant_cycle(values,min_lag=5,max_lag=30,period=60):
    _p(min_lag); _p(max_lag); _p(period)
    if min_lag>=max_lag: raise IndicatorInputError('min_lag must be less than max_lag')
    x=_v(values); out=[None]*len(x)
    for i in range(period+max_lag-1,len(x)):
        w=x[i-period-max_lag+1:i+1]; best=None
        for lag in range(min_lag,max_lag+1):
            left=w[max_lag-lag:max_lag-lag+period]; right=w[max_lag:max_lag+period]
            if len(left)!=period or len(right)!=period or any(v is None for v in left+right): continue
            ml,mr=_mean(left),_mean(right); dl=[v-ml for v in left]; dr=[v-mr for v in right]
            den=math.sqrt(sum(v*v for v in dl)*sum(v*v for v in dr))
            corr=None if den==0 else sum(a*b for a,b in zip(dl,dr))/den
            if corr is not None and (best is None or corr>best[0]): best=(corr,lag)
        if best: out[i]=float(best[1])
    return out

def adx(high,low,close,period=14):
    _p(period); h,l,c=_aligned(high,low,close); n=len(c); plus=[None]*n; minus=[None]*n; tr=[None]*n
    for i in range(1,n):
        if None in (h[i],l[i],c[i-1],h[i-1],l[i-1]): continue
        up=h[i]-h[i-1]; dn=l[i-1]-l[i]
        plus[i]=up if up>dn and up>0 else 0.0; minus[i]=dn if dn>up and dn>0 else 0.0
        tr[i]=max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))
    pdi=[None]*n; mdi=[None]*n; dx=[None]*n
    for i in range(period,n):
        a,b,t=plus[i-period+1:i+1],minus[i-period+1:i+1],tr[i-period+1:i+1]
        if any(v is None for v in a+b+t): continue
        st=sum(t); pdi[i]=None if st==0 else 100*sum(a)/st; mdi[i]=None if st==0 else 100*sum(b)/st
        den=(pdi[i] or 0)+(mdi[i] or 0); dx[i]=0.0 if den==0 else 100*abs((pdi[i] or 0)-(mdi[i] or 0))/den
    adxv=[None]*n
    for i in range(2*period-1,n):
        w=dx[i-period+1:i+1]
        if all(v is not None for v in w): adxv[i]=_mean(w)
    return {'plus_di':pdi,'minus_di':mdi,'adx':adxv}

def aroon(high,low,period=25):
    _p(period); h,l=_v(high,'high'),_v(low,'low'); _same(h,l); up=[None]*len(h); dn=[None]*len(h)
    for i in range(period,len(h)):
        hh=h[i-period:i+1]; ll=l[i-period:i+1]
        if any(v is None for v in hh+ll): continue
        up[i]=100*(period-hh[::-1].index(max(hh)))/period
        dn[i]=100*(period-ll[::-1].index(min(ll)))/period
    return {'aroon_up':up,'aroon_down':dn,'oscillator':[None if a is None or b is None else a-b for a,b in zip(up,dn)]}

def donchian(high,low,period=20):
    _p(period); h,l=_v(high,'high'),_v(low,'low'); _same(h,l); upper=[None]*len(h); lower=[None]*len(h)
    for i in range(period-1,len(h)):
        a,b=h[i-period+1:i+1],l[i-period+1:i+1]
        if all(v is not None for v in a+b): upper[i]=max(a); lower[i]=min(b)
    mid=[None if a is None or b is None else (a+b)/2 for a,b in zip(upper,lower)]
    return {'upper':upper,'middle':mid,'lower':lower}

def ichimoku(high,low,conversion=9,base=26,span_b=52,displacement=26):
    for p in (conversion,base,span_b,displacement): _p(p)
    h,l=_v(high,'high'),_v(low,'low'); _same(h,l)
    def mid(n):
        z=[None]*len(h)
        for i in range(n-1,len(h)):
            a,b=h[i-n+1:i+1],l[i-n+1:i+1]
            if all(v is not None for v in a+b): z[i]=(max(a)+min(b))/2
        return z
    conv,bas,wide=mid(conversion),mid(base),mid(span_b)
    lead_a=[None if a is None or b is None else (a+b)/2 for a,b in zip(conv,bas)]
    return {'conversion':conv,'base':bas,'span_a_unshifted':lead_a,'span_b_unshifted':wide}

def keltner(high,low,close,ema_values,atr_values,multiplier=2.0):
    h,l,c=_aligned(high,low,close); e,a=_v(ema_values,'ema'),_v(atr_values,'atr'); _same(c,e,a)
    if not math.isfinite(float(multiplier)) or multiplier<=0: raise IndicatorInputError('multiplier must be positive')
    upper=[None if x is None or y is None else x+multiplier*y for x,y in zip(e,a)]
    lower=[None if x is None or y is None else x-multiplier*y for x,y in zip(e,a)]
    return {'middle':e,'upper':upper,'lower':lower}

def price_limit_position(close,lower_limit,upper_limit):
    c,lo,hi=map(_v,(close,lower_limit,upper_limit)); _same(c,lo,hi); out=[None]*len(c)
    for i,(x,a,b) in enumerate(zip(c,lo,hi)):
        if None in (x,a,b): continue
        if b<a: raise IndicatorInputError(f'upper limit below lower limit at index {i}')
        out[i]=None if b==a else (x-a)/(b-a)
    return out

def order_book_imbalance(buy_volume,sell_volume):
    b,s=map(_v,(buy_volume,sell_volume)); _same(b,s); out=[None]*len(b)
    for i,(x,y) in enumerate(zip(b,s)):
        if x is None or y is None: continue
        if x<0 or y<0: raise IndicatorInputError('queue volumes cannot be negative')
        out[i]=None if x+y==0 else (x-y)/(x+y)
    return out

def retail_flow_imbalance(retail_buy_volume,retail_sell_volume,institutional_buy_volume,institutional_sell_volume):
    rb,rs,ib,is_=map(_v,(retail_buy_volume,retail_sell_volume,institutional_buy_volume,institutional_sell_volume)); _same(rb,rs,ib,is_); out=[None]*len(rb)
    for i,vals in enumerate(zip(rb,rs,ib,is_)):
        if any(v is None for v in vals): continue
        if any(v<0 for v in vals): raise IndicatorInputError('trade volumes cannot be negative')
        retail=vals[0]-vals[1]; inst=vals[2]-vals[3]; den=abs(retail)+abs(inst)
        out[i]=None if den==0 else (retail-inst)/den
    return out

def advance_decline_line(advancers,decliners):
    a,d=map(_v,(advancers,decliners)); _same(a,d); out=[None]*len(a); running=0.0
    for i,(x,y) in enumerate(zip(a,d)):
        if x is None or y is None: continue
        if x<0 or y<0: raise IndicatorInputError('advance/decline counts cannot be negative')
        running+=x-y; out[i]=running
    return out

INDICATORS = {
 'VWAP':('volume','high,low,close,volume','none','Cumulative typical-price volume weighted average'),
 'ROLLING_VWAP':('volume','high,low,close,volume','period','Rolling volume weighted average'),
 'MFI':('volume','high,low,close,volume','period','Money Flow Index'),
 'CMF':('volume','high,low,close,volume','period','Chaikin Money Flow'),
 'ZSCORE':('statistical','values','period','Rolling population z-score'),
 'ROLLING_STD':('statistical','values','period','Rolling population standard deviation'),
 'ROLLING_VARIANCE':('statistical','values','period','Rolling population variance'),
 'ROLLING_CORRELATION':('statistical','x,y','period','Rolling Pearson correlation'),
 'ROLLING_BETA':('statistical','asset,benchmark','period','Rolling beta of simple returns'),
 'AUTOCORRELATION':('statistical','values','lag,period','Rolling lag autocorrelation'),
 'DOMINANT_CYCLE':('cycles','values','min_lag,max_lag,period','Lag with strongest positive rolling autocorrelation'),
 'ADX':('composite','high,low,close','period','Average Directional Index and directional components'),
 'AROON':('composite','high,low','period','Aroon up/down and oscillator'),
 'DONCHIAN':('composite','high,low','period','Donchian channel'),
 'ICHIMOKU':('composite','high,low','conversion,base,span_b,displacement','Ichimoku lines; spans returned unshifted'),
 'KELTNER':('composite','high,low,close,ema_values,atr_values','multiplier','Keltner channel from supplied EMA and ATR'),
 'PRICE_LIMIT_POSITION':('iran_market','close,lower_limit,upper_limit','none','Close position within supplied daily price limits'),
 'ORDER_BOOK_IMBALANCE':('iran_market','buy_volume,sell_volume','none','Bid/ask displayed queue volume imbalance'),
 'RETAIL_FLOW_IMBALANCE':('iran_market','retail_buy_volume,retail_sell_volume,institutional_buy_volume,institutional_sell_volume','none','Retail versus institutional net-volume imbalance'),
 'ADVANCE_DECLINE_LINE':('iran_market','advancers,decliners','none','Cumulative market breadth advance-decline line'),
}

FUNCTIONS = {
 'VWAP':vwap,'ROLLING_VWAP':rolling_vwap,'MFI':money_flow_index,'CMF':chaikin_money_flow,
 'ZSCORE':zscore,'ROLLING_STD':rolling_std,'ROLLING_VARIANCE':rolling_variance,
 'ROLLING_CORRELATION':rolling_correlation,'ROLLING_BETA':rolling_beta,
 'AUTOCORRELATION':autocorrelation,'DOMINANT_CYCLE':dominant_cycle,
 'ADX':adx,'AROON':aroon,'DONCHIAN':donchian,'ICHIMOKU':ichimoku,'KELTNER':keltner,
 'PRICE_LIMIT_POSITION':price_limit_position,'ORDER_BOOK_IMBALANCE':order_book_imbalance,
 'RETAIL_FLOW_IMBALANCE':retail_flow_imbalance,'ADVANCE_DECLINE_LINE':advance_decline_line,
}

# Phase 02.1 trend extensions
from . import trend as _trend
INDICATORS.update(_trend.INDICATORS)
FUNCTIONS.update(_trend.FUNCTIONS)

# Phase 02.2 momentum extensions
from . import momentum as _momentum
INDICATORS.update(_momentum.INDICATORS)
FUNCTIONS.update(_momentum.FUNCTIONS)

# Phase 02.3 volatility extensions
from . import volatility as _volatility
INDICATORS.update(_volatility.INDICATORS)
FUNCTIONS.update(_volatility.FUNCTIONS)

# Phase 02.4 volume extensions
from . import volume as _volume
INDICATORS.update(_volume.INDICATORS)
FUNCTIONS.update(_volume.FUNCTIONS)



# BEHZAD_PHASE_02_5_PRICE_STRUCTURE
from . import price_structure as _price_structure
INDICATORS.update(_price_structure.INDICATORS)
FUNCTIONS.update(_price_structure.FUNCTIONS)



# BEHZAD_PHASE_02_6_ORDERFLOW
from . import orderflow as _orderflow
INDICATORS.update(_orderflow.INDICATORS)
FUNCTIONS.update(_orderflow.FUNCTIONS)



# BEHZAD_PHASE_02_7_TO_02_10_INTEGRATION
from . import statistical as _statistical
INDICATORS.update(_statistical.INDICATORS)
FUNCTIONS.update(_statistical.FUNCTIONS)

from . import cycles as _cycles
INDICATORS.update(_cycles.INDICATORS)
FUNCTIONS.update(_cycles.FUNCTIONS)

from . import composite as _composite
INDICATORS.update(_composite.INDICATORS)
FUNCTIONS.update(_composite.FUNCTIONS)

from . import iran_market as _iran_market
INDICATORS.update(_iran_market.INDICATORS)
FUNCTIONS.update(_iran_market.FUNCTIONS)


