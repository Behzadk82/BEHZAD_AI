#!/usr/bin/env python3
"""Read-only Termux network diagnostics with DNS-over-HTTPS fallback."""
from __future__ import annotations
import http.client, json, os, socket, ssl, time, urllib.parse
from datetime import datetime, timezone
from pathlib import Path

HOSTS = [('codal_home','www.codal.ir','/'), ('codal_search_api','search.codal.ir','/api/search/v2/q?PageNumber=1&PageSize=1')]
DOH_IPS = [('1.1.1.1','cloudflare-dns.com'), ('8.8.8.8','dns.google')]

class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, ip, timeout=15):
        super().__init__(host, timeout=timeout, context=ssl.create_default_context())
        self.ip = ip
    def connect(self):
        raw = socket.create_connection((self.ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)

def root_dir():
    env=os.environ.get('BEHZAD_AI_PROJECT')
    candidates=[Path(env).expanduser() if env else None,Path.cwd(),Path.home()/'storage'/'downloads'/'BEHZAD_AI',Path('/storage/emulated/0/Download/BEHZAD_AI')]
    for p in candidates:
        if p:
            p=p.resolve()
            if (p/'database').is_dir() and (p/'src').is_dir(): return p
    return Path.cwd()

def system_dns(host):
    try:
        ips=sorted({x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})
        return {'ok':bool(ips),'ips':ips,'error':None}
    except Exception as e: return {'ok':False,'ips':[],'error':f'{type(e).__name__}: {e}'}

def doh_query(name, server_ip, tls_name):
    conn=PinnedHTTPSConnection(tls_name,server_ip,timeout=12)
    try:
        path='/dns-query?'+urllib.parse.urlencode({'name':name,'type':'A'})
        conn.request('GET',path,headers={'Host':tls_name,'Accept':'application/dns-json','User-Agent':'BEHZAD_AI/1.0'})
        res=conn.getresponse(); body=res.read(32768)
        if res.status != 200: return {'ok':False,'error':f'DoH HTTP {res.status}'}
        obj=json.loads(body.decode('utf-8','replace'))
        ips=[x.get('data') for x in obj.get('Answer',[]) if x.get('type')==1 and x.get('data')]
        return {'ok':bool(ips),'ips':ips,'status':obj.get('Status'),'error':None if ips else 'No A records returned'}
    except Exception as e: return {'ok':False,'ips':[],'error':f'{type(e).__name__}: {e}'}
    finally: conn.close()

def resolve(host):
    primary=system_dns(host)
    if primary['ok']: return {'method':'system_dns','system':primary,'doh':[],'ips':primary['ips']}
    checks=[]; ips=[]
    for ip,tls_name in DOH_IPS:
        result=doh_query(host,ip,tls_name); checks.append({'resolver':tls_name,'result':result})
        if result['ok']:
            ips=result['ips']; break
    return {'method':'doh_fallback' if ips else 'unresolved','system':primary,'doh':checks,'ips':ips}

def probe(host,path,ip=None):
    start=time.monotonic(); conn=None
    try:
        conn=(PinnedHTTPSConnection(host,ip,timeout=20) if ip else http.client.HTTPSConnection(host,timeout=20,context=ssl.create_default_context()))
        conn.request('GET',path,headers={'User-Agent':'BEHZAD_AI/1.0 read-only diagnostic','Accept':'application/json,text/html,*/*'})
        r=conn.getresponse(); sample=r.read(4096)
        return {'ok':200<=r.status<400,'http_status':r.status,'content_type':r.getheader('Content-Type'),'bytes_sampled':len(sample),'elapsed_seconds':round(time.monotonic()-start,3),'error':None}
    except Exception as e: return {'ok':False,'elapsed_seconds':round(time.monotonic()-start,3),'error':f'{type(e).__name__}: {e}'}
    finally:
        if conn:
            try: conn.close()
            except Exception: pass

def main():
    root=root_dir(); stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    report={'generated_at':datetime.now(timezone.utc).isoformat(),'project_root':str(root),'database_modified':False,'proxy_environment':{k:bool(v) for k,v in os.environ.items() if k.lower() in ('http_proxy','https_proxy','all_proxy')},'hosts':{},'rss':{'status':'NOT_CONFIGURED','configured_feed_count':0},'interpretation':[]}
    for label,host,path in HOSTS:
        dns=resolve(host); result={'host':host,'dns':dns,'http_system':None,'http_doh':None}
        if dns['system']['ok']: result['http_system']=probe(host,path)
        elif dns['ips']: result['http_doh']=probe(host,path,dns['ips'][0])
        report['hosts'][label]=result
    cfg=root/'config'/'stage01_rss_feeds.json'
    feeds=[]
    if cfg.exists():
        try:
            data=json.loads(cfg.read_text(encoding='utf-8')); feeds=data.get('feeds',[]) if isinstance(data,dict) else []
        except Exception as e: report['rss']['config_error']=f'{type(e).__name__}: {e}'
    valid=[x for x in feeds if isinstance(x,dict) and str(x.get('url','')).startswith(('http://','https://')) and x.get('category') in {'company_news','industry_news','economic_news','global_news'}]
    report['rss']['configured_feed_count']=len(valid)
    report['rss']['status']='CONFIGURED_NOT_TESTED' if valid else 'NO_FEEDS_CONFIGURED'
    if all(not x['dns']['system']['ok'] and not x['dns']['ips'] for x in report['hosts'].values()):
        report['interpretation'].append('System DNS and both DNS-over-HTTPS fallbacks failed; likely device/network DNS or outbound HTTPS restriction. This cannot be repaired safely by project code.')
    elif any(x.get('http_doh') and x['http_doh'].get('ok') for x in report['hosts'].values()):
        report['interpretation'].append('At least one Codal host was reachable through DNS-over-HTTPS fallback; system DNS is impaired. Configure device DNS/network before production ingestion.')
    elif any(x['dns']['ips'] for x in report['hosts'].values()):
        report['interpretation'].append('DNS resolution succeeded for at least one host, but HTTP/TLS reachability failed; investigate network filtering, server availability, or TLS interception.')
    else: report['interpretation'].append('Codal endpoints remain unreachable. No endpoint or data source has been declared operational.')
    out=root/f'BEHZAD_AI_STAGE01_NETWORK_RECOVERY_{stamp}.json'; out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('STAGE01_NETWORK_RECOVERY_DIAGNOSTIC:', 'PASS' if any((x.get('http_system') or {}).get('ok') or (x.get('http_doh') or {}).get('ok') for x in report['hosts'].values()) else 'NETWORK_UNAVAILABLE')
    for label,x in report['hosts'].items():
        print(label.upper()+'_SYSTEM_DNS:', 'PASS' if x['dns']['system']['ok'] else 'FAIL')
        print(label.upper()+'_DOH_FALLBACK:', 'PASS' if x['dns']['ips'] and x['dns']['method']=='doh_fallback' else ('NOT_NEEDED' if x['dns']['method']=='system_dns' else 'FAIL'))
        h=x.get('http_system') or x.get('http_doh')
        print(label.upper()+'_HTTP:', 'PASS' if h and h.get('ok') else 'FAIL', (h or {}).get('error') or (h or {}).get('http_status'))
    print('RSS_STATUS:',report['rss']['status']); print('RSS_CONFIGURED_FEEDS:',report['rss']['configured_feed_count'])
    print('DATABASE_MODIFIED: NO'); print('REPORT:',out)
    return 0 if any((x.get('http_system') or {}).get('ok') or (x.get('http_doh') or {}).get('ok') for x in report['hosts'].values()) else 2
if __name__=='__main__': raise SystemExit(main())
