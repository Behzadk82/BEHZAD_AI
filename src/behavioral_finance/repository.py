import json, uuid
from datetime import datetime, timezone
from contextlib import closing
from .master_catalog import validate_evidence, BIAS_ITEMS
class BehavioralEvidenceRepository:
 def __init__(self,db): self.db=db
 def save(self,reference_id,item):
  if reference_id not in BIAS_ITEMS: raise ValueError('reference is not confirmed in current master catalog')
  validate_evidence(item)
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO behavioral_evidence(evidence_id,reference_id,bias_key,score,evidence_text,source_id,observed_at,confidence,metadata_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),reference_id,BIAS_ITEMS[reference_id],item.get('score'),str(item['evidence']),str(item['source']),str(item['observed_at']),item.get('confidence'),json.dumps(item.get('metadata',{}),ensure_ascii=False,allow_nan=False),datetime.now(timezone.utc).isoformat())); c.commit()
  return {'reference_id':reference_id,'saved':True}
 def list(self,reference_id):
  return self.db.execute('SELECT * FROM behavioral_evidence WHERE reference_id=? ORDER BY observed_at DESC',(reference_id,))
