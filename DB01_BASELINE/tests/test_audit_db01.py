import importlib.util, sqlite3, tempfile, unittest
from pathlib import Path
spec = importlib.util.spec_from_file_location("audit_db01", Path(__file__).parents[1] / "audit_db01.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
class TestDB01(unittest.TestCase):
    def test_read_only_and_reports(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); db=root/"test.sqlite3"; out=root/"out"
            c=sqlite3.connect(db)
            c.executescript("""
            CREATE TABLE instruments(id TEXT PRIMARY KEY, symbol TEXT);
            CREATE TABLE market_observations(id INTEGER PRIMARY KEY, instrument_id TEXT, observation_type TEXT, trading_date TEXT, FOREIGN KEY(instrument_id) REFERENCES instruments(id));
            CREATE TABLE data_sources(id INTEGER PRIMARY KEY, name TEXT);
            INSERT INTO instruments VALUES('A','AAA');
            INSERT INTO market_observations VALUES(1,'A','daily_history','20261201');
            """); c.commit(); c.close()
            before=db.read_bytes()
            jp,mp,r=mod.audit(db,out)
            self.assertEqual(before,db.read_bytes())
            self.assertTrue(jp.exists() and mp.exists())
            self.assertTrue(r["read_only"])
            self.assertTrue(r["database_file_unchanged"])
            self.assertEqual(r["table_details"]["instruments"]["row_count"],1)
            self.assertEqual(r["table_details"]["market_observations"]["row_count"],1)
    def test_missing_database_does_not_create(self):
        with tempfile.TemporaryDirectory() as td:
            missing=Path(td)/"missing.sqlite3"
            with self.assertRaises(FileNotFoundError): mod.audit(missing,Path(td)/"out")
            self.assertFalse(missing.exists())
if __name__=="__main__": unittest.main()
