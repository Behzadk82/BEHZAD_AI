import ast, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stage02_targeted_inventory_code109 import _test_names
class TestCode109(unittest.TestCase):
 def test_collects_function_and_method_calls(self):
  import tempfile
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"test_x.py"; p.write_text("def test_a():\n  RSI(x)\n  obj.calculate()\n")
   found,errors=_test_names(d)
   self.assertIn("RSI",found); self.assertIn("CALCULATE",found); self.assertEqual(errors,[])
if __name__=="__main__": unittest.main()
