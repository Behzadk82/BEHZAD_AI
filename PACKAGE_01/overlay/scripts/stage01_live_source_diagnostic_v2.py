#!/usr/bin/env python3
"""Read-only live diagnostics for Codal endpoints and operator-supplied RSS feeds."""
from __future__ import annotations
import json, os, socket, ssl, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

CODAL_URLS = [
    ('codal_home', 'https://www.codal.ir/'),
    ('codal_search_api', 'https://search.codal.ir/api/search/v2/q?PageNumber=1&PageSize=1'),
]
CATEGORIES = {'company_news','industry_news','economic_news','global_news'}

def project_root():
    env=os.environ.get('BEHZAD_AI_PROJECT')
    candidates=[Path(env).expanduser() if env else None, Path.cwd(), Path.home()/'storage'/'downloads'/'BEHZAD_AI', Path('/storage/emulated/0/Download/BEHZAD_AI')]
    for p in candidates:
        if p:
            p=p.resolve()
            if (p/'database').is_dir() and (p/'src').is_dir(): return p
    return Path.cwd()

def probe_url(url, timeout=45):
    req=urllib.request.Request(url, headers={'User-Agent':'BEHZAD_AI/1.0 (+read-only source diagnostic)','Accept':'application/json,text/html,application/rss+xml,application/atom+xml,*/*'}, method='GET')
    started=time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
            body=r.read(65536)
            return {'ok':200 <= getattr(r,'status',200) < 400,'http_status':getattr(r,'status',None),'final_url':r.geturl(),'content_type':r.headers.get('Content-Type'),'bytes_sampled':len(body),'elapsed_seconds':round(time.monotonic()-started,3),'error':None}
    except Exception as e:
        return {'ok':False,'elapsed_seconds':round(time.monotonic()-started,3),'error':f'{type(e).__name__}: {e}'}

def dns_probe(host):
    try:
        rows=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
        ips=sorted({x[4][0] for x in rows})
        return {'ok':bool(ips),'addresses':ips,'error':None}
    except Exception as e: return {'ok':False,'addresses':[],'error':f'{type(e).__name__}: {e}'}

def db_feeds(db_path):
    if not db_path.exists(): return {'available':False,'feeds':[],'error':'central database not found'}
    import sqlite3
    try:
        uri='file:'+urllib.parse.quote(str(db_path.resolve()))+'?mode=ro'
        con=sqlite3.connect(uri,uri=True,timeout=5)
        con.row_factory=sqlite3.Row
        cols={r['name'] for r in con.execute('PRAGMA table_info(data_sources)')}
        if not {'source_id','source_type','base_url'}.issubset(cols):
            con.close(); return {'available':False,'feeds':[],'error':'data_sources schema lacks expected columns'}
        rows=con.execute("SELECT source_id,source_type,base_url,enabled,display_name FROM data_sources WHERE source_id LIKE 'operator_rss_%' OR lower(source_type) IN ('company_news','industry_news','economic_news','global_news','rss','atom') ORDER BY source_id").fetchall()
        con.close()
        feeds=[]
        for r in rows:
            d=dict(r)
            if d.get('enabled',1): feeds.append(d)
        return {'available':True,'feeds':feeds,'error':None}
    except Exception as e: return {'available':False,'feeds':[],'error':f'{type(e).__name__}: {e}'}

def main():
    root=project_root(); report_dir=root/'reports'/'stage01_live_raw'; report_dir.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    report={'generated_at':datetime.now(timezone.utc).isoformat(),'project_root':str(root),'database_modified':False,'codal':{},'rss':{},'notes':[
        'HTTP success confirms a response only, not complete ingestion or data quality.',
        'RSS feeds are not invented or enabled automatically; only operator-configured feeds are tested.',
        'No database writes, migrations, source registration, or document ingestion are performed.'
    ]}
    for name,url in CODAL_URLS:
        host=urllib.parse.urlsplit(url).hostname
        report['codal'][name]={'dns':dns_probe(host),'http':probe_url(url,timeout=45)}
        if report['codal'][name]['http'].get('ok'): break
    db=db_feeds(root/'database'/'behzad_ai.sqlite3')
    report['rss']['database_registry']=db
    cfg=root/'config'/ 'stage01_rss_feeds.json'
    configured=[]
    if cfg.exists():
        try:
            obj=json.loads(cfg.read_text(encoding='utf-8'))
            for item in obj.get('feeds',[]) if isinstance(obj,dict) else []:
                if isinstance(item,dict) and item.get('url') and item.get('category') in CATEGORIES:
                    configured.append(item)
        except Exception as e: report['rss']['config_error']=f'{type(e).__name__}: {e}'
    # Test distinct configured URLs from both read-only registry and explicit config.
    candidates=[]
    for x in db.get('feeds',[]):
        candidates.append({'source_id':x.get('source_id'),'category':x.get('source_type'),'url':x.get('base_url')})
    for x in configured: candidates.append(x)
    seen=set(); tests=[]
    for x in candidates:
        url=str(x.get('url') or '').strip()
        if not url or url in seen: continue
        seen.add(url); tests.append({'category':x.get('category'),'source_id':x.get('source_id'),'url':url,'result':probe_url(url,timeout=30)})
    report['rss']['configured_feed_count']=len(seen)
    report['rss']['feed_tests']=tests
    report['rss']['status']='PASS' if tests and all(x['result'].get('ok') for x in tests) else ('NO_FEEDS_CONFIGURED' if not tests else 'PARTIAL_OR_FAILED')
    report['codal']['status']='PASS' if any(x.get('http',{}).get('ok') for x in report['codal'].values() if isinstance(x,dict)) else 'FAIL'
    path=root/f'BEHZAD_AI_STAGE01_LIVE_DIAGNOSTIC_V2_{stamp}.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('STAGE01_LIVE_DIAGNOSTIC_V2:', 'PASS' if report['codal']['status']=='PASS' and report['rss']['status']=='PASS' else 'PARTIAL_OR_FAILED')
    print('CODAL_STATUS:',report['codal']['status'])
    for n,x in report['codal'].items():
        if isinstance(x,dict) and 'http' in x: print(n.upper()+':', 'PASS' if x['http'].get('ok') else 'FAIL', x['http'].get('error') or x['http'].get('http_status'))
    print('RSS_STATUS:',report['rss']['status'])
    print('RSS_CONFIGURED_FEEDS:',report['rss']['configured_feed_count'])
    print('DATABASE_MODIFIED: NO')
    print('REPORT:',path)
    return 0 if report['codal']['status']=='PASS' and report['rss']['status']=='PASS' else 2
if __name__=='__main__': raise SystemExit(main())
