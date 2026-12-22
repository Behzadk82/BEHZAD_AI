import unittest
from pathlib import Path
class Tests(unittest.TestCase):
 def test_compiles(self):
  p=Path(__file__).parents[1]/'audit_source_time.py'; compile(p.read_text(encoding='utf-8'),str(p),'exec')
 def test_read_only(self):
  s=(Path(__file__).parents[1]/'audit_source_time.py').read_text(encoding='utf-8')
  self.assertIn('mode=ro',s); self.assertIn('PRAGMA query_only=ON',s); self.assertIn('database_file_unchanged',s)
if __name__=='__main__': unittest.main()
