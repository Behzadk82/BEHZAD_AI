"""Validation contracts for exchange derivative quotes and volatility surfaces."""
from math import isfinite


def _number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not isfinite(value):
        return None
    return float(value)


def validate_contract(record):
    if not isinstance(record,dict): return {'valid':False,'issues':['INVALID_RECORD']}
    required=('contract_code','underlying_code','expiry_date','strike','option_type','multiplier','source_id','observed_at')
    missing=[k for k in required if record.get(k) in (None,'')]
    if missing: return {'valid':False,'issues':['MISSING:'+','.join(missing)]}
    issues=[]
    if record['option_type'] not in ('CALL','PUT','FUTURE','FORWARD'): issues.append('INVALID_OPTION_TYPE')
    strike=_number(record['strike']); multiplier=_number(record['multiplier'])
    if strike is None or multiplier is None or strike<0 or multiplier<=0: issues.append('INVALID_STRIKE_OR_MULTIPLIER')
    return {'valid':not issues,'issues':issues}

def validate_vol_surface(points):
    if not points: return {'valid':False,'issues':['EMPTY_SURFACE']}
    issues=[]; keys=set()
    for p in points:
        if not isinstance(p,dict):
            issues.append('INVALID_POINT'); continue
        key=(p.get('expiry'),p.get('strike'))
        if key in keys: issues.append('DUPLICATE_EXPIRY_STRIKE')
        keys.add(key)
        iv=_number(p.get('implied_volatility'))
        if iv is None or iv<=0: issues.append('INVALID_IV')
        if p.get('source_id') in (None,''): issues.append('MISSING_SOURCE_ID')
    return {'valid':not issues,'issues':sorted(set(issues)),'point_count':len(points)}

def term_structure(surface):
    """Aggregate median IV by expiry; raw source points remain authoritative."""
    grouped={}
    for p in surface:
        if not isinstance(p,dict): continue
        iv=_number(p.get('implied_volatility'))
        if iv is None: continue
        grouped.setdefault(p.get('expiry'),[]).append(iv)
    result=[]
    for expiry,vals in sorted(grouped.items()):
        vals.sort(); n=len(vals); med=vals[n//2] if n%2 else (vals[n//2-1]+vals[n//2])/2
        result.append({'expiry':expiry,'median_iv':med,'quotes':n})
    return result
