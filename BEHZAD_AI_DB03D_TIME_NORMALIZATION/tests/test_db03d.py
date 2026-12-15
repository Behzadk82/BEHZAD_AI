import importlib.util, json, sqlite3, tempfile, unittest
from pathlib import Path
P=Path(__file__).parents[1]/'normalize_market_watch_time.py'
spec=importlib.util.spec_from_file_location('db03d',P); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class T(unittest.TestCase):
 def test_time(self):
  self.assertEqual(m.canonical_time(122953),'12:29:53')
  self.assertEqual(m.canonical_time('000005'),'00:00:05')
  self.assertIsNone(m.canonical_time(0)); self.assertIsNone(m.canonical_time(246000))
 def test_dry_and_apply(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); db=root/'database'/'x.sqlite3'; db.parent.mkdir()
   c=sqlite3.connect(db); c.execute('CREATE TABLE market_data_records(record_id INTEGER PRIMARY KEY,raw_json TEXT,normalized_json TEXT,observation_time TEXT)')
   c.execute('INSERT INTO market_data_records VALUES(1,?,?,NULL)',(json.dumps({'dEven':0,'hEven':122953}),json.dumps({'source_date':0,'source_time':122953}))); c.commit(); c.close()
   r=m.run(db,False); self.assertEqual(r['planned_updates'],1); self.assertEqual(r['applied_updates'],0)
   r=m.run(db,True); self.assertEqual(r['applied_updates'],1); self.assertTrue(Path(r['backup_path']).exists())
   c=sqlite3.connect(db); n=json.loads(c.execute('SELECT normalized_json FROM market_data_records').fetchone()[0]); o=c.execute('SELECT observation_time FROM market_data_records').fetchone()[0]; c.close()
   self.assertEqual(n['source_time'],'12:29:53'); self.assertIsNone(o)
if __name__=='__main__': unittest.main()
