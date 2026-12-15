"""Validation contracts for exchange derivative quotes and volatility surfaces."""

def validate_contract(record):
    required=('contract_code','underlying_code','expiry_date','strike','option_type','multiplier','source_id','observed_at')
    missing=[k for k in required if record.get(k) in (None,'')]
    if missing: return {'valid':False,'issues':['MISSING:'+','.join(missing)]}
    issues=[]
    if record['option_type'] not in ('CALL','PUT','FUTURE','FORWARD'): issues.append('INVALID_OPTION_TYPE')
    if float(record['strike'])<0 or float(record['multiplier'])<=0: issues.append('INVALID_STRIKE_OR_MULTIPLIER')
    return {'valid':not issues,'issues':issues}

def validate_vol_surface(points):
    if not points: return {'valid':False,'issues':['EMPTY_SURFACE']}
    issues=[]; keys=set()
    for p in points:
        key=(p.get('expiry'),p.get('strike'))
        if key in keys: issues.append('DUPLICATE_EXPIRY_STRIKE')
        keys.add(key)
        if p.get('implied_volatility') is None or p['implied_volatility']<=0: issues.append('INVALID_IV')
        if p.get('source_id') in (None,''): issues.append('MISSING_SOURCE_ID')
    return {'valid':not issues,'issues':sorted(set(issues)),'point_count':len(points)}

def term_structure(surface):
    """Aggregate median IV by expiry; raw source points remain authoritative."""
    grouped={}
    for p in surface:
        if p.get('implied_volatility') is not None: grouped.setdefault(p['expiry'],[]).append(float(p['implied_volatility']))
    result=[]
    for expiry,vals in sorted(grouped.items()):
        vals.sort(); n=len(vals); med=vals[n//2] if n%2 else (vals[n//2-1]+vals[n//2])/2
        result.append({'expiry':expiry,'median_iv':med,'quotes':n})
    return result
