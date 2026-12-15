"""RSS/Atom, authorized JSON APIs and CSV/JSON structured source adapters."""
import csv,json,os,urllib.request,urllib.error,xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime,timezone
class SourceError(RuntimeError): pass
def fetch_url(url,headers=None,timeout=20,max_bytes=5000000):
 if not str(url).startswith(('https://','http://')): raise ValueError('HTTP(S) URL required')
 req=urllib.request.Request(url,headers={'User-Agent':'BEHZAD_AI-Stage09/1.0',**(headers or {})})
 try:
  with urllib.request.urlopen(req,timeout=timeout) as r:
   data=r.read(max_bytes+1)
   if len(data)>max_bytes: raise SourceError('response size limit exceeded')
   return data,r.headers.get('Content-Type','')
 except (urllib.error.URLError,TimeoutError,OSError) as e: raise SourceError('source fetch failed: '+str(e)) from e
def parse_rss_atom(data,source_id):
 try: root=ET.fromstring(data)
 except ET.ParseError as e: raise SourceError('invalid RSS/Atom XML') from e
 out=[]
 for node in root.iter():
  if node.tag.split('}')[-1].lower() not in ('item','entry'): continue
  f={}
  for c in node:
   k=c.tag.split('}')[-1].lower(); f[k]=c.attrib.get('href') if k=='link' and c.attrib.get('href') else ' '.join(''.join(c.itertext()).split())
  title=f.get('title',''); body=f.get('description') or f.get('summary') or f.get('content','')
  if title or body: out.append({'source_id':source_id,'source_type':'news','title':title,'body':body,'url':f.get('link',''),'published_at':f.get('pubdate') or f.get('published') or f.get('updated'),'external_id':f.get('guid') or f.get('id'),'collected_at':datetime.now(timezone.utc).isoformat()})
 return out
def fetch_rss(url,source_id,**kw): return parse_rss_atom(fetch_url(url,**kw)[0],source_id)
def fetch_json_feed(url,source_id,token_env=None,timeout=20):
 h={'Accept':'application/json'}
 if token_env:
  token=os.environ.get(token_env)
  if not token: raise SourceError('credential environment variable missing: '+token_env)
  h['Authorization']='Bearer '+token
 data,_=fetch_url(url,h,timeout); obj=json.loads(data.decode('utf-8')); rows=obj.get('items',obj.get('data',obj)) if isinstance(obj,dict) else obj
 if not isinstance(rows,list): raise SourceError('JSON feed must be a list or items/data list')
 return [{'source_id':source_id,'source_type':r.get('source_type','social'),'title':r.get('title',''),'body':r.get('body',r.get('text',r.get('content',''))),'url':r.get('url',''),'published_at':r.get('published_at'),'external_id':r.get('id'),'collected_at':datetime.now(timezone.utc).isoformat(),'raw':r} for r in rows if isinstance(r,dict)]
def read_structured_file(path,source_id,source_type):
 p=Path(path)
 if p.suffix.lower()=='.json':
  d=json.loads(p.read_text(encoding='utf-8-sig')); rows=d if isinstance(d,list) else d.get('items',d.get('data',[]))
 elif p.suffix.lower()=='.csv':
  with p.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
 else: raise ValueError('CSV/JSON only')
 if not isinstance(rows,list): raise ValueError('expected list')
 return [{'source_id':source_id,'source_type':source_type,'title':r.get('title',''),'body':r.get('body',r.get('text',r.get('content',''))),'url':r.get('url',''),'published_at':r.get('published_at'),'external_id':r.get('id'),'collected_at':datetime.now(timezone.utc).isoformat(),'raw':r} for r in rows if isinstance(r,dict)]
