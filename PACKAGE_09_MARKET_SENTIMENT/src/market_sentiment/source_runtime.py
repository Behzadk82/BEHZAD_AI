"""Bounded, auditable runtime checks for explicitly registered Stage 09 sources."""
from __future__ import annotations
import hashlib, json, os, time, uuid, urllib.error, urllib.request
from datetime import datetime, timezone
from contextlib import closing
from .connectors import parse_rss_atom
from .source_governance import assess_social_use

class SourceRuntimeError(RuntimeError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def _fetch(url, headers=None, timeout=15, max_bytes=2_000_000):
    if not isinstance(url, str) or not url.startswith('https://'):
        raise SourceRuntimeError('HTTPS_URL_REQUIRED')
    req = urllib.request.Request(url, headers={'User-Agent':'BEHZAD_AI-Stage09-SourceMonitor/1.1', **(headers or {})})
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status = int(response.status)
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise SourceRuntimeError('RESPONSE_TOO_LARGE')
            return data, status, response.headers.get('Content-Type',''), int((time.monotonic()-started)*1000)
    except urllib.error.HTTPError as exc:
        raise SourceRuntimeError(f'HTTP_{exc.code}') from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceRuntimeError('NETWORK_ERROR') from exc


def _json_records(data, source_id, source_type):
    try: obj = json.loads(data.decode('utf-8-sig'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc: raise SourceRuntimeError('INVALID_JSON') from exc
    if isinstance(obj, dict): rows = obj.get('items', obj.get('data', obj.get('results')))
    else: rows = obj
    if not isinstance(rows, list): raise SourceRuntimeError('JSON_LIST_NOT_FOUND')
    now = _now(); result=[]
    for row in rows:
        if not isinstance(row, dict): continue
        result.append({'source_id':source_id,'source_type':source_type,
          'title':str(row.get('title') or row.get('subject') or ''),
          'body':str(row.get('body') or row.get('text') or row.get('content') or row.get('description') or ''),
          'url':row.get('url') or row.get('link') or '',
          'published_at':row.get('published_at') or row.get('published') or row.get('date'),
          'external_id':row.get('id') or row.get('guid'), 'collected_at':now, 'raw':row})
    return result


class SourceRuntime:
    """Runs one bounded check per registered source; never discovers/scrapes sources."""
    def __init__(self, service, *, timeout=15, max_bytes=2_000_000):
        self.service=service; self.timeout=int(timeout); self.max_bytes=int(max_bytes)
        if not 1 <= self.timeout <= 60 or not 1024 <= self.max_bytes <= 10_000_000:
            raise ValueError('timeout or max_bytes outside safe bounds')

    def check(self, source_id, *, terms_verified=False, rights_confirmed=False,
              platform=None, consent_from_each_user=False, consent_scope_matches=False):
        with closing(self.service.db.connect()) as conn:
            row=conn.execute('SELECT * FROM market_sentiment_sources WHERE source_id=? AND enabled=1',(source_id,)).fetchone()
        if not row: raise ValueError('unknown or disabled source_id')
        source=dict(row); started=time.monotonic(); data=b''; status='NOT_CONFIGURED'; http_status=None
        latency=None; content_type=None; records=[]; error_code=None; error_message=None
        try:
            # A caller-supplied boolean is not enough: a human-reviewed rights
            # record must already exist on the source before any network request.
            if not (source.get('terms_url') and str(source.get('terms_url')).startswith('https://')
                    and source.get('access_basis') and source.get('last_rights_reviewed_at')
                    and source.get('retention_policy')):
                status='BLOCKED'; raise SourceRuntimeError('RIGHTS_METADATA_NOT_RECORDED')
            if not terms_verified:
                status='BLOCKED'; raise SourceRuntimeError('TERMS_AND_REUSE_RIGHTS_NOT_VERIFIED')
            if not source.get('url'):
                raise SourceRuntimeError('SOURCE_URL_NOT_CONFIGURED')
            headers={'Accept':'application/atom+xml, application/rss+xml, application/xml, application/json'}
            if source['source_type']=='social':
                decision=assess_social_use(platform or 'unknown_platform', rights_confirmed=rights_confirmed,
                    individual_consent=consent_from_each_user, consent_scope_matches=consent_scope_matches)
                if not decision['allowed']:
                    status='BLOCKED'; raise SourceRuntimeError(decision['status'])
                credential_env=source.get('credential_env')
                if not credential_env:
                    status='BLOCKED'; raise SourceRuntimeError('SOCIAL_CREDENTIAL_ENV_NOT_CONFIGURED')
                token=os.environ.get(credential_env)
                if not token:
                    status='BLOCKED'; raise SourceRuntimeError('SOCIAL_CREDENTIAL_MISSING')
                headers['Authorization']='Bearer '+token
            else:
                token_env=source.get('credential_env') or os.environ.get('BEHZAD_STAGE09_TOKEN_ENV')
                token=os.environ.get(token_env) if token_env else None
                if token: headers['Authorization']='Bearer '+token
            data,http_status,content_type,latency=_fetch(source['url'],headers,self.timeout,self.max_bytes)
            digest=hashlib.sha256(data).hexdigest()
            is_json=('json' in (content_type or '').lower() or data.lstrip().startswith((b'{',b'[')))
            if is_json:
                records=_json_records(data,source_id,source['source_type'])
            else:
                if source['source_type'] in ('survey','fund_flow','positioning','earnings_call'):
                    raise SourceRuntimeError('JSON_REQUIRED_FOR_TYPED_SOURCE')
                records=parse_rss_atom(data,source_id)
                for item in records: item['source_type']=source['source_type']
            status='OK'
            if source['source_type'] in ('news','social') and records:
                ingested=self.service.ingest_items(records)
                inserted=len(ingested['inserted'])
            elif source['source_type'] in ('survey','fund_flow','positioning','earnings_call') and records:
                inserted=0
                for item in records:
                    payload=item.get('raw')
                    if isinstance(payload,dict):
                        result=self.service.submit_typed_observation(kind=source['source_type'],source_id=source_id,payload=payload)
                        inserted += int(bool(result.get('persisted')))
            else: inserted=0
            return self._record(source_id,status,http_status,latency,len(data),len(records),inserted,None,None,content_type,digest)
        except SourceRuntimeError as exc:
            error_code=str(exc); error_message=str(exc); latency=latency if latency is not None else int((time.monotonic()-started)*1000)
            if status!='BLOCKED': status='NETWORK_ERROR' if error_code in ('NETWORK_ERROR','SOURCE_URL_NOT_CONFIGURED') else ('HTTP_ERROR' if error_code.startswith('HTTP_') else 'PARSE_ERROR')
            return self._record(source_id,status,http_status,latency,len(data),len(records),0,error_code,error_message,content_type,hashlib.sha256(data).hexdigest() if data else None)
        except Exception as exc:
            return self._record(source_id,'PARSE_ERROR',http_status,latency or int((time.monotonic()-started)*1000),len(data),len(records),0,'INGEST_ERROR',type(exc).__name__+': '+str(exc),content_type,hashlib.sha256(data).hexdigest() if data else None)

    def _record(self, source_id,status,http_status,latency,byte_count,seen,inserted,error_code,error_message,content_type,digest):
        result={'check_id':str(uuid.uuid4()),'source_id':source_id,'checked_at':_now(),'status':status,
          'http_status':http_status,'latency_ms':latency,'bytes_received':byte_count,'records_seen':seen,
          'records_inserted':inserted,'error_code':error_code,'error_message':error_message,
          'response_content_type':content_type,'response_hash':digest}
        with closing(self.service.db.connect()) as conn, conn:
            conn.execute('''INSERT INTO market_sentiment_source_checks
            (check_id,source_id,checked_at,status,http_status,latency_ms,bytes_received,records_seen,records_inserted,error_code,error_message,response_content_type,response_hash)
            VALUES(:check_id,:source_id,:checked_at,:status,:http_status,:latency_ms,:bytes_received,:records_seen,:records_inserted,:error_code,:error_message,:response_content_type,:response_hash)''',result)
        return result

    def history(self, source_id, limit=50):
        if not 1 <= int(limit) <= 500: raise ValueError('limit must be 1..500')
        with closing(self.service.db.connect()) as conn:
            return [dict(r) for r in conn.execute('SELECT * FROM market_sentiment_source_checks WHERE source_id=? ORDER BY checked_at DESC LIMIT ?', (source_id,int(limit))).fetchall()]

    def summary(self):
        with closing(self.service.db.connect()) as conn:
            return [dict(r) for r in conn.execute('''SELECT s.source_id,s.name,s.source_type,
              (SELECT status FROM market_sentiment_source_checks c WHERE c.source_id=s.source_id ORDER BY checked_at DESC LIMIT 1) last_status,
              (SELECT checked_at FROM market_sentiment_source_checks c WHERE c.source_id=s.source_id ORDER BY checked_at DESC LIMIT 1) last_checked_at,
              (SELECT COUNT(*) FROM market_sentiment_source_checks c WHERE c.source_id=s.source_id) check_count
              FROM market_sentiment_sources s ORDER BY s.source_type,s.name''').fetchall()]
