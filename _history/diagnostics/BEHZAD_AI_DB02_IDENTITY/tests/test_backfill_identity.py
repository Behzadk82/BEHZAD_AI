import importlib.util, sqlite3, tempfile, unittest, json
from pathlib import Path
spec=importlib.util.spec_from_file_location("backfill_identity",Path(__file__).parents[1]/"backfill_identity.py")
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class TestDB02(unittest.TestCase):
 def make_db(self,root):
  p=root/"db.sqlite3"; c=sqlite3.connect(p)
  c.executescript("""
  PRAGMA foreign_keys=ON;
  CREATE TABLE instruments(instrument_id TEXT PRIMARY KEY,symbol TEXT NOT NULL,name TEXT NOT NULL,isin TEXT,market TEXT,instrument_type TEXT,status TEXT,active INTEGER,source_id TEXT NOT NULL,source_updated_at TEXT,fetched_at TEXT NOT NULL,raw_json TEXT NOT NULL);
  CREATE TABLE instrument_identity_registry(instrument_id TEXT PRIMARY KEY,instrument_type TEXT,canonical_symbol TEXT,canonical_name TEXT,exchange_code TEXT,country_code TEXT,currency_code TEXT,identity_status TEXT NOT NULL CHECK(identity_status IN ('verified','provisional','inactive')),evidence_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
  CREATE TABLE instrument_identity_aliases(alias_id INTEGER PRIMARY KEY AUTOINCREMENT,instrument_id TEXT NOT NULL,namespace TEXT NOT NULL,alias_value TEXT NOT NULL,evidence_json TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(namespace,alias_value),FOREIGN KEY(instrument_id) REFERENCES instrument_identity_registry(instrument_id));
  CREATE TABLE identity_resolution_audit(audit_id INTEGER PRIMARY KEY AUTOINCREMENT,entity_type TEXT NOT NULL,supplied_namespace TEXT,supplied_value TEXT,resolution_status TEXT NOT NULL,resolved_id TEXT,candidates_json TEXT NOT NULL,details_json TEXT NOT NULL,created_at TEXT NOT NULL);
  CREATE TABLE company_identity_registry(company_id TEXT PRIMARY KEY,canonical_name TEXT,national_id TEXT,registration_id TEXT,country_code TEXT,identity_status TEXT NOT NULL,evidence_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
  CREATE TABLE instrument_company_links(link_id INTEGER PRIMARY KEY,instrument_id TEXT,company_id TEXT,relationship_type TEXT,valid_from TEXT,valid_to TEXT,evidence_json TEXT,created_at TEXT);
  INSERT INTO instruments VALUES('100','AAA','Alpha','IR0001',NULL,'stock','unknown',NULL,'tsetmc',NULL,'2026-12-14','{}');
  INSERT INTO instruments VALUES('200','BBB','Beta','IR0002',NULL,'stock','unknown',NULL,'tsetmc',NULL,'2026-12-14','{}');
  INSERT INTO instruments VALUES('300','AAA','Alpha Rights','IR0003',NULL,'rights','unknown',NULL,'tsetmc',NULL,'2026-12-14','{}');
  """); c.commit(); c.close(); return p
 def test_dry_run_does_not_change_db(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); p=self.make_db(root); before=p.read_bytes()
   r,_,_=m.execute(p,root/"reports",False)
   self.assertEqual(before,p.read_bytes())
   self.assertEqual(r["plan"]["source_instruments"],3)
   self.assertEqual(r["plan"]["ambiguous_symbols"],2)
 def test_apply_backup_and_safe_aliases(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); p=self.make_db(root)
   # Backup destination is db.parent.parent/PROJECT_CONTROL/backups
   r,_,_=m.execute(p,root/"reports",True)
   self.assertEqual(r["post_counts"]["integrity_after"],"ok")
   self.assertEqual(r["post_counts"]["foreign_key_violations"],0)
   self.assertEqual(r["post_counts"]["identity_registry"],3)
   self.assertEqual(r["post_counts"]["identity_aliases"],7) # 3 IDs + 3 unique ISINs + 1 unique symbol
   self.assertEqual(r["post_counts"]["company_identity_registry"],0)
   c=sqlite3.connect(p)
   self.assertEqual(c.execute("select count(*) from instrument_identity_registry where identity_status='verified'").fetchone()[0],0)
   self.assertEqual(c.execute("select count(*) from instrument_identity_aliases where namespace='tsetmc_symbol'").fetchone()[0],1)
   c.close()
   self.assertTrue(Path(r["execution"]["backup_path"]).exists())
 def test_repeat_apply_is_idempotent(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); p=self.make_db(root)
   m.execute(p,root/"r1",True); c=sqlite3.connect(p)
   before=(c.execute("select count(*) from instrument_identity_registry").fetchone()[0],c.execute("select count(*) from instrument_identity_aliases").fetchone()[0]); c.close()
   m.execute(p,root/"r2",True); c=sqlite3.connect(p)
   after=(c.execute("select count(*) from instrument_identity_registry").fetchone()[0],c.execute("select count(*) from instrument_identity_aliases").fetchone()[0]); c.close()
   self.assertEqual(before,after)
if __name__=="__main__": unittest.main()
