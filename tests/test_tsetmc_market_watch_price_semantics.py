import json
import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.data.service import DataService
from src.data.providers import TsetmcProvider


class TsetmcMarketWatchPriceSemanticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "market.sqlite3")
        self.db.initialize(Path(__file__).resolve().parents[1] / "database" / "schema")
        self.service = DataService(db=self.db)
        self.service.register_default_sources()
        self.service._upsert_instrument(
            {"insCode": "INS-MW", "lva": "TEST", "lvc": "Test instrument"},
            TsetmcProvider.SOURCE_ID,
        )

    def tearDown(self):
        self.temp.cleanup()

    def _normalized(self, payload):
        result = self.service._persist_market_data_records(
            "market_watch", [("INS-MW", payload)]
        )
        self.assertEqual(result["inserted"], 1)
        row = self.db.execute(
            "SELECT normalized_json FROM market_data_records WHERE batch_id=?",
            (result["batch_id"],),
        )[0]
        return json.loads(row["normalized_json"])

    def test_price_limits_are_not_used_as_traded_high_or_low(self):
        normalized = self._normalized({
            "pMax": 500000,
            "pMin": 1,
            "pcl": 76260,
            "pdv": 75650,
        })

        self.assertIsNone(normalized["high_price"])
        self.assertIsNone(normalized["low_price"])
        self.assertEqual(
            normalized["normalization_version"], "tsetmc_quote_alias_v2"
        )

    def test_traded_high_and_low_take_precedence_over_price_limits(self):
        normalized = self._normalized({
            "pMax": 500000,
            "pMin": 1,
            "pmx": 78511,
            "pmn": 74555,
        })

        self.assertEqual(normalized["high_price"], 78511)
        self.assertEqual(normalized["low_price"], 74555)


if __name__ == "__main__":
    unittest.main()
