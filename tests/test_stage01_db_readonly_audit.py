"""Offline regression tests for the fixed read-only operational SQLite audit."""
import importlib.util
import sqlite3
import tempfile
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"termux_bridge"/"stage01_db_readonly_audit.py"
SPEC=importlib.util.spec_from_file_location("stage01_db_readonly_audit",SCRIPT)
MODULE=importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

class Stage01DatabaseReadOnlyAuditTests(unittest.TestCase):
    def make_db(self,path):
        con=sqlite3.connect(path)
        con.executescript("""
        CREATE TABLE schema_migrations(version TEXT PRIMARY KEY);
        INSERT INTO schema_migrations(version) VALUES('0001');
        CREATE TABLE data_sources(source_id TEXT PRIMARY KEY);
        INSERT INTO data_sources(source_id) VALUES('test-source');
        CREATE TABLE market_data_records(record_id INTEGER PRIMARY KEY, raw_json TEXT);
        INSERT INTO market_data_records(record_id,raw_json) VALUES(1,'DO_NOT_EXPORT');
        """)
        con.close()

    def test_audit_reads_metadata_and_counts_without_modifying_database(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            db=root/"operational.sqlite3"
            reports=root/"reports"
            self.make_db(db)
            before=(db.stat().st_size,db.stat().st_mtime_ns)
            result=MODULE.audit_database(db,reports)
            after=(db.stat().st_size,db.stat().st_mtime_ns)
            self.assertEqual(result["status"],"PASS")
            self.assertEqual(result["database_access"],"READ_ONLY")
            self.assertEqual(result["database_modified"],"NO")
            self.assertEqual(result["allowlisted_table_counts"]["data_sources"],1)
            self.assertEqual(result["allowlisted_table_counts"]["market_data_records"],1)
            self.assertEqual(result["migration_table_counts"]["schema_migrations"],1)
            self.assertEqual(before,after)
            self.assertTrue(Path(result["report_path"]).is_file())
            self.assertNotIn("DO_NOT_EXPORT",Path(result["report_path"]).read_text(encoding="utf-8"))

    def test_incomplete_wal_shm_pair_stops_before_open(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            db=root/"operational.sqlite3"
            self.make_db(db)
            Path(str(db)+"-wal").write_bytes(b"")
            result=MODULE.audit_database(db,root/"reports")
            self.assertEqual(result["status"],"BLOCKED_INCOMPLETE_WAL_SHM_PAIR")
            self.assertEqual(result["database_access"],"NOT_OPENED")
            self.assertEqual(result["database_modified"],"NO")

    def test_missing_database_is_not_created(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            db=root/"missing.sqlite3"
            result=MODULE.audit_database(db,root/"reports")
            self.assertEqual(result["status"],"DATABASE_NOT_FOUND")
            self.assertFalse(db.exists())

if __name__=="__main__":
    unittest.main()
