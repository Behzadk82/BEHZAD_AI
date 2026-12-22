import sqlite3,tempfile,unittest
from pathlib import Path
import importlib.util
p=Path(__file__).parents[1]/"ingest_market_watch.py"
spec=importlib.util.spec_from_file_location("db03",p); db03=importlib.util.module_from_spec(spec); spec.loader.exec_module(db03)
class DB03Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.db=Path(self.t.name)/"db.sqlite3"; c=sqlite3.connect(self.db)
  c.executescript("""
  CREATE TABLE instruments(instrument_id TEXT PRIMARY KEY,symbol TEXT NOT NULL,name TEXT NOT NULL DEFAULT '',isin TEXT,market TEXT,instrument_type TEXT,status TEXT NOT NULL DEFAULT 'unknown',active INTEGER,source_id TEXT,source_updated_at TEXT,fetched_at TEXT,raw_json TEXT NOT NULL);
  CREATE TABLE market_data_batches(batch_id INTEGER PRIMARY KEY AUTOINCREMENT,source_id TEXT NOT NULL,dataset_type TEXT NOT NULL,started_at TEXT NOT NULL,completed_at TEXT,record_count INTEGER NOT NULL DEFAULT 0,inserted_count INTEGER NOT NULL DEFAULT 0,duplicate_count INTEGER NOT NULL DEFAULT 0,rejected_count INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL,metadata_json TEXT NOT NULL DEFAULT '{}');
  CREATE TABLE market_data_records(record_id INTEGER PRIMARY KEY AUTOINCREMENT,instrument_id TEXT,symbol TEXT,dataset_type TEXT NOT NULL,observation_time TEXT,received_at TEXT NOT NULL,source_id TEXT NOT NULL,source_record_id TEXT,raw_json TEXT NOT NULL,normalized_json TEXT NOT NULL,content_hash TEXT NOT NULL UNIQUE,quality_status TEXT NOT NULL,adjustment_status TEXT,unit_metadata_json TEXT NOT NULL DEFAULT '{}',batch_id INTEGER REFERENCES market_data_batches(batch_id));
  CREATE TABLE market_data_source_status(source_id TEXT PRIMARY KEY,source_name TEXT NOT NULL,source_type TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,last_attempt_at TEXT,last_success_at TEXT,last_status TEXT,last_error TEXT,metadata_json TEXT NOT NULL DEFAULT '{}');
  CREATE TABLE market_data_quality_issues(issue_id INTEGER PRIMARY KEY AUTOINCREMENT,record_id INTEGER,batch_id INTEGER,instrument_id TEXT,issue_code TEXT NOT NULL,severity TEXT NOT NULL,field_name TEXT,details_json TEXT NOT NULL DEFAULT '{}',detected_at TEXT NOT NULL,resolved_at TEXT);
  INSERT INTO instruments(instrument_id,symbol,name,source_id,fetched_at,raw_json) VALUES('I1','ABC','ABC','x','now','{}');
  """); c.commit(); c.close()
 def tearDown(self): self.t.cleanup()
 def test_schema_preflight_read_only(self):
  before=self.db.read_bytes(); r=db03.dry_run(self.db); self.assertEqual(r["status"],"READY_FOR_LIVE_INGEST"); self.assertEqual(before,self.db.read_bytes())
 def test_normalization_does_not_infer_units(self):
  n=db03.normalized_market_watch({"insCode":"I1","lva":"ABC","pClosing":100,"qTotCap":500}); self.assertEqual(n["instrument_id"],"I1"); self.assertIsNone(n["price_unit"]); self.assertEqual(n["adjustment_status"],"unknown")
 def test_missing_schema_blocks(self):
  p=Path(self.t.name)/"bad.db"; sqlite3.connect(p).close(); self.assertEqual(db03.dry_run(p)["status"],"BLOCKED_SCHEMA")
 def test_hash_stable(self):
  row={"insCode":"I1","lva":"ABC"}; self.assertEqual(db03.sha(db03.dump(row)),db03.sha(db03.dump(row)))
if __name__=="__main__": unittest.main()
