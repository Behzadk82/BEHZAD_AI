import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stage02_standard_deviation_inspection_code111 import norm
class TestCode111(unittest.TestCase):
 def test_std_names(self):self.assertEqual(norm("Standard Deviation"),"STANDARD_DEVIATION")
 def test_stdev_names(self):self.assertEqual(norm("STDDEV"),"STDDEV")
if __name__=="__main__":unittest.main()
