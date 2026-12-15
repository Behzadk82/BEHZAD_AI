import tempfile
import unittest
from pathlib import Path
from src.core.database import Database
from src.data.service import DataService

class FakeTsetmc:
    SOURCE_ID = "tsetmc_cdn_unofficial"
    def market_watch(self):
        return [{"insCode": "UNIT-100", "lVal18AFC": "آزمون", "lVal30": "شرکت آزمون"}]
    def instrument_info(self, code): return {"insCode": code, "zTitad": 1000}
    def quote(self, code): return {"insCode": code, "pClosing": 1234, "qTotCap": 123400}
    def daily_history(self, code, top): return [{"dEven": 14050101, "pClosing": 1200}]
    def client_type(self, code): return {"buy_I_Volume": 10}
    def shareholders(self, code): return []

class UnitProvenanceTests(unittest.TestCase):
    def test_unknown_quote_and_history_units_remain_null(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = Database(root / "central.sqlite3")
            service = DataService(db, FakeTsetmc())
            service.initialize()
            service.register_default_sources()
            service.collect_market_watch()
            service.collect_symbol_history("UNIT-100")
            rows = db.execute("SELECT observation_type,currency_unit FROM market_observations WHERE observation_type IN ('quote','daily_history')")
            self.assertTrue(rows)
            self.assertTrue(all(row["currency_unit"] is None for row in rows))

if __name__ == "__main__": unittest.main()
