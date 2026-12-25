import hashlib,json,uuid
from contextlib import closing
from datetime import datetime,timezone
from .events import normalize_event,classify_event,expectation_surprise,source_reliability,event_reaction
class EventRepository:
 def __init__(self,database): self.db=database
 def save_event(self,event):
  e=normalize_event(event)
  if not e.get('source'): raise ValueError('source is required')
  event_time = datetime.fromisoformat(e['timestamp'].replace('Z', '+00:00'))
  if event_time.tzinfo is None or event_time.utcoffset() is None:
   raise ValueError('event timestamp must include a timezone')
  e['timestamp'] = event_time.astimezone(timezone.utc).isoformat()
  payload={**e,'classification':classify_event(e['title']),'surprise':expectation_surprise(e.get('expected_value'),e.get('actual_value')),'source_reliability':source_reliability(e)}
  raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,default=str,allow_nan=False); digest=hashlib.sha256(raw.encode()).hexdigest()
  with closing(self.db.connect()) as c, c:
   c.execute('INSERT INTO market_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(event_id) DO UPDATE SET payload_json=excluded.payload_json,payload_hash=excluded.payload_hash',(e['event_id'],e['subject_key'],e['event_type'],e['timestamp'],e['title'],e['source'],e['source_quality'],e.get('expected_value'),e.get('actual_value'),raw,digest,datetime.now(timezone.utc).isoformat()))
  return {'event_id':e['event_id'],'payload_hash':digest,'classification':payload['classification']}
 def get_event(self,event_id):
  rows=self.db.execute_readonly('SELECT * FROM market_events WHERE event_id=?',(event_id,)); return rows[0] if rows else None
 def calendar(self,subject_key=None):
  return self.db.execute_readonly('SELECT * FROM market_events ORDER BY event_timestamp,event_id') if subject_key is None else self.db.execute_readonly('SELECT * FROM market_events WHERE subject_key=? ORDER BY event_timestamp,event_id',(subject_key,))
 def save_reaction(self,event_id,instrument_id,observation_ref,prior_price,event_price,measured_at):
  if not observation_ref: raise ValueError('source observation reference required')
  measured = datetime.fromisoformat(str(measured_at).replace('Z', '+00:00'))
  if measured.tzinfo is None or measured.utcoffset() is None:
   raise ValueError('measured_at must include a timezone')
  r=event_reaction(event_price,prior_price)
  measured_at = measured.astimezone(timezone.utc).isoformat()
  with closing(self.db.connect()) as c, c:
   c.execute('INSERT INTO event_reactions VALUES(?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),event_id,instrument_id,observation_ref,measured_at,float(prior_price),float(event_price),r['absolute_change'],r['return'],datetime.now(timezone.utc).isoformat()))
  return r
