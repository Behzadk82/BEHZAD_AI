
import sqlite3,json,math,hashlib
from datetime import datetime,timezone

def _vals(a):
    out=[]
    for v in a:
        if v is None: out.append(None)
        else:
            v=float(v)
            if not math.isfinite(v): raise ValueError("non-finite input")
            out.append(v)
    return out

def sma(a,n):
    a=_vals(a)
    if n<1: raise ValueError("period must be positive")
    out=[None]*len(a)
    for i in range(n-1,len(a)):
        w=a[i-n+1:i+1]
        if all(v is not None for v in w): out[i]=sum(w)/n
    return out

def ema(a,n):
    a=_vals(a)
    if n<1: raise ValueError("period must be positive")
    out=[None]*len(a);alpha=2/(n+1);seed=[];prev=None
    for i,v in enumerate(a):
        if v is None: seed=[];prev=None;continue
        if prev is None:
            seed.append(v)
            if len(seed)==n: prev=sum(seed)/n;out[i]=prev
        else:
            prev=alpha*v+(1-alpha)*prev;out[i]=prev
    return out

def wma(a,n):
    a=_vals(a)
    if n<1: raise ValueError("period must be positive")
    out=[None]*len(a);weights=list(range(1,n+1));den=sum(weights)
    for i in range(n-1,len(a)):
        w=a[i-n+1:i+1]
        if all(v is not None for v in w):
            out[i]=sum(x*y for x,y in zip(w,weights))/den
    return out

def rsi(a,n=14):
    a=_vals(a)
    if n<1: raise ValueError("period must be positive")
    out=[None]*len(a);g=[];l=[];ag=al=None
    for i in range(1,len(a)):
        if a[i] is None or a[i-1] is None:
            g=[];l=[];ag=al=None;continue
        d=a[i]-a[i-1];gain=max(d,0);loss=max(-d,0)
        if ag is None:
            g.append(gain);l.append(loss)
            if len(g)==n: ag=sum(g)/n;al=sum(l)/n
        else:
            ag=((n-1)*ag+gain)/n;al=((n-1)*al+loss)/n
        if ag is not None:
            out[i]=100.0 if al==0 and ag>0 else (
                50.0 if al==0 and ag==0 else 100-100/(1+ag/al))
    return out

def _wilder(a,n):
    a=_vals(a)
    if n<1: raise ValueError("period must be positive")
    out=[None]*len(a);seed=[];prev=None
    for i,v in enumerate(a):
        if v is None: seed=[];prev=None;continue
        if prev is None:
            seed.append(v)
            if len(seed)==n: prev=sum(seed)/n;out[i]=prev
        else: prev=((n-1)*prev+v)/n;out[i]=prev
    return out

def atr(high,low,close,n=14):
    h,l,c=_vals(high),_vals(low),_vals(close)
    if not(len(h)==len(l)==len(c)): raise ValueError("OHLC lengths differ")
    tr=[]
    for i in range(len(h)):
        if h[i] is None or l[i] is None: tr.append(None)
        elif i==0 or c[i-1] is None: tr.append(h[i]-l[i])
        else: tr.append(max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])))
    return _wilder(tr,n)

def macd(a,fast=12,slow=26,signal=9):
    if min(fast,slow,signal)<1 or fast>=slow:
        raise ValueError("require 0 < fast < slow and signal > 0")
    x,y=ema(a,fast),ema(a,slow)
    line=[None if i is None or j is None else i-j for i,j in zip(x,y)]
    valid=[v for v in line if v is not None]
    sv=ema(valid,signal);sig=[None]*len(line);k=0
    for i,v in enumerate(line):
        if v is not None: sig[i]=sv[k];k+=1
    hist=[None if i is None or j is None else i-j for i,j in zip(line,sig)]
    return {"macd":line,"signal":sig,"histogram":hist}

def bollinger(a,n=20,deviations=2):
    a=_vals(a)
    if n<1 or deviations<=0: raise ValueError("invalid parameters")
    mid=sma(a,n);up=[None]*len(a);low=[None]*len(a);width=[None]*len(a)
    for i in range(n-1,len(a)):
        w=a[i-n+1:i+1]
        if all(v is not None for v in w):
            m=sum(w)/n;sd=math.sqrt(sum((v-m)**2 for v in w)/n)
            up[i]=m+deviations*sd;low[i]=m-deviations*sd
            width[i]=None if m==0 else (up[i]-low[i])/abs(m)*100
    return {"middle":mid,"upper":up,"lower":low,"bandwidth":width}

def obv(close,volume):
    c,v=_vals(close),_vals(volume)
    if len(c)!=len(v): raise ValueError("length mismatch")
    out=[];total=0;prev=None
    for p,q in zip(c,v):
        if p is None or q is None: out.append(None);prev=None;continue
        if prev is not None:
            if p>prev: total+=q
            elif p<prev: total-=q
        out.append(total);prev=p
    return out

def roc(a,n=12):
    a=_vals(a)
    if n<1: raise ValueError("period must be positive")
    out=[None]*len(a)
    for i in range(n,len(a)):
        if a[i] is not None and a[i-n] not in (None,0):
            out[i]=(a[i]/a[i-n]-1)*100
    return out

def calculate(name,data,parameters=None):
    p=parameters or {};key=name.upper();close=data.get("close",[])
    if key=="SMA": return sma(close,int(p.get("period",20)))
    if key=="EMA": return ema(close,int(p.get("period",20)))
    if key=="WMA": return wma(close,int(p.get("period",20)))
    if key=="RSI": return rsi(close,int(p.get("period",14)))
    if key=="ATR": return atr(data["high"],data["low"],close,int(p.get("period",14)))
    if key=="MACD": return macd(close,int(p.get("fast",12)),int(p.get("slow",26)),int(p.get("signal",9)))
    if key in ("BOLLINGER","BBANDS"): return bollinger(close,int(p.get("period",20)),float(p.get("deviations",2)))
    if key=="OBV": return obv(close,data["volume"])
    if key=="ROC": return roc(close,int(p.get("period",12)))
    raise KeyError("unsupported indicator: "+key)

def save_result(database_path,reference_id,name,symbol,instrument_id,
                parameters,input_data,result,quality_status="valid"):
    encoded=json.dumps(input_data,sort_keys=True,ensure_ascii=False,allow_nan=False)
    digest=hashlib.sha256(encoded.encode()).hexdigest()
    with sqlite3.connect(database_path) as c:
        cur=c.execute("""INSERT INTO indicator_calculation_runs
        (instrument_id,symbol,reference_id,calculation_key,parameters_json,
         input_hash,result_json,calculated_at,quality_status)
        VALUES(?,?,?,?,?,?,?,?,?)""",
        (instrument_id,symbol,reference_id,name,
         json.dumps(parameters,sort_keys=True),digest,
         json.dumps(result,ensure_ascii=False,allow_nan=False),
         datetime.now(timezone.utc).isoformat(),quality_status))
        return cur.lastrowid
