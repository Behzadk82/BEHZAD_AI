"""Stage 09 typed-observation quality gates and source coverage diagnostics."""
from __future__ import annotations
from datetime import datetime, date, timezone
import math

_REQUIRED = {
    'survey': ('survey_name','observed_at','sample_size','population','results','questionnaire','field_start','field_end','methodology','weighting'),
    'fund_flow': ('fund_id','observed_at','inflow','outflow','currency','unit','data_basis'),
    'positioning': ('instrument_id','observed_at','positions','methodology','participant_definition','coverage'),
    'earnings_call': ('company_id','call_date','transcript','transcript_version','rights_confirmed'),
}


def _date_ok(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        if len(value) == 10:
            date.fromisoformat(value)
        else:
            datetime.fromisoformat(value.replace('Z', '+00:00'))
        return True
    except (TypeError, ValueError):
        return False


def _finite_nonnegative(value):
    try:
        n = float(value)
        return math.isfinite(n) and n >= 0
    except (TypeError, ValueError):
        return False


def assess_observation(kind: str, payload: dict) -> dict:
    """Return a conservative, explainable readiness decision; never fabricate missing fields."""
    if kind not in _REQUIRED:
        return {'status':'UNSUPPORTED_TYPE','accepted':False,'missing_fields':[],'errors':['unsupported observation type']}
    if not isinstance(payload, dict):
        return {'status':'REJECTED','accepted':False,'missing_fields':list(_REQUIRED[kind]),'errors':['payload must be an object']}
    missing = [k for k in _REQUIRED[kind] if k not in payload or payload[k] is None or payload[k] == '' ]
    errors=[]
    date_fields = {'survey':('observed_at','field_start','field_end'), 'fund_flow':('observed_at',),
                   'positioning':('observed_at',), 'earnings_call':('call_date',)}[kind]
    for key in date_fields:
        if key in payload and payload[key] not in (None,'') and not _date_ok(payload[key]):
            errors.append(f'{key}: invalid ISO date/time')
    if kind == 'survey':
        try:
            if int(payload.get('sample_size',0)) <= 0: errors.append('sample_size must be positive')
        except (TypeError,ValueError): errors.append('sample_size must be an integer')
        if 'results' in payload and not isinstance(payload['results'],dict): errors.append('results must be an object')
        if _date_ok(payload.get('field_start','')) and _date_ok(payload.get('field_end','')):
            if str(payload['field_start']) > str(payload['field_end']): errors.append('field_start must not follow field_end')
    elif kind == 'fund_flow':
        for key in ('inflow','outflow'):
            if key in payload and not _finite_nonnegative(payload[key]): errors.append(f'{key} must be finite and non-negative')
        if payload.get('data_basis') not in ('cash_subscription_redemption','reported_cash_flow','unit_change','nav_estimate'):
            errors.append('data_basis must identify the measurement basis')
    elif kind == 'positioning':
        if 'coverage' in payload and (not _finite_nonnegative(payload['coverage']) or float(payload['coverage']) > 1): errors.append('coverage must be between 0 and 1')
        if isinstance(payload.get('positions'),dict) and not payload['positions']: errors.append('positions must not be empty')
    elif kind == 'earnings_call':
        if payload.get('rights_confirmed') is not True: errors.append('transcript reuse rights are not confirmed')
        if 'transcript' in payload and (not isinstance(payload['transcript'],str) or not payload['transcript'].strip()): errors.append('transcript must be non-empty text')
    if errors:
        status='REJECTED' if any('must ' in e or 'invalid ISO' in e or 'not confirmed' in e or 'must be' in e for e in errors) else 'AWAITING_METHODOLOGY'
        return {'status':status,'accepted':False,'missing_fields':missing,'errors':errors}
    if missing:
        return {'status':'AWAITING_METHODOLOGY','accepted':False,'missing_fields':missing,'errors':[]}
    return {'status':'READY_FOR_SOURCE_VALIDATION','accepted':True,'missing_fields':[],'errors':[]}


def source_coverage_snapshot(db, *, stale_after_days=7):
    """Summarize registered sources, latest technical check and stored observations."""
    if not 1 <= int(stale_after_days) <= 365:
        raise ValueError('stale_after_days must be 1..365')
    now=datetime.now(timezone.utc)
    with db.connect() as conn:
        rows=conn.execute('''SELECT s.source_id,s.name,s.source_type,s.enabled,
          s.terms_url,s.access_basis,s.last_rights_reviewed_at,s.retention_policy,
          (SELECT status FROM market_sentiment_source_checks c WHERE c.source_id=s.source_id ORDER BY checked_at DESC LIMIT 1) last_check_status,
          (SELECT checked_at FROM market_sentiment_source_checks c WHERE c.source_id=s.source_id ORDER BY checked_at DESC LIMIT 1) last_checked_at,
          (SELECT COUNT(*) FROM market_sentiment_items i WHERE i.source_id=s.source_id) item_count,
          (SELECT COUNT(*) FROM market_sentiment_observations o WHERE o.source_id=s.source_id) observation_count
          FROM market_sentiment_sources s ORDER BY s.source_type,s.name''').fetchall()
    result=[]
    for row in rows:
        item=dict(row); checked=item.get('last_checked_at'); age=None
        if checked:
            try:
                dt=datetime.fromisoformat(checked.replace('Z','+00:00'))
                if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
                age=max(0.0,(now-dt.astimezone(timezone.utc)).total_seconds()/86400)
            except ValueError: pass
        rights_complete=bool(item.get('terms_url') and item.get('access_basis') and item.get('last_rights_reviewed_at') and item.get('retention_policy'))
        item['rights_review_complete']=rights_complete
        if not item['enabled']: readiness='DISABLED'
        elif not rights_complete: readiness='AWAITING_RIGHTS_REVIEW'
        elif not checked: readiness='NOT_CHECKED'
        elif item['last_check_status']!='OK': readiness='DEGRADED'
        elif age is None or age > stale_after_days: readiness='STALE'
        else: readiness='TECHNICALLY_REACHABLE'
        item.update({'last_check_age_days':age,'readiness':readiness})
        result.append(item)
    return {'generated_at':now.isoformat(),'stale_after_days':int(stale_after_days),'sources':result,
            'source_count':len(result),'technically_reachable':sum(x['readiness']=='TECHNICALLY_REACHABLE' for x in result),
            'awaiting_check':sum(x['readiness']=='NOT_CHECKED' for x in result),
            'awaiting_rights_review':sum(x['readiness']=='AWAITING_RIGHTS_REVIEW' for x in result)}
