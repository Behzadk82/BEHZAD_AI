"""Stage 09 persistence through the project's single SQLite gateway."""
import hashlib,json,uuid
from datetime import datetime,timezone
from contextlib import closing
from src.core.database import Database
from src.core.config import load_settings
from .engine import analyze_text,financial_entities,deduplicate_items,fingerprint,source_credibility
from .quality import assess_observation
class MarketSentimentService:
 def __init__(self,db=None):
  self.settings=load_settings(); self.db=db or Database(self.settings.database_path,self.settings.busy_timeout_ms)
 def initialize(self): return self.db.initialize(self.settings.project_root/'database'/'schema')
 def register_source(self,*,name,source_type,url=None,owner=None,primary_source=False,ownership_verified=False,historical_accuracy=None,transparency=None,correction_policy=False,limitations=None,enabled=True):
  allowed={'news','social','survey','fund_flow','positioning','earnings_call'}
  if source_type not in allowed or not name.strip(): raise ValueError('valid source name/type required')
  cred=source_credibility(primary_source,ownership_verified,historical_accuracy,transparency,correction_policy)
  sid=str(uuid.uuid4())
  with closing(self.db.connect()) as c, c: c.execute('INSERT INTO market_sentiment_sources(source_id,name,source_type,url,owner,credibility_score,credibility_json,enabled,limitations_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(sid,name,source_type,url,owner,cred['score'],json.dumps(cred,ensure_ascii=False),int(enabled),json.dumps(list(limitations or []),ensure_ascii=False),datetime.now(timezone.utc).isoformat()))
  return sid
 def update_source_rights(self, *, source_id, terms_url, access_basis, credential_env=None, retention_policy=None, reviewed_at=None):
  """Record a human-reviewed legal/access basis; this method does not certify legality."""
  if not terms_url or not str(terms_url).startswith('https://') or not access_basis or len(str(access_basis).strip()) < 20:
   raise ValueError('HTTPS terms_url and a substantive documented access_basis (>=20 chars) are required')
  if not retention_policy or len(str(retention_policy).strip()) < 8:
   raise ValueError('a documented retention_policy is required')
  reviewed_at=reviewed_at or datetime.now(timezone.utc).isoformat()
  try:
   parsed=datetime.fromisoformat(str(reviewed_at).replace('Z','+00:00'))
   if parsed.tzinfo is None: parsed=parsed.replace(tzinfo=timezone.utc)
   if parsed > datetime.now(timezone.utc): raise ValueError('reviewed_at cannot be in the future')
  except (TypeError,ValueError) as exc:
   raise ValueError('reviewed_at must be a valid ISO date/time not in the future') from exc
  with closing(self.db.connect()) as c, c:
   cur=c.execute('UPDATE market_sentiment_sources SET terms_url=?,access_basis=?,credential_env=?,retention_policy=?,last_rights_reviewed_at=? WHERE source_id=?',(terms_url,access_basis,credential_env,retention_policy,reviewed_at,source_id))
   if cur.rowcount != 1: raise ValueError('unknown source_id')
  return {'source_id':source_id,'rights_metadata_recorded':True,'reviewed_at':reviewed_at,'legal_acceptance':'REQUIRES_HUMAN_REVIEW'}
 def ingest_items(self,items):
  dedup=deduplicate_items(items); inserted=[]; ignored=[]
  with closing(self.db.connect()) as c, c:
   for item in dedup['items']:
    sid=item.get('source_id'); src=c.execute('SELECT source_type,credibility_score FROM market_sentiment_sources WHERE source_id=? AND enabled=1',(sid,)).fetchone()
    if not src: raise ValueError('unknown/disabled source_id')
    if item.get('source_type') and item['source_type']!=src['source_type']: raise ValueError('source_type mismatch')
    title=str(item.get('title','')); body=str(item.get('body',''))
    if not title and not body: continue
    fp=item.get('fingerprint') or fingerprint(item); text=title+'\n'+body; sent=analyze_text(text); ents=financial_entities(text); iid=str(uuid.uuid4()); now=datetime.now(timezone.utc).isoformat()
    cur=c.execute('INSERT OR IGNORE INTO market_sentiment_items VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(iid,sid,src['source_type'],item.get('external_id'),title,body,item.get('url'),item.get('published_at'),item.get('collected_at') or now,fp,json.dumps(item.get('raw',item),ensure_ascii=False,default=str),src['credibility_score'],now))
    if cur.rowcount==0: ignored.append(fp); continue
    c.execute('INSERT INTO market_sentiment_observations(observation_id,item_id,sentiment_score,sentiment_label,confidence,method,evidence_json,created_at) VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),iid,sent['sentiment_score'],sent['sentiment_label'],sent['confidence'],sent['method'],json.dumps(sent['evidence'],ensure_ascii=False),now))
    for e in ents: c.execute('INSERT INTO market_sentiment_entities VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),iid,e['entity_type'],e['text'],e['canonical'],e['start'],e['end'],now))
    inserted.append({'item_id':iid,'sentiment':sent,'entities':ents})
  return {'inserted':inserted,'ignored_duplicate_hashes':ignored,'near_duplicates_removed':len(dedup['duplicates'])}
 def submit_typed_observation(self, *, kind, source_id, payload):
  """Validate provenance/methodology before persisting survey/flow/positioning/transcript data."""
  if not isinstance(payload,dict): raise ValueError('payload must be an object')
  with closing(self.db.connect()) as c:
   row=c.execute('SELECT source_type FROM market_sentiment_sources WHERE source_id=? AND enabled=1',(source_id,)).fetchone()
  if not row or row['source_type']!=kind: raise ValueError('unknown source or source type mismatch')
  assessment=assess_observation(kind,payload)
  raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str,allow_nan=False)
  digest=hashlib.sha256(raw.encode()).hexdigest(); now=datetime.now(timezone.utc).isoformat()
  with closing(self.db.connect()) as c, c:
   c.execute('INSERT INTO market_sentiment_quality_assessments (assessment_id,source_id,observation_type,assessed_at,status,accepted,missing_fields_json,errors_json,payload_hash) VALUES(?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),source_id,kind,now,assessment['status'],int(assessment['accepted']),json.dumps(assessment['missing_fields'],ensure_ascii=False),json.dumps(assessment['errors'],ensure_ascii=False),digest))
  result={'source_id':source_id,'observation_type':kind,'assessment':assessment,'payload_hash':digest,'persisted':False}
  if not assessment['accepted']: return result
  stored=dict(payload)
  if kind=='earnings_call':
   transcript=stored.pop('transcript')
   from .engine import analyze_transcript
   stored['transcript_hash']=hashlib.sha256(transcript.encode('utf-8')).hexdigest()
   stored['analysis']=analyze_transcript(transcript)
  stored.pop('rights_confirmed',None)
  stored['quality_assessment_status']=assessment['status']
  observation=self._observation(kind,source_id,stored)
  result.update(observation); result['persisted']=True
  return result
 def save_survey(self,*,source_id,survey_name,observed_at,sample_size,population,results,questionnaire=None,field_start=None,field_end=None,methodology=None,weighting=None):
  return self.submit_typed_observation(kind='survey',source_id=source_id,payload={'survey_name':survey_name,'observed_at':observed_at,'sample_size':sample_size,'population':population,'results':results,'questionnaire':questionnaire,'field_start':field_start,'field_end':field_end,'methodology':methodology,'weighting':weighting})
 def save_fund_flow(self,*,source_id,fund_id,observed_at,inflow,outflow,currency,unit,data_basis=None):
  return self.submit_typed_observation(kind='fund_flow',source_id=source_id,payload={'fund_id':fund_id,'observed_at':observed_at,'inflow':inflow,'outflow':outflow,'currency':currency,'unit':unit,'data_basis':data_basis})
 def save_positioning(self,*,source_id,instrument_id,observed_at,positions,methodology,participant_definition=None,coverage=None):
  return self.submit_typed_observation(kind='positioning',source_id=source_id,payload={'instrument_id':instrument_id,'observed_at':observed_at,'positions':positions,'methodology':methodology,'participant_definition':participant_definition,'coverage':coverage})
 def save_earnings_call(self,*,source_id,company_id,call_date,transcript,transcript_version=None,rights_confirmed=False,transcript_url=None):
  return self.submit_typed_observation(kind='earnings_call',source_id=source_id,payload={'company_id':company_id,'call_date':call_date,'transcript':transcript,'transcript_version':transcript_version,'rights_confirmed':rights_confirmed,'transcript_url':transcript_url})
 def analyze_financial_text_with_provider(self, text, *, data_processing_approved=False, provider=None):
  """Run the configured financial NLP adapter and persist provenance only.

  Raw input text and provider credentials are never written to the database.
  The explicit approval flag is mandatory because text may contain licensed or
  confidential issuer material.
  """
  if data_processing_approved is not True:
   from .nlp import FinancialNLPError
   raise FinancialNLPError('DATA_PROCESSING_APPROVAL_REQUIRED')
  from .nlp import FinancialNLPProvider
  adapter = provider or FinancialNLPProvider()
  adapter_name = getattr(getattr(adapter, 'config', None), 'provider', 'openai_compatible')
  adapter_model = getattr(getattr(adapter, 'config', None), 'model', 'configured-model')
  required = ('provider','model','prompt_version','request_hash','response_hash','sentiment','confidence','analysis','created_at')
  def invoke_and_validate(supplied_text):
   result = adapter.analyze(supplied_text, data_processing_approved=True)
   if not isinstance(result, dict) or any(key not in result for key in required):
    raise ValueError('financial NLP provider returned an incomplete result')
   if result['sentiment'] not in ('positive','negative','neutral','mixed'):
    raise ValueError('financial NLP provider returned an invalid sentiment label')
   confidence = result['confidence']
   if isinstance(confidence, bool) or not isinstance(confidence, (int,float)) or not 0 <= confidence <= 1:
    raise ValueError('financial NLP provider returned invalid confidence')
   return result
  execution = self.record_llm_run(
   provider=adapter_name, model=adapter_model, input_text=text,
   invoke=invoke_and_validate,
   task='financial_sentiment', metadata={'adapter': 'FinancialNLPProvider'},
  )
  result = execution['response']
  safe_result = {key: result[key] for key in required}
  run_id = str(uuid.uuid4())
  with closing(self.db.connect()) as c, c:
   c.execute("INSERT INTO market_sentiment_llm_runs (run_id,provider,model,prompt_version,request_hash,response_hash,sentiment_label,confidence,result_json,created_at,data_processing_approved) VALUES(?,?,?,?,?,?,?,?,?,?,1)",
    (run_id, safe_result['provider'], safe_result['model'], safe_result['prompt_version'],
     safe_result['request_hash'], safe_result['response_hash'], safe_result['sentiment'],
     float(safe_result['confidence']), json.dumps(safe_result,ensure_ascii=False,sort_keys=True,default=str), safe_result['created_at']))
  safe_result['run_id'] = run_id
  return safe_result

 def record_llm_run(self, *, provider, model, input_text, invoke, task='financial_sentiment', metadata=None):
  """Run an explicitly supplied provider callable; never silently calls an unconfigured service."""
  if not callable(invoke): raise ValueError('invoke must be a callable provider adapter')
  if not provider or not model or not isinstance(input_text,str) or not input_text.strip(): raise ValueError('provider, model and input_text required')
  input_hash=hashlib.sha256(input_text.encode('utf-8')).hexdigest(); started=datetime.now(timezone.utc); run_id=str(uuid.uuid4())
  try:
   response=invoke(input_text)
   if not isinstance(response,(str,dict)): raise TypeError('provider response must be text or object')
   output=json.dumps(response,ensure_ascii=False,sort_keys=True,default=str) if isinstance(response,dict) else response
   output_hash=hashlib.sha256(output.encode('utf-8')).hexdigest(); finished=datetime.now(timezone.utc)
   with closing(self.db.connect()) as c, c:
    c.execute('INSERT INTO market_sentiment_llm_execution_runs(run_id,provider,model,task,input_hash,output_hash,status,metadata_json,started_at,finished_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(run_id,provider,model,task,input_hash,output_hash,'SUCCEEDED',json.dumps(metadata or {},ensure_ascii=False,default=str),started.isoformat(),finished.isoformat()))
   return {'provider':provider,'model':model,'task':task,'input_hash':input_hash,'output_hash':output_hash,'status':'SUCCEEDED','response':response}
  except Exception as exc:
   finished=datetime.now(timezone.utc)
   with closing(self.db.connect()) as c, c:
    c.execute('INSERT INTO market_sentiment_llm_execution_runs(run_id,provider,model,task,input_hash,output_hash,status,metadata_json,error_code,started_at,finished_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(run_id,provider,model,task,input_hash,None,'FAILED',json.dumps(metadata or {},ensure_ascii=False,default=str),type(exc).__name__,started.isoformat(),finished.isoformat()))
   raise
 def _observation(self,kind,source_id,payload):
  with closing(self.db.connect()) as c:
   row=c.execute('SELECT source_type FROM market_sentiment_sources WHERE source_id=? AND enabled=1',(source_id,)).fetchone()
  if not row or row['source_type']!=kind: raise ValueError('unknown source or source type mismatch')
  raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False); digest=hashlib.sha256(raw.encode()).hexdigest(); now=datetime.now(timezone.utc).isoformat()
  with closing(self.db.connect()) as c, c: c.execute('INSERT OR IGNORE INTO market_sentiment_observations(observation_id,source_id,observation_type,payload_hash,payload_json,created_at) VALUES(?,?,?,?,?,?)',(str(uuid.uuid4()),source_id,kind,digest,raw,now))
  return {'source_id':source_id,'observation_type':kind,'payload_hash':digest}
 def record_calibration(self,*,model_name,probabilities,outcomes,bins=10):
  from .engine import calibration_metrics
  m=calibration_metrics(probabilities,outcomes,bins); now=datetime.now(timezone.utc).isoformat()
  with closing(self.db.connect()) as c, c: c.execute('INSERT INTO market_sentiment_calibrations VALUES(?,?,?,?,?,?,?)',(str(uuid.uuid4()),model_name,m['sample_count'],m['brier_score'],m['expected_calibration_error'],json.dumps(m,ensure_ascii=False),now))
  return m
 def history(self,source_id=None,limit=100):
  if not 1<=int(limit)<=1000: raise ValueError('limit 1..1000')
  q='SELECT i.*,o.sentiment_score,o.sentiment_label,o.confidence,o.method FROM market_sentiment_items i LEFT JOIN market_sentiment_observations o ON o.item_id=i.item_id'; args=[]
  if source_id: q+=' WHERE i.source_id=?'; args.append(source_id)
  q+=' ORDER BY i.collected_at DESC LIMIT ?'; args.append(int(limit))
  with closing(self.db.connect()) as c: return [dict(x) for x in c.execute(q,args).fetchall()]
def locals_payload(**kw): return kw
