import ast, unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stage02_test_evidence_audit_code108 import _call_names
class TestCode108(unittest.TestCase):
    def test_detects_name_call(self):
        self.assertIn("RSI",_call_names(ast.parse("x = RSI(data)")))
    def test_detects_attribute_call(self):
        self.assertIn("CALCULATE",_call_names(ast.parse("x = engine.calculate()")))
    def test_ignores_non_calls(self):
        self.assertNotIn("RSI",_call_names(ast.parse("x = RSI")))
if __name__=="__main__": unittest.main()
