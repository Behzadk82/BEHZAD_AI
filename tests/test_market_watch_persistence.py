import json
import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.data.service import DataService


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "schema"


class FakeTsetmcProvider:
    SOURCE_ID = "tsetmc_cdn_unofficial"

    def __init__(self):
        self.last_market_watch_raw = {"marketwatch": []}
        self.rows = [{
            "insCode": "10000000000000001",
            "lva": "نمادآزمایشی",
            "lvc": "شرکت آزمایشی",
            "pcl": 12500,
            "pdv": 12400,
            "hEven": 103015,
        }]

    def market_watch(self):
        self.last_market_watch_raw = {"marketwatch": self.rows}
        return self.rows


class MarketWatchPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "market.sqlite3")
        self.db.initialize(MIGRATIONS)
        self.provider = FakeTsetmcProvider()
        self.service = DataService(db=self.db, tsetmc=self.provider)
        self.service.register_default_sources()

    def tearDown(self):
        self.temp.cleanup()

    def test_market_watch_persists_raw_observation_without_inventing_date(self):
        result = self.service.collect_market_watch()
        self.assertEqual(result["saved"], 1)
        self.assertEqual(result["observations_saved"], 1)
        rows = self.db.execute(
            "SELECT instrument_id, observation_type, observed_at, payload_json "
            "FROM market_observations"
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["instrument_id"], "10000000000000001")
        self.assertEqual(rows[0]["observation_type"], "market_watch")
        self.assertIsNone(rows[0]["observed_at"])
        self.assertEqual(json.loads(rows[0]["payload_json"]), self.provider.rows[0])

    def test_repeated_market_watch_payload_is_idempotent(self):
        first = self.service.collect_market_watch()
        second = self.service.collect_market_watch()
        self.assertEqual(first["observations_saved"], 1)
        self.assertEqual(second["observations_saved"], 0)
        self.assertEqual(second["observations_duplicates"], 1)
        self.assertEqual(
            self.db.execute("SELECT COUNT(*) AS n FROM market_observations")[0]["n"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
