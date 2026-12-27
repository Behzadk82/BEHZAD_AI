"""Tests for the bounded Stage01 diagnostic; all tests are offline."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"termux_bridge"/"stage01_readonly_diagnostic.py"
SPEC=importlib.util.spec_from_file_location("stage01_readonly_diagnostic",SCRIPT)
MODULE=importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

class FakeResponse:
    status=200
    headers={"Content-Type":"application/json","Content-Length":"9000000"}
    def __init__(self):
        self.read_sizes=[]
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def read(self,size=-1):
        self.read_sizes.append(size)
        return b"{"
    def geturl(self): return "https://cdn.tsetmc.com/api/test"

class FakeOpener:
    def __init__(self,response): self.response=response; self.request=None
    def open(self,request,timeout):
        self.request=request
        return self.response

class Stage01ReadOnlyDiagnosticTests(unittest.TestCase):
    def test_unapproved_host_is_blocked_without_network(self):
        result=MODULE.probe("blocked","https://example.com/api",{})
        self.assertEqual(result["status"],"BLOCKED")
        self.assertEqual(result["error"],"host_not_allowlisted")

    def test_only_approved_hosts_are_allowlisted(self):
        self.assertEqual(MODULE.ALLOWED_HOSTS,{"cdn.tsetmc.com","search.codal.ir"})

    def test_tsetmc_probe_reads_only_one_byte_and_does_not_validate_body(self):
        response=FakeResponse()
        opener=FakeOpener(response)
        with patch.object(MODULE,"build_opener",return_value=opener):
            result=MODULE.probe_status("tsetmc","https://cdn.tsetmc.com/api/test",{})
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(response.read_sizes,[1])
        self.assertEqual(opener.request.get_header("Range"),"bytes=0-0")
        self.assertFalse(result["body_validated"])
        self.assertEqual(result["inspection"],"HTTP_STATUS_ONLY")

    def test_report_contract_marks_database_untouched(self):
        source=SCRIPT.read_text(encoding="utf-8")
        self.assertIn('"database_access":"NOT_PERFORMED"',source)
        self.assertIn('"database_modified":"NO"',source)
        self.assertIn('"raw_payloads_saved":"NO"',source)

if __name__=="__main__":
    unittest.main()
