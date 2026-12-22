
import sqlite3,tempfile,unittest
from pathlib import Path
from src.core.market_data_service import MarketDataService
from src.indicators.mother_engine import sma,ema,rsi,atr,macd,bollinger,obv,roc

class RuntimeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=str(Path(self.tmp.name)/"t.sqlite3")
  c=sqlite3.connect(self.db)
  c.executescript("""
  CREATE TABLE market_data_batches(batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id TEXT,dataset_type TEXT,started_at TEXT,completed_at TEXT,
  record_count INTEGER DEFAULT 0,inserted_count INTEGER DEFAULT 0,
  duplicate_count INTEGER DEFAULT 0,rejected_count INTEGER DEFAULT 0,
  status TEXT,metadata_json TEXT);
  CREATE TABLE market_data_records(record_id INTEGER PRIMARY KEY AUTOINCREMENT,
  instrument_id TEXT,symbol TEXT,dataset_type TEXT,observation_time TEXT,
  received_at TEXT,source_id TEXT,source_record_id TEXT,raw_json TEXT,
  normalized_json TEXT,content_hash TEXT UNIQUE,quality_status TEXT,
  adjustment_status TEXT,unit_metadata_json TEXT,batch_id INTEGER);
  CREATE TABLE market_data_quality_issues(issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
  record_id INTEGER,batch_id INTEGER,instrument_id TEXT,issue_code TEXT,
  severity TEXT,field_name TEXT,details_json TEXT,detected_at TEXT,resolved_at TEXT);
  CREATE TABLE market_data_source_status(source_id TEXT PRIMARY KEY,
  source_name TEXT,source_type TEXT,enabled INTEGER,last_attempt_at TEXT,
  last_success_at TEXT,last_status TEXT,last_error TEXT,metadata_json TEXT);
  """)
  c.close()
  self.s=MarketDataService(self.db)
  self.s.register_source("x","X","test")
 def tearDown(self): self.tmp.cleanup()
 def test_ingest_duplicate(self):
  r={"instrument_id":"I1","symbol":"ABC","observation_time":"2026-01-01","close":10}
  x=self.s.ingest("x","daily_history",[r,r])
  self.assertEqual((x["inserted"],x["duplicates"]),(1,1))
 def test_missing_identity_flagged(self):
  x=self.s.ingest("x","daily_history",[{"close":1}])
  self.assertTrue(self.s.quality_report(x["batch_id"]))
 def test_sma(self): self.assertEqual(sma([1,2,3,4],2),[None,1.5,2.5,3.5])
 def test_ema(self): self.assertEqual(ema([1,2,3],2)[1],1.5)
 def test_rsi(self): self.assertTrue(all(v is None or 0<=v<=100 for v in rsi(list(range(20)),5)))
 def test_atr(self): self.assertEqual(len(atr([11,12,13],[9,10,11],[10,11,12],2)),3)
 def test_macd(self): self.assertEqual(set(macd(list(range(1,50)))),{"macd","signal","histogram"})
 def test_bollinger(self): self.assertEqual(len(bollinger(list(range(30)),5)["upper"]),30)
 def test_obv(self): self.assertEqual(obv([1,2,1],[10,20,30]),[0,20,-10])
 def test_roc(self): self.assertAlmostEqual(roc([10,11,12],2)[2],20)
 def test_bad_period(self):
  with self.assertRaises(ValueError): sma([1,2],0)

if __name__=="__main__": unittest.main()
