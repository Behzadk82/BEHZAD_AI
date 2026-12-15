from datetime import datetime, timezone
import hashlib, json

def validate_provenance(sources):
 if not isinstance(sources,list): raise TypeError('sources must be a list')
 issues=[]
 for i,s in enumerate(sources):
  for key in ('source_id','retrieved_at','data_timestamp','query_or_record_ref'):
   if s.get(key) in (None,''): issues.append(f'{i}:MISSING_{key}')
  for key in ('retrieved_at','data_timestamp'):
   if s.get(key):
    try: datetime.fromisoformat(str(s[key]).replace('Z','+00:00'))
    except Exception: issues.append(f'{i}:INVALID_{key}')
 return {'valid':not issues,'issues':issues,'source_count':len(sources)}

def canonical_hash(value):
 raw=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
 return hashlib.sha256(raw.encode()).hexdigest()
