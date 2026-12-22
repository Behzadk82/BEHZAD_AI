#!/usr/bin/env python3
"""Read-only live connectivity and raw-schema diagnostic for BEHZAD_AI stage 01."""
from __future__ import annotations
import json, os, sqlite3, sys, time, hashlib
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET

UA='BEHZAD_AI/1.0 (read-only stage01 source diagnostic)'
MAX_BYTES=3*1024*1024

def project_root():
    env=os.environ.get('BEHZAD_AI_PROJECT')
    if env:
        p=Path(env).expanduser().resolve()
        if (p/'database').is_dir(): return p
    for p in (Path.cwd(), *Path.cwd().parents):
        if (p/'database').is_dir() and (p/'src').is_dir(): return p
    p=Path.home()/'storage'/'downloads'/'BEHZAD_AI'
    if (p/'database').is_dir(): return p
    raise RuntimeError('BEHZAD_AI project root not found; set BEHZAD_AI_PROJECT')

def http_get(url, params=None, accept='application/json,text/plain,*/*', timeout=25):
    if params:
        url += ('&' if '?' in url else '?') + urlencode(params, doseq=True)
    req=Request(url, headers={'User-Agent':UA,'Accept':accept}, method='GET')
    started=time.monotonic()
    with urlopen(req, timeout=timeout) as r:
        status=getattr(r,'status',200); final=r.geturl(); headers=dict(r.headers.items())
        body=r.read(MAX_BYTES+1)
    if len(body)>MAX_BYTES: raise ValueError('response_exceeds_3MiB_limit')
    elapsed_ms=round((time.monotonic()-started)*1000,1)
    return {'status':status,'url':final,'headers':headers,'body':body,'elapsed_ms':elapsed_ms}

def parse_json(body):
    return json.loads(body.decode('utf-8-sig'))

def summarize_shape(obj):
    out={'root_type':type(obj).__name__,'root_keys':[],'list_candidates':[],'first_record_keys':[],'record_count':None}
    candidates=[]
    if isinstance(obj,dict):
        out['root_keys']=list(obj.keys())[:120]
        for k,v in obj.items():
            if isinstance(v,list): candidates.append((k,v))
    elif isinstance(obj,list): candidates=[('$root',obj)]
    out['list_candidates']=[{'key':k,'count':len(v)} for k,v in candidates]
    nonempty=next(((k,v) for k,v in candidates if v),None)
    if nonempty:
        out['selected_list_key']=nonempty[0]; out['record_count']=len(nonempty[1])
        first=nonempty[1][0]
        if isinstance(first,dict): out['first_record_keys']=list(first.keys())[:160]
        out['first_record_sample']=first if isinstance(first,(dict,list,str,int,float,bool)) else str(first)
    elif isinstance(obj,list): out['record_count']=len(obj)
    return out

def read_rss_sources(dbpath):
    if not dbpath.exists(): return []
    try:
        uri='file:'+str(dbpath.resolve())+'?mode=ro'
        c=sqlite3.connect(uri,uri=True,timeout=5)
        rows=c.execute("SELECT source_id,base_url FROM data_sources WHERE source_id LIKE 'operator_rss_%' AND enabled=1 AND base_url IS NOT NULL AND base_url<>'' ORDER BY source_id").fetchall()
        c.close(); return rows
    except Exception as e: return [{'source_id':'DATABASE_READ_ERROR','base_url':str(e)}]

def check_rss(url):
    parsed=urlsplit(str(url))
    if parsed.scheme not in ('http','https') or not parsed.hostname: raise ValueError('invalid_feed_url')
    r=http_get(str(url),accept='application/rss+xml,application/atom+xml,application/xml,text/xml,*/*')
    root=ET.fromstring(r['body'])
    entries=[]
    for node in root.iter():
        if node.tag.split('}')[-1].lower() in ('item','entry'):
            vals={}
            for ch in list(node):
                k=ch.tag.split('}')[-1].lower()
                if k in ('title','pubdate','published','updated','link','description','summary'):
                    vals[k]=(ch.text or '').strip()[:300]
                    if k=='link' and not vals[k]: vals[k]=ch.attrib.get('href','')[:500]
            entries.append(vals)
    return {'status':'PASS','http_status':r['status'],'elapsed_ms':r['elapsed_ms'],'content_bytes':len(r['body']),'entry_count':len(entries),'sample_entries':entries[:2]}

def main():
    root=project_root(); db=root/'database'/'behzad_ai.sqlite3'
    report={'diagnostic':'BEHZAD_AI_STAGE01_LIVE_SOURCE_DIAGNOSTIC','generated_at':datetime.now(timezone.utc).isoformat(),'project_root':str(root),'database_modified':False,'checks':{}}
    raw_dir=root/'reports'/'stage01_live_raw'; raw_dir.mkdir(parents=True,exist_ok=True)
    # TSETMC raw market-watch: deliberately bypasses provider unwrapping to capture actual envelope keys.
    turl='https://cdn.tsetmc.com/api/ClosingPrice/GetMarketWatch'
    tparams={'market':0,'paperTypes[]':[1,2,3,4,5,6,7,8,9],'withBestLimits':'false','hEven':0,'RefID':0}
    try:
        r=http_get(turl,tparams); obj=parse_json(r['body']); shape=summarize_shape(obj)
        raw_path=raw_dir/'tsetmc_market_watch_raw.json'; raw_path.write_bytes(r['body'])
        report['checks']['tsetmc_market_watch']={'status':'PASS','http_status':r['status'],'elapsed_ms':r['elapsed_ms'],'content_bytes':len(r['body']),'sha256':hashlib.sha256(r['body']).hexdigest(),'raw_file':str(raw_path),'shape':shape,'candidate_identity_keys':{'instrument_id':['insCode','inscode','instrumentId','instrumentID','insID','id'],'symbol':['lVal18AFC','symbol','ticker','Symbol','shortName'],'company_name':['lVal30','name','companyName','longName']}}
    except Exception as e: report['checks']['tsetmc_market_watch']={'status':'FAIL','error':type(e).__name__+': '+str(e)}
    # Codal search: one-row request; raw response is saved for exact schema inspection.
    curl='https://search.codal.ir/api/search/v2/q'; cparams={'PageNumber':1,'PageSize':1,'LetterType':-1,'Category':0}
    try:
        r=http_get(curl,cparams); obj=parse_json(r['body']); shape=summarize_shape(obj)
        raw_path=raw_dir/'codal_search_raw.json'; raw_path.write_bytes(r['body'])
        report['checks']['codal_search']={'status':'PASS','http_status':r['status'],'elapsed_ms':r['elapsed_ms'],'content_bytes':len(r['body']),'sha256':hashlib.sha256(r['body']).hexdigest(),'raw_file':str(raw_path),'shape':shape}
    except Exception as e: report['checks']['codal_search']={'status':'FAIL','error':type(e).__name__+': '+str(e)}
    feeds=read_rss_sources(db)
    report['checks']['rss_feeds']={'configured_count':len(feeds),'feeds':[]}
    for sid,url in feeds:
        if sid=='DATABASE_READ_ERROR':
            report['checks']['rss_feeds']['feeds'].append({'source_id':sid,'status':'FAIL','error':url}); continue
        try: result=check_rss(url)
        except Exception as e: result={'status':'FAIL','error':type(e).__name__+': '+str(e)}
        report['checks']['rss_feeds']['feeds'].append({'source_id':sid,**result})
    statuses=[report['checks'].get(k,{}).get('status') for k in ('tsetmc_market_watch','codal_search')]
    report['overall']='PASS' if statuses==['PASS','PASS'] and all(x.get('status')=='PASS' for x in report['checks']['rss_feeds']['feeds']) and feeds else 'PARTIAL_OR_FAILED'
    ts=datetime.now().strftime('%Y%m%d_%H%M%S')
    out=Path.home()/'storage'/'downloads'/f'BEHZAD_AI_STAGE01_LIVE_DIAGNOSTIC_{ts}.json'
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print('STAGE01_LIVE_DIAGNOSTIC:',report['overall'])
    for k,v in report['checks'].items():
        if k=='rss_feeds':
            print('RSS_CONFIGURED_FEEDS:',v['configured_count'])
            for f in v['feeds']: print('RSS',f.get('source_id'),f.get('status'),f.get('error',''))
        else: print(k.upper()+':',v.get('status'),v.get('error',''))
    print('DATABASE_MODIFIED: NO')
    print('RAW_RESPONSES:',raw_dir)
    print('REPORT:',out)
    print('NOTE: PASS proves HTTP response only; it does not prove complete ingestion, identity matching, or data quality.')
    return 0 if all(report['checks'].get(k,{}).get('status')=='PASS' for k in ('tsetmc_market_watch','codal_search')) else 2

if __name__=='__main__':
    try: sys.exit(main())
    except Exception as e: print('DIAGNOSTIC_ERROR:',type(e).__name__,str(e)); sys.exit(2)
