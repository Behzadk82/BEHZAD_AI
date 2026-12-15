import tempfile
import unittest

from pathlib import Path

from src.market_intelligence import microstructure as m
from src.market_intelligence import industry as i
from src.market_intelligence import events as e
from src.market_intelligence.service import MarketIntelligenceService
from src.core.database import Database


class MicrostructureTests(unittest.TestCase):

    def setUp(self):
        self.bids = [(99, 10), (98, 20), (97, 30)]
        self.asks = [(101, 12), (102, 18), (103, 25)]

    def test_book_and_spread(self):
        self.assertTrue(m.validate_order_book(
            self.bids, self.asks
        )["valid"])

        self.assertEqual(
            m.bid_ask_spread(self.bids, self.asks), 2
        )

        self.assertEqual(
            m.midpoint_price(self.bids, self.asks), 100
        )

    def test_depth_and_imbalance(self):
        self.assertEqual(
            m.depth_by_side(self.bids, 2), 30
        )

        self.assertIsNotNone(
            m.order_book_imbalance(self.bids, self.asks)
        )

        self.assertIsNotNone(
            m.microprice(self.bids, self.asks)
        )

    def test_trades_and_execution(self):
        trades = [
            {"price": 100, "quantity": 5, "side": "buy"},
            {"price": 101, "quantity": 3, "side": "sell"}
        ]

        self.assertAlmostEqual(m.vwap(trades), 100.375)

        self.assertEqual(
            m.trade_imbalance(trades)["buy_volume"], 5
        )

        self.assertGreater(
            m.slippage(100, 101)["bps"], 0
        )

        self.assertGreater(
            m.execution_shortfall(100, [101], [5])["shortfall"], 0
        )

    def test_profiles(self):
        trades = [
            {"price": 100, "quantity": 5},
            {"price": 101, "quantity": 10}
        ]

        profile = m.volume_profile(trades, 1)

        self.assertEqual(m.point_of_control(profile), 101)
        self.assertEqual(
            m.market_profile(trades, 1)["total_volume"], 15
        )

    def test_validation(self):
        with self.assertRaises(ValueError):
            m.validate_order_book([(101, 1)], [(100, 1)])

        self.assertFalse(
            m.hidden_liquidity_status(False)["available"]
        )


class IndustryTests(unittest.TestCase):

    def test_porter_and_lifecycle(self):
        result = i.porter_five_forces(
            new_entrants=2,
            supplier_power=3
        )

        self.assertEqual(result["coverage"], .4)

        self.assertEqual(
            i.industry_lifecycle("growth")["stage"], "growth"
        )

    def test_frameworks(self):
        self.assertEqual(
            i.swot(strengths=["brand"])["strengths"],
            ["brand"]
        )

        self.assertIn("legal", i.pestel(legal=["rule"]))

        self.assertEqual(
            len(i.value_chain({"primary": ["sales"]})["primary"]),
            1
        )

    def test_company_metrics(self):
        self.assertAlmostEqual(i.market_share(20, 100), .2)
        self.assertAlmostEqual(i.capacity_utilization(80, 100), .8)
        self.assertAlmostEqual(i.export_share(25, 100), .25)
        self.assertGreater(i.concentration_hhi([50, 50]), 0)

    def test_peers_and_projects(self):
        result = i.peer_comparison(
            {"margin": .2},
            [{"margin": .1}, {"margin": .3}],
            ["margin"]
        )

        self.assertAlmostEqual(
            result["margin"]["peer_mean"], .2
        )

        self.assertEqual(
            len(i.development_pipeline([{"name": "P"}])), 1
        )


class EventTests(unittest.TestCase):

    def test_normalize_and_classify(self):
        event = e.normalize_event({
            "event_id": "E1",
            "timestamp": "2026-01-01",
            "event_type": "capital_increase",
            "subject_key": "ABC"
        })

        self.assertEqual(
            event["event_type"], "capital_increase"
        )

        self.assertIn(
            "capital_increase",
            e.classify_event("افزایش سرمایه")
        )

    def test_surprise_and_reaction(self):
        self.assertEqual(
            e.expectation_surprise(10, 12)["surprise"], 2
        )

        self.assertAlmostEqual(
            e.event_reaction(110, 100)["return"], .1
        )

    def test_event_study(self):
        result = e.event_study(
            [.02, .03, -.01],
            [.01, .01, .01],
            [1],
            1,
            1
        )

        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0]["car"], .01)

    def test_calendar_and_source(self):
        events = [{
            "event_id": "E1",
            "timestamp": "2026-01-01",
            "event_type": "other",
            "source_quality": "official"
        }]

        self.assertEqual(len(e.event_calendar(events)), 1)

        self.assertEqual(
            e.source_reliability(events[0])["score"], 1.0
        )


class PersistenceTests(unittest.TestCase):

    def test_central_database_storage(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            schema = root / "schema"
            schema.mkdir()

            migration = (
                Path(__file__).resolve().parents[1]
                / "database/schema/0007_market_industry_events.sql"
            )

            (schema / "0007_market_industry_events.sql").write_text(
                migration.read_text(encoding="utf-8"),
                encoding="utf-8"
            )

            db = Database(root / "central.sqlite3")
            db.initialize(schema)

            service = MarketIntelligenceService(db)

            service.save(
                "event",
                "ABC",
                "event_record",
                {"event_id": "E1"}
            )

            rows = service.history("event", "ABC")

            self.assertEqual(
                rows[0]["payload"]["event_id"], "E1"
            )


if __name__ == "__main__":
    unittest.main()
