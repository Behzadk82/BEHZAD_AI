"""Tests for the bounded Stage01 diagnostic; all tests are offline."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"termux_bridge"/"stage01_readonly_diagnostic.py"
SPEC=importlib.util.spec_from_file_location("stage01_readonly_diagnostic",SCRIPT)
MODULE=importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

class Stage01ReadOnlyDiagnosticTests(unittest.TestCase):
    def test_unapproved_host_is_blocked_without_network(self):
        result=MODULE.probe("blocked","https://example.com/api",{})
        self.assertEqual(result["status"],"BLOCKED")
        self.assertEqual(result["error"],"host_not_allowlisted")

    def test_only_approved_hosts_are_allowlisted(self):
        self.assertEqual(MODULE.ALLOWED_HOSTS,{"cdn.tsetmc.com","search.codal.ir"})

    def test_report_contract_marks_database_untouched(self):
        source=SCRIPT.read_text(encoding="utf-8")
        self.assertIn('"database_access":"NOT_PERFORMED"',source)
        self.assertIn('"database_modified":"NO"',source)
        self.assertIn('"raw_payloads_saved":"NO"',source)

if __name__=="__main__":
    unittest.main()
