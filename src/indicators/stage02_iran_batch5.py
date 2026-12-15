"""Stage 02 Iran-market indicators, batch 5. Source-grounded calculations only."""
from __future__ import annotations
import math
class IranIndicatorBatch5InputError(ValueError): pass

def _vals(values,name,nonnegative=False):
    try:
        out=[]
        for x in values:
            if x is None: out.append(None); continue
            v=float(x)
            if not math.isfinite(v): raise IranIndicatorBatch5InputError(f"{name} contains non-finite value")
            if nonnegative and v<0: raise IranIndicatorBatch5InputError(f"{name} cannot be negative")
            out.append(v)
        return out
    except TypeError as e: raise IranIndicatorBatch5InputError(f"{name} must be an iterable series") from e
    except (ValueError,OverflowError) as e:
        if isinstance(e,IranIndicatorBatch5InputError): raise
        raise IranIndicatorBatch5InputError(f"{name} must be numeric or null") from e

def _same(*xs):
    if len({len(x) for x in xs})!=1: raise IranIndicatorBatch5InputError("input series lengths must match")

def free_float_change(free_float_shares):
    x=_vals(free_float_shares,"free_float_shares",True); absolute=[None]*len(x); pct=[None]*len(x)
    for i in range(1,len(x)):
        a,b=x[i-1],x[i]
        if a is not None and b is not None:
            absolute[i]=b-a; pct[i]=None if a==0 else b/a-1.0
    return {"free_float_change_shares":absolute,"free_float_change_pct":pct}

def volume_to_free_float_ratio(volume,free_float_shares):
    v=_vals(volume,"volume",True); f=_vals(free_float_shares,"free_float_shares",True); _same(v,f)
    return [None if a is None or b in (None,0) else a/b for a,b in zip(v,f)]

def dividend_adjusted_return(close,cash_dividend_per_share):
    c=_vals(close,"close",True); d=_vals(cash_dividend_per_share,"cash_dividend_per_share",True); _same(c,d); out=[None]*len(c)
    for i in range(1,len(c)):
        prev,now,div=c[i-1],c[i],d[i]
        if prev is not None and now is not None and div is not None: out[i]=None if prev==0 else (now+div)/prev-1.0
    return out

def equal_weight_index_return(constituent_returns):
    rows=[_vals(row,f"constituent_returns[{i}]") for i,row in enumerate(constituent_returns)]
    if not rows: raise IranIndicatorBatch5InputError("at least one constituent return series is required")
    _same(*rows); out=[]
    for col in zip(*rows):
        valid=[x for x in col if x is not None]; out.append(None if not valid else sum(valid)/len(valid))
    return out

def rolling_symbol_index_correlation(symbol_returns,index_returns,period=20):
    if isinstance(period,bool) or not isinstance(period,int) or period<2: raise IranIndicatorBatch5InputError("period must be an integer >= 2")
    s=_vals(symbol_returns,"symbol_returns"); idx=_vals(index_returns,"index_returns"); _same(s,idx); out=[None]*len(s)
    for i in range(period-1,len(s)):
        a=s[i-period+1:i+1]; b=idx[i-period+1:i+1]
        if any(x is None for x in a+b): continue
        ma=sum(a)/period; mb=sum(b)/period; va=sum((x-ma)**2 for x in a); vb=sum((x-mb)**2 for x in b)
        if va==0 or vb==0: continue
        cov=sum((x-ma)*(y-mb) for x,y in zip(a,b)); out[i]=cov/math.sqrt(va*vb)
    return out

INDICATORS={
 "IRAN_FREE_FLOAT_CHANGE":("iran_market","free_float_shares","none","Absolute and percentage change in provider-reported free-float shares"),
 "IRAN_VOLUME_TO_FREE_FLOAT_RATIO":("iran_market","volume,free_float_shares","none","Trading volume divided by provider-reported free-float shares; units must match"),
 "IRAN_DIVIDEND_ADJUSTED_RETURN":("iran_market","close,cash_dividend_per_share","none","Single-period total return including source-reported cash dividend per share"),
 "IRAN_EQUAL_WEIGHT_INDEX_RETURN":("iran_market","constituent_returns","none","Arithmetic equal-weight return from aligned constituent return series"),
 "IRAN_SYMBOL_INDEX_CORRELATION":("iran_market","symbol_returns,index_returns","period=20","Rolling Pearson correlation of symbol and total-index returns"),
}
FUNCTIONS={"IRAN_FREE_FLOAT_CHANGE":free_float_change,"IRAN_VOLUME_TO_FREE_FLOAT_RATIO":volume_to_free_float_ratio,"IRAN_DIVIDEND_ADJUSTED_RETURN":dividend_adjusted_return,"IRAN_EQUAL_WEIGHT_INDEX_RETURN":equal_weight_index_return,"IRAN_SYMBOL_INDEX_CORRELATION":rolling_symbol_index_correlation}
