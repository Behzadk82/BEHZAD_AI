import json, uuid
from datetime import datetime, timezone
from contextlib import closing
from .engine import KNOWLEDGE_ITEMS

def competency_items():
 return [(f'{section}.{i}',name) for section,names in KNOWLEDGE_ITEMS.items() for i,name in enumerate(names,1)]

def validate_assessment(item):
 if not isinstance(item,dict): raise TypeError('assessment must be object')
 for k in ('score','evidence','source','assessed_at','assessor','assessment_type'):
  if item.get(k) in (None,''): raise ValueError('missing '+k)
 if item['assessment_type'] not in ('KNOWLEDGE','VERIFIED_COMPETENCY'): raise ValueError('invalid assessment_type')
 score=float(item['score'])
 if not 0<=score<=1: raise ValueError('score outside [0,1]')
 if item.get('confidence') is not None and not 0<=float(item['confidence'])<=1: raise ValueError('confidence outside [0,1]')
 datetime.fromisoformat(str(item['assessed_at']).replace('Z','+00:00'))
 return True

class CompetencyRepository:
 def __init__(self,db): self.db=db
 def save(self,ref,name,item):
  valid={(r,n) for r,n in competency_items()}
  if (ref,name) not in valid: raise ValueError('unknown competency reference/name pair')
  validate_assessment(item)
  with closing(self.db.connect()) as c:
   c.execute('INSERT INTO analyst_competency_evidence VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),ref,name,item['assessment_type'],float(item['score']),item.get('confidence'),item['evidence'],item['source'],item['assessed_at'],item['assessor'],json.dumps(item.get('metadata',{}),ensure_ascii=False,allow_nan=False),datetime.now(timezone.utc).isoformat())); c.commit()
  return {'saved':True,'reference':ref}
 def summary(self):
  rows=self.db.execute('SELECT assessment_type,COUNT(*) AS n FROM analyst_competency_evidence GROUP BY assessment_type')
  return {r['assessment_type']:r['n'] for r in rows}
