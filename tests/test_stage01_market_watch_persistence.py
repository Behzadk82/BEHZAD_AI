import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.data.providers import TsetmcProvider
from src.data.service import DataService

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "reports/stage01_live_raw/tsetmc_market_watch_raw.json"

class CapturedTsetmc:
    SOURCE_ID = TsetmcProvider.SOURCE_ID
    def __init__(self, rows):
        self.rows = rows
        self.last_market_watch_raw = {"marketwatch": rows}
    def market_watch(self):
        return self.rows

class MarketWatchPersistenceTests(unittest.TestCase):
    def test_captured_response_rows_are_persisted_with_real_keys(self):
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertIn("marketwatch", payload)
        rows = TsetmcProvider._market_watch_rows(payload)
        self.assertGreater(len(rows), 0)
        self.assertTrue(all(r.get("insCode") and r.get("lva") for r in rows))
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "behzad_ai.sqlite3")
            db.initialize(ROOT / "database/schema")
            service = DataService(db=db, tsetmc=CapturedTsetmc(rows))
            service.register_default_sources()
            result = service.collect_market_watch()
            self.assertEqual(result["seen"], len(rows))
            self.assertEqual(result["saved"], len(rows))
            self.assertEqual(result["errors"], [])
            stored = db.execute("SELECT instrument_id,symbol,name,raw_json FROM instruments")
            self.assertEqual(len(stored), len(rows))
            self.assertTrue(all(x["symbol"] for x in stored))
            self.assertEqual(stored[0]["instrument_id"], rows[0]["insCode"])
            self.assertEqual(stored[0]["symbol"], rows[0]["lva"])

if __name__ == "__main__":
    unittest.main()
