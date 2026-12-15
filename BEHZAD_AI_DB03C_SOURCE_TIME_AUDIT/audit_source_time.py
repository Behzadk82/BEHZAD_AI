#!/usr/bin/env python3
"""Read-only inspection of raw TSETMC market-watch time fields and unresolved DB-03 rejects."""
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--db',required=True)
 ap.add_argument('--sample-size',type=int,default=12)
 ap.add_argument('--out-dir',default='PROJECT_CONTROL/DB_AUDITS')
 a=ap.parse_args(); db=Path(a.db).resolve()
 if not db.is_file(): print(json.dumps({'status':'FAILED','error':'database_not_found'})); return 2
 before=digest(db); con=sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True); con.row_factory=sqlite3.Row; con.execute('PRAGMA query_only=ON')
 try:
  tables={r[0] for r in con.execute("select name from sqlite_master where type='table'")}
  required={'market_data_records','market_data_batches','market_data_quality_issues','instruments'}
  if not required<=tables: result={'status':'FAILED','missing_tables':sorted(required-tables)}
  else:
   rc={r[1] for r in con.execute('pragma table_info(market_data_records)')}
   qc={r[1] for r in con.execute('pragma table_info(market_data_quality_issues)')}
   bc={r[1] for r in con.execute('pragma table_info(market_data_batches)')}
   select=[x for x in ('record_id','batch_id','instrument_id','symbol','dataset_type','observation_time','received_at','raw_json','normalized_json','source_record_id') if x in rc]
   rows=[dict(r) for r in con.execute('select '+','.join('"'+x+'"' for x in select)+' from market_data_records where dataset_type=? order by record_id limit 5000',('market_watch',))]
   raw_keys=Counter(); norm_keys=Counter(); candidates=Counter(); samples=[]; malformed=0
   time_names={'dEven','hEven','date','time','timestamp','datetime','tradeDate','tradeTime','observation_time','lastUpdate','last_update','updateTime','update_time','t','DEven','HEven'}
   for r in rows:
    try: raw=json.loads(r.get('raw_json') or '{}')
    except Exception: raw={}; malformed+=1
    try: norm=json.loads(r.get('normalized_json') or '{}')
    except Exception: norm={}; malformed+=1
    if isinstance(raw,dict):
     for k,v in raw.items():
      raw_keys[k]+=1
      if k in time_names or any(s in k.lower() for s in ('time','date','even','stamp')):
       candidates[k]+=1
    if isinstance(norm,dict):
     for k in norm: norm_keys[k]+=1
    if len(samples)<a.sample_size:
     samples.append({'record_id':r.get('record_id'),'batch_id':r.get('batch_id'),'instrument_id':r.get('instrument_id'),'symbol':r.get('symbol'),'observation_time':r.get('observation_time'),'raw_time_candidates':{k:v for k,v in raw.items() if isinstance(raw,dict) and (k in time_names or any(s in k.lower() for s in ('time','date','even','stamp')))},'normalized_time_candidates':{k:v for k,v in norm.items() if isinstance(norm,dict) and (k in time_names or any(s in k.lower() for s in ('time','date','even','stamp')))}})
   issues=[]
   if {'issue_code','severity'}<=qc:
    issues=[dict(r) for r in con.execute("select issue_code,severity,count(*) issue_count from market_data_quality_issues group by issue_code,severity order by severity,issue_code")]
   rejected=[]
   if {'issue_code','instrument_id'}<=qc:
    cols=['issue_id','batch_id','instrument_id','issue_code','severity','details_json']
    cols=[x for x in cols if x in qc]
    q='select '+','.join('"'+x+'"' for x in cols)+' from market_data_quality_issues where issue_code=? order by issue_id'
    rejected=[dict(r) for r in con.execute(q,('INSTRUMENT_NOT_REGISTERED',))]
   batches=[]
   if 'batch_id' in bc:
    for r in con.execute('select * from market_data_batches order by batch_id'):
     d=dict(r); batches.append({k:d[k] for k in ('batch_id','dataset_type','record_count','inserted_count','duplicate_count','rejected_count','status') if k in d})
   result={'status':'PASS_READ_ONLY_DIAGNOSTIC','records_inspected':len(rows),'malformed_json_rows':malformed,'raw_json_key_frequency':dict(raw_keys.most_common()),'normalized_json_key_frequency':dict(norm_keys.most_common()),'time_related_raw_keys':dict(candidates.most_common()),'quality_issue_groups':issues,'unregistered_rejection_issue_rows':rejected,'batches':batches,'sample_records':samples,'interpretation':'No timestamp format or timezone is inferred. Use observed source field names and values to design a verified canonicalization rule.'}
 finally: con.close()
 after=digest(db); result.update({'database_sha256_before':before,'database_sha256_after':after,'database_file_unchanged':before==after,'read_only':True,'network_requests':0,'schema_changes':False,'database_changes':0})
 out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True); stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'); target=out/f'DB03C_SOURCE_TIME_AUDIT_{stamp}.json'; target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); result['json_report']=str(target); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0 if result.get('database_file_unchanged') else 1
if __name__=='__main__': sys.exit(main())
