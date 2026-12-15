"""Persistence gateway for quantitative model runs; uses central SQLite only."""
import json
from datetime import datetime, timezone
class QuantitativeRepository:
    def __init__(self, database_path):
        from src.core.database import Database
        self.db=Database(database_path)
    def save_run(self, model_id, model_name, input_reference, result, status='completed'):
        if not model_id or not model_name: raise ValueError('model_id and model_name are required')
        payload=json.dumps(result,ensure_ascii=False,allow_nan=False,default=str)
        with self.db.connect() as conn:
            cur=conn.execute('''INSERT INTO quantitative_model_runs
                (model_id,model_name,input_reference,result_json,status,created_at)
                VALUES(?,?,?,?,?,?)''',(str(model_id),str(model_name),input_reference,payload,status,datetime.now(timezone.utc).isoformat()))
            return cur.lastrowid
    def get_run(self, run_id):
        rows=self.db.execute('SELECT * FROM quantitative_model_runs WHERE run_id=?',(int(run_id),))
        if not rows: return None
        row=rows[0]; row['result']=json.loads(row.pop('result_json')); return row
    def list_runs(self, model_id=None, limit=100):
        if not 1<=int(limit)<=1000: raise ValueError('limit must be 1..1000')
        if model_id is None: return self.db.execute('SELECT * FROM quantitative_model_runs ORDER BY run_id DESC LIMIT ?', (int(limit),))
        return self.db.execute('SELECT * FROM quantitative_model_runs WHERE model_id=? ORDER BY run_id DESC LIMIT ?', (str(model_id),int(limit)))
