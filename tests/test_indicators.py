import unittest,tempfile
from pathlib import Path
from src.indicators.engine import *
from src.indicators.service import IndicatorService
from src.indicators import registry
from unittest.mock import patch
from src.core.database import Database

class EngineTests(unittest.TestCase):
 def test_sma(self): self.assertEqual(sma([1,2,3,4],3),[None,None,2.0,3.0])
 def test_ema_seed(self): self.assertEqual(ema([1,2,3,4],3),[None,None,2.0,3.0])
 def test_wma(self): self.assertAlmostEqual(wma([1,2,3],3)[2],14/6)
 def test_rsi_rising(self): self.assertEqual(rsi(list(range(20)),14)[14],100.0)
 def test_macd_shape(self): self.assertEqual(len(macd(list(range(60)))["histogram"]),60)
 def test_stochastic(self): self.assertAlmostEqual(stochastic([3,4,5],[1,2,3],[2,3,4],2,2)["k"][1],66.6666666667)
 def test_atr(self): self.assertEqual(atr([3,4,5],[1,2,3],[2,3,4],2)[1],2.0)
 def test_bollinger(self): self.assertAlmostEqual(bollinger([1,2,3],3)["middle"][2],2)
 def test_roc(self): self.assertEqual(roc([10,12,15],2)[2],50)
 def test_obv(self): self.assertEqual(obv([1,2,1],[10,20,5]),[0,20,15])
 def test_adl(self): self.assertEqual(adl([10],[0],[5],[100]),[0])
 def test_support_resistance(self): self.assertEqual(support_resistance([3,5,4],[1,2,0],2)["resistance"][2],5)
 def test_reject_bad_period(self):
  with self.assertRaises(IndicatorInputError): sma([1,2],0)
 def test_reject_length_mismatch(self):
  with self.assertRaises(IndicatorInputError): obv([1,2],[1])
 def test_no_nan(self):
  with self.assertRaises(IndicatorInputError): sma([1,float("nan")],2)

class IndicatorOutputValidationTests(unittest.TestCase):
 def test_boolean_outputs_are_rejected_as_non_numeric(self):
  service = IndicatorService.__new__(IndicatorService)
  metadata = ("test", "values", "none", "test-only indicator")
  with patch.dict(registry.FUNCTIONS, {"TEST_BOOL": lambda: {"value": [True]}}), \
       patch.dict(registry.INDICATORS, {"TEST_BOOL": metadata}):
   with self.assertRaisesRegex(ValueError, "Boolean value"):
    service.calculate("TEST_BOOL", {}, persist=False)

 def test_timeframe_must_be_explicit_and_non_empty(self):
  service = IndicatorService.__new__(IndicatorService)
  with self.assertRaisesRegex(ValueError, "timeframe"):
   service.calculate("SMA", {"values": [1, 2, 3]}, {"period": 2},
                     timeframe=" ", persist=False)

 def test_numeric_string_outputs_are_normalized_to_floats(self):
  service = IndicatorService.__new__(IndicatorService)
  metadata = ("test", "values", "none", "test-only indicator")
  with patch.dict(registry.FUNCTIONS, {"TEST_STRING": lambda: {"value": ["1.5", None]}}), \
       patch.dict(registry.INDICATORS, {"TEST_STRING": metadata}):
   result = service.calculate("TEST_STRING", {}, persist=False)
  self.assertEqual(result["outputs"]["value"], [1.5, None])
  self.assertIsInstance(result["outputs"]["value"][0], float)


class PersistenceTests(unittest.TestCase):
 def test_migration_catalog_and_single_db(self):
  with tempfile.TemporaryDirectory() as td:
   db=Database(Path(td)/"one.sqlite3")
   root=Path(__file__).resolve().parents[1]
   db.initialize(root/"database"/"schema")
   with db.connect() as c,c:
    c.execute("INSERT INTO data_sources(source_id,display_name,source_type,base_url,trust_level,created_at,updated_at) VALUES('dummy','Dummy','test','local','test','x','x')")
    c.execute("INSERT INTO instruments(instrument_id,symbol,name,status,source_id,fetched_at,raw_json) VALUES('X','X','X','active','dummy','2026-01-01T00:00:00+00:00','{}')")
   # Test service persistence with a settings-independent injected DB.
   svc=IndicatorService.__new__(IndicatorService); svc.db=db
   svc.register_catalog()
   out=svc.calculate("SMA",{"values":[1,2,3]},{"period":2},instrument_id="X")
   self.assertTrue(out["persisted"])
   self.assertEqual(db.execute("SELECT COUNT(*) AS n FROM indicator_values")[0]["n"],2)
   self.assertEqual(db.health_check()["migration_count"], len(list((root/"database"/"schema").glob("*.sql"))))

if __name__=="__main__": unittest.main()

