import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stage02_mother_callable_reconciliation_code110 import norm
class TestCode110(unittest.TestCase):
 def test_normalizes_alias(self): self.assertEqual(norm("Relative Vigor Index (RVI)"),"RELATIVE_VIGOR_INDEX_RVI")
 def test_normalizes_key(self): self.assertEqual(norm("standard-deviation"),"STANDARD_DEVIATION")
if __name__=="__main__": unittest.main()
