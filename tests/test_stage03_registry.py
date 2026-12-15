import json
from pathlib import Path
import unittest
from src.technical_analysis.catalog import (
    CAPABILITY_REGISTRY, OUTPUT_CAPABILITY_IDS, ACCEPTANCE_REQUIREMENTS,
)
from src.technical_analysis.engine import analyze_price_action


class Stage03RegistryTests(unittest.TestCase):
    def setUp(self):
        fixture = json.loads((Path(__file__).parent / "fixtures" / "stage03_labeled_fixture.json").read_text(encoding="utf-8"))
        self.fixture = fixture
        self.high = fixture["high"]
        self.low = fixture["low"]
        self.open_ = [x + 0.5 for x in self.low]
        self.close = fixture["close"]
        self.volume = [100 + i for i in range(len(self.close))]

    def test_capability_ids_are_unique(self):
        ids = [x["capability_id"] for x in CAPABILITY_REGISTRY]
        self.assertEqual(len(ids), len(set(ids)))

    def test_output_keys_are_unique(self):
        keys = [x["output_key"] for x in CAPABILITY_REGISTRY]
        self.assertEqual(len(keys), len(set(keys)))

    def test_each_capability_has_independent_acceptance_reference(self):
        for item in CAPABILITY_REGISTRY:
            self.assertTrue(item["capability_id"].startswith("P03-CAP-"))
            self.assertTrue(item["acceptance_test"].startswith("tests/"))
            self.assertTrue(item["limitation"])

    def test_all_integrated_outputs_have_registry_ids(self):
        result = analyze_price_action(
            self.open_, self.high, self.low, self.close, self.volume,
            left=1, right=1, short_window=2, medium_window=3, long_window=4,
            timeframes={"daily": {"close": self.close[:]},
                        "weekly": {"close": self.close[::2]}},
            benchmark_close=[x * 1.01 for x in self.close],
            comparison_series=[x * 1.02 for x in self.close],
        )
        missing = sorted(k for k in result if k in {
            "trend_analysis", "price_action_context", "market_structure",
            "candlestick_patterns", "breaks", "gaps", "multi_timeframe_analysis",
            "relative_chart_strength", "chart_patterns", "candlestick_analysis",
            "elliott_wave_analysis", "harmonic_pattern_analysis", "support_resistance",
            "breakout_analysis", "false_breakout_analysis", "pullback_analysis",
            "fibonacci_analysis", "gann_analysis", "andrews_pitchfork", "price_channels",
            "market_structure_events", "supply_demand_zones", "fair_value_gaps",
            "liquidity_analysis", "order_blocks", "volume_price_analysis", "price_cycles",
            "divergence_analysis", "convergence_analysis", "technical_execution_tasks",
        } and k not in OUTPUT_CAPABILITY_IDS)
        self.assertEqual(missing, [])

    def test_required_acceptance_items_present(self):
        self.assertEqual([x["id"] for x in ACCEPTANCE_REQUIREMENTS], [
            "P03-034", "P03-035", "P03-036", "P03-037", "P03-038", "P03-039", "P03-040"
        ])
        self.assertEqual(ACCEPTANCE_REQUIREMENTS[-1]["status"], "awaiting_source")

    def test_elliott_labeled_fixture(self):
        from src.technical_analysis.engine import elliott_wave_analysis
        result = elliott_wave_analysis(self.high, self.low, 1, 1)
        self.assertEqual(result["status"], "candidate_valid")
        self.assertEqual(result["candidate"]["direction"], "bullish")
        self.assertFalse(result["trading_signal"])

    def test_harmonic_labeled_fixture(self):
        from src.technical_analysis.engine import harmonic_pattern_analysis
        result = harmonic_pattern_analysis(self.high, self.low, 1, 1)
        self.assertEqual(result["status"], "no_harmonic_candidate_detected")
        self.assertFalse(result["trading_signal"])

    def test_gann_labeled_fixture(self):
        from src.technical_analysis.engine import gann_analysis
        result = gann_analysis(self.close, anchor_index=0, price_per_bar=0.5)
        self.assertEqual(result["status"], "calculated")
        self.assertTrue(result["scale_is_assumption"])

    def test_andrews_labeled_fixture(self):
        from src.technical_analysis.engine import andrews_pitchfork_analysis
        result = andrews_pitchfork_analysis(self.high, self.low, 1, 1)
        self.assertEqual(result["status"], "calculated")
        self.assertEqual(len(result["pitchfork"]["pivots"]), 3)

    def test_fixture_is_never_mislabeled_as_real_market_data(self):
        self.assertTrue(self.fixture["not_real_market_data"])
        self.assertEqual(self.fixture["fixture_type"], "synthetic_controlled_unit_test_not_market_data")


if __name__ == "__main__":
    unittest.main()
