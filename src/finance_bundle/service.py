import json,uuid,hashlib
from datetime import datetime,timezone
from contextlib import closing
from src.core.database import Database
from src.core.config import load_settings
class FinanceResearchService:
    def __init__(self,db=None):
        s=load_settings(); self.db=db or Database(s.database_path,s.busy_timeout_ms)
    def initialize(self):
        s=load_settings(); return self.db.initialize(s.project_root/"database"/"schema")
    def save_artifact(self,domain,subject_key,period,payload):
        if domain not in {"fundamental","valuation","macro","industry"}: raise ValueError("unsupported domain")
        if not subject_key: raise ValueError("subject_key is required")
        raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
        digest=hashlib.sha256(raw.encode()).hexdigest(); now=datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as conn, conn:
            conn.execute("""INSERT INTO financial_research_artifacts
            (artifact_id,domain,subject_key,period,data_hash,payload_json,created_at) VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(domain,subject_key,period,data_hash) DO NOTHING""",
            (str(uuid.uuid4()),domain,str(subject_key),str(period or ""),digest,raw,now))
        return {"domain":domain,"subject_key":str(subject_key),"period":str(period or ""),"data_hash":digest}
    def history(self,domain,subject_key,limit=50):
        if not isinstance(limit,int) or not 1<=limit<=500: raise ValueError("limit must be 1..500")
        rows=self.db.execute("SELECT artifact_id,domain,subject_key,period,data_hash,payload_json,created_at FROM financial_research_artifacts WHERE domain=? AND subject_key=? ORDER BY created_at DESC LIMIT ?",(domain,str(subject_key),limit))
        for row in rows: row["payload"]=json.loads(row.pop("payload_json"))
        return rows
