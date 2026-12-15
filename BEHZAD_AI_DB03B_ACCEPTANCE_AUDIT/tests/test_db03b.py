import unittest, tempfile, sqlite3, subprocess, sys
from pathlib import Path

class AuditPackageTests(unittest.TestCase):
    def test_script_compiles(self):
        p = Path(__file__).parents[1] / "audit_db03_acceptance.py"
        compile(p.read_text(encoding="utf-8"), str(p), "exec")

    def test_read_only_contract_in_source(self):
        p = Path(__file__).parents[1] / "audit_db03_acceptance.py"
        s = p.read_text(encoding="utf-8")
        self.assertIn("mode=ro", s)
        self.assertIn("PRAGMA query_only=ON", s)
        self.assertIn("database_file_unchanged", s)

if __name__ == "__main__":
    unittest.main()
