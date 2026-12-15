import tempfile,unittest
from pathlib import Path
from src.indicators import advanced as a
from src.indicators.advanced_service import AdvancedIndicatorService
from src.indicators import registry
from src.core.database import Database

class AdvancedEngineTests(unittest.TestCase):
 def test_vwap_and_rolling_vwap(self):
  h=[3,4,5]; l=[1,2,3]; c=[2,3,4]; v=[10,10,10]
  self.assertAlmostEqual(a.vwap(h,l,c,v)[0],2.0)
  self.assertAlmostEqual(a.rolling_vwap(h,l,c,v,2)[1],2.5)
 def test_mfi_and_cmf_shapes(self):
  h=[3,4,5,6]; l=[1,2,3,4]; c=[2,3,4,5]; v=[10]*4
  self.assertEqual(len(a.money_flow_index(h,l,c,v,2)),4)
  self.assertEqual(len(a.chaikin_money_flow(h,l,c,v,2)),4)
 def test_zscore_std_variance(self):
  self.assertAlmostEqual(a.zscore([1,2,3],3)[2],1.22474487139)
  self.assertAlmostEqual(a.rolling_std([1,2,3],3)[2],(2/3)**0.5)
  self.assertAlmostEqual(a.rolling_variance([1,2,3],3)[2],2/3)
 def test_correlation_and_beta(self):
  self.assertAlmostEqual(a.rolling_correlation([1,2,3,4],[2,4,6,8],3)[3],1.0)
  self.assertAlmostEqual(a.rolling_beta([10,20,30,40],[5,10,15,20],2)[3],1.0)
 def test_autocorrelation_and_cycle(self):
  vals=[1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2,1,2]
  self.assertEqual(len(a.autocorrelation(vals,2,10)),len(vals))
  self.assertEqual(len(a.dominant_cycle(vals,2,4,10)),len(vals))
 def test_composite_outputs(self):
  h=list(range(2,42)); l=list(range(0,40)); c=list(range(1,41))
  self.assertIn('adx',a.adx(h,l,c,5)); self.assertIn('aroon_up',a.aroon(h,l,5))
  self.assertIn('upper',a.donchian(h,l,5)); self.assertIn('span_a_unshifted',a.ichimoku(h,l,3,5,8,3))
  self.assertIn('middle',a.keltner(h,l,c,c,[1]*len(c)))
 def test_iran_market_outputs(self):
  self.assertEqual(a.price_limit_position([15],[10],[20]),[0.5])
  self.assertEqual(a.order_book_imbalance([60],[40]),[0.2])
  self.assertEqual(a.retail_flow_imbalance([60],[40],[40],[60]),[1.0])
  self.assertEqual(a.advance_decline_line([5,8],[3,4]),[2.0,6.0])
 def test_reject_invalid_data(self):
  with self.assertRaises(a.IndicatorInputError): a.order_book_imbalance([-1],[2])
  with self.assertRaises(a.IndicatorInputError): a.money_flow_index([2,3],[1,2],[1.5,2.5],[-1,2],1)
  with self.assertRaises(a.IndicatorInputError): a.price_limit_position([1],[3],[2])
  with self.assertRaises(a.IndicatorInputError): a.rolling_correlation([1,2],[1],2)

class AdvancedPersistenceTests(unittest.TestCase):
 def test_catalog_and_persistence_use_existing_database(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(__file__).resolve().parents[1]
   db=Database(Path(td)/'central.sqlite3'); db.initialize(root/'database'/'schema')
   with db.connect() as c,c:
    c.execute("INSERT INTO data_sources(source_id,display_name,source_type,base_url,trust_level,created_at,updated_at) VALUES('s','Source','test','local','test','x','x')")
    c.execute("INSERT INTO instruments(instrument_id,symbol,name,status,source_id,fetched_at,raw_json) VALUES('I','I','I','active','s','x','{}')")
   svc=AdvancedIndicatorService.__new__(AdvancedIndicatorService); svc.db=db
   self.assertEqual(svc.register_catalog(),len(registry.CATALOG))
   out=svc.calculate('ORDER_BOOK_IMBALANCE',{'buy_volume':[6,8],'sell_volume':[4,2]},instrument_id='I')
   self.assertTrue(out['persisted'])
   self.assertEqual(db.execute("SELECT COUNT(*) AS n FROM indicator_values WHERE indicator_id='IND-ORDER_BOOK_IMBALANCE'")[0]['n'],2)
   self.assertEqual(db.health_check()['migration_count'], len(list((root/'database'/'schema').glob('*.sql'))))

 def test_named_multi_output_persistence(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(__file__).resolve().parents[1]
   db=Database(Path(td)/'multi.sqlite3')
   db.initialize(root/'database'/'schema')
   with db.connect() as c,c:
    c.execute("INSERT INTO data_sources(source_id,display_name,source_type,base_url,trust_level,created_at,updated_at) VALUES('s','Source','test','local','test','x','x')")
    c.execute("INSERT INTO instruments(instrument_id,symbol,name,status,source_id,fetched_at,raw_json) VALUES('I','I','I','active','s','x','{}')")

   svc=AdvancedIndicatorService(db=db)
   svc.register_catalog()

   if "MACD" not in registry.FUNCTIONS:
    self.skipTest("MACD is not present in the unified function registry")

   result=svc.calculate(
    "MACD",
    {"close":[float(x) for x in range(1,80)]},
    {"fast":3,"slow":6,"signal":2},
    instrument_id="I",
   )
   self.assertEqual(set(result["outputs"]),{"macd","signal","histogram"})

   rows=db.execute(
    "SELECT DISTINCT output_name FROM indicator_value_outputs "
    "WHERE indicator_id='IND-MACD' ORDER BY output_name"
   )
   self.assertEqual(
    {row["output_name"] for row in rows},
    {"macd","signal","histogram"}
   )

if __name__=='__main__': unittest.main()
