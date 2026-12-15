import unittest
from src.technical_analysis.engine import (
    analyze_price_action, candlestick_patterns, fibonacci_levels,
    market_structure, price_gaps, validate_ohlcv, TechnicalAnalysisInputError,
    trend_analysis, price_action_context, multi_timeframe_analysis,
    relative_chart_strength, chart_pattern_analysis, candlestick_analysis, elliott_wave_analysis, harmonic_pattern_analysis,
    support_resistance_analysis, breakout_analysis, false_breakout_analysis,
    pullback_analysis, fibonacci_analysis, gann_analysis,
    andrews_pitchfork_analysis, price_channel_analysis
)

class TechnicalAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.o=[10,11,12,11,10,11,12,13,12,14,15,14,16,17,16]
        self.h=[12,13,13,12,11,13,14,14,13,15,16,15,17,18,17]
        self.l=[9,10,11,10,9,10,11,12,11,13,14,13,15,16,15]
        self.c=[11,12,11.5,10.5,10,12,13,12.5,12,14.5,15.5,14,16.5,17,16.5]
    def test_ohlc_validation(self):
        with self.assertRaises(TechnicalAnalysisInputError):
            validate_ohlcv([10],[9],[8],[10])
    def test_mismatched_lengths(self):
        with self.assertRaises(TechnicalAnalysisInputError):
            validate_ohlcv([1,2],[2],[0,1],[1,2])
    def test_swing_structure(self):
        r=market_structure(self.h,self.l,1,1)
        self.assertIn("structure",r)
        self.assertTrue(all("label" in x for x in r["swing_highs"]))
    def test_patterns_return_descriptors(self):
        r=candlestick_patterns(self.o,self.h,self.l,self.c)
        self.assertIsInstance(r,list)
        self.assertTrue(all("pattern" in x and "index" in x for x in r))
    def test_fibonacci_levels(self):
        r=fibonacci_levels(100,200)
        self.assertAlmostEqual(r["0.5"],150)
    def test_invalid_fibonacci(self):
        with self.assertRaises(TechnicalAnalysisInputError): fibonacci_levels(200,100)
    def test_gap_detection(self):
        o=[10,13]; h=[12,15]; l=[9,13]; c=[11,14]
        self.assertEqual(price_gaps(o,h,l,c)[0]["type"],"up_gap")
    def test_full_analysis_no_signal(self):
        r=analyze_price_action(self.o,self.h,self.l,self.c,[100]*len(self.c),1,1)
        self.assertFalse(r["trading_signal"])
        self.assertEqual(r["data_points"],len(self.c))
    def test_negative_volume_rejected(self):
        with self.assertRaises(TechnicalAnalysisInputError):
            analyze_price_action(self.o,self.h,self.l,self.c,[-1]*len(self.c))


    def test_phase_03_2_chart_patterns_contract(self):
        r = chart_pattern_analysis(self.h, self.l, 1, 1)
        self.assertIn(r["status"], ("calculated", "no_candidate_detected", "insufficient_data"))
        self.assertIsInstance(r["patterns"], list)
        self.assertFalse(r.get("trading_signal", False))

    def test_phase_03_2_candlestick_analysis(self):
        r = candlestick_analysis(self.o, self.h, self.l, self.c)
        self.assertEqual(r["data_points"], len(self.c))
        self.assertIsInstance(r["patterns"], list)
        self.assertTrue(all("pattern" in x and "index" in x for x in r["patterns"]))

    def test_phase_03_2_elliott_insufficient_data(self):
        r = elliott_wave_analysis(self.h[:5], self.l[:5], 1, 1)
        self.assertEqual(r["status"], "insufficient_data")

    def test_phase_03_2_elliott_contract(self):
        r = elliott_wave_analysis(self.h, self.l, 1, 1)
        self.assertIn("status", r)
        self.assertIn("pivot_count", r)
        self.assertFalse(r.get("trading_signal", False))

    def test_phase_03_2_harmonic_insufficient_data(self):
        r = harmonic_pattern_analysis(self.h[:4], self.l[:4], 1, 1)
        self.assertEqual(r["status"], "insufficient_data")

    def test_phase_03_2_harmonic_contract(self):
        r = harmonic_pattern_analysis(self.h, self.l, 1, 1)
        self.assertIn("status", r)
        self.assertIn("patterns", r)

    def test_phase_03_2_integrated_outputs(self):
        r = analyze_price_action(self.o, self.h, self.l, self.c, left=1, right=1)
        for key in ("chart_patterns", "candlestick_analysis",
                    "elliott_wave_analysis", "harmonic_pattern_analysis"):
            self.assertIn(key, r)

    def test_phase_03_2_reject_invalid_tolerance(self):
        with self.assertRaises(TechnicalAnalysisInputError):
            chart_pattern_analysis(self.h, self.l, tolerance=0)
        with self.assertRaises(TechnicalAnalysisInputError):
            harmonic_pattern_analysis(self.h, self.l, tolerance=0.5)


    def test_phase_03_3_support_resistance(self):
        r = support_resistance_analysis(self.h, self.l, self.c, 1, 1)
        self.assertIn("zones", r)
        self.assertIn("status", r)

    def test_phase_03_3_breakout_contract(self):
        zones = [{"lower": 10, "upper": 10, "center": 10}]
        r = breakout_analysis([9, 11, 12, 8], zones)
        self.assertEqual(len(r["events"]), 2)
        self.assertEqual(r["events"][0]["direction"], "upward")
        self.assertEqual(r["events"][1]["direction"], "downward")

    def test_phase_03_3_false_breakout(self):
        events = [{"index": 1, "direction": "upward", "level": 10}]
        r = false_breakout_analysis([9, 11, 9, 8], events)
        self.assertEqual(r["results"][0]["status"], "false_breakout")

    def test_phase_03_3_pullback(self):
        events = [{"index": 1, "direction": "upward", "level": 10}]
        r = pullback_analysis(
            [9, 12, 10.2, 11], [8, 11, 9.9, 10.5],
            [9, 11, 10.5, 11], events, tolerance=0.02
        )
        self.assertIn(
            r["results"][0]["status"],
            ("confirmed_retest", "retest_candidate", "no_retest_detected")
        )

    def test_phase_03_3_fibonacci(self):
        r = fibonacci_analysis(self.h, self.l, 1, 1)
        self.assertIn("status", r)
        self.assertIn("levels", r)

    def test_phase_03_3_gann(self):
        r = gann_analysis([10, 11, 12, 13], price_per_bar=1)
        self.assertEqual(r["status"], "calculated")
        self.assertTrue(r["scale_is_assumption"])

    def test_phase_03_3_andrews_pitchfork(self):
        r = andrews_pitchfork_analysis(self.h, self.l, 1, 1)
        self.assertIn("status", r)

    def test_phase_03_3_price_channel(self):
        r = price_channel_analysis(self.h, self.l, self.c, period=3)
        self.assertEqual(r["values"][0]["status"], "insufficient_history")
        self.assertEqual(r["values"][-1]["status"], "calculated")

    def test_phase_03_3_integrated_outputs(self):
        r = analyze_price_action(
            self.o, self.h, self.l, self.c, left=1, right=1
        )
        for key in (
            "support_resistance", "breakout_analysis",
            "false_breakout_analysis", "pullback_analysis",
            "fibonacci_analysis", "gann_analysis",
            "andrews_pitchfork", "price_channels",
        ):
            self.assertIn(key, r)

    def test_phase_03_3_invalid_parameters(self):
        with self.assertRaises(TechnicalAnalysisInputError):
            price_channel_analysis(self.h, self.l, self.c, period=1)
        with self.assertRaises(TechnicalAnalysisInputError):
            gann_analysis(self.c, price_per_bar=0)



    def test_phase_03_4_integrated_outputs(self):
        r = analyze_price_action(
            self.o, self.h, self.l, self.c,
            left=1, right=1
        )

        for key in (
            "market_structure_events",
            "supply_demand_zones",
            "fair_value_gaps",
            "liquidity_analysis",
            "order_blocks"
        ):
            self.assertIn(key, r)

        self.assertFalse(r["trading_signal"])

    def test_phase_03_4_fvg_detection(self):
        from src.technical_analysis.engine import (
            phase_034_fair_value_gaps
        )

        r = phase_034_fair_value_gaps(
            [10, 11, 13],
            [11, 12, 14],
            [9, 10, 13],
            [10, 11, 13.5]
        )

        self.assertEqual(
            r["gaps"][0]["type"],
            "bullish"
        )

    def test_phase_03_4_liquidity_pools(self):
        from src.technical_analysis.engine import (
            phase_034_liquidity_analysis
        )

        h = [10, 12, 11, 12, 10, 11, 13, 11, 10]
        l = [8, 9, 8, 9, 7, 8, 9, 8, 7]
        c = [9, 11, 10, 11, 8, 10, 12, 10, 8]

        r = phase_034_liquidity_analysis(
            h, l, c, 1, 1, 0.01
        )

        self.assertIn("buy_side_liquidity", r)
        self.assertIn("sell_side_liquidity", r)

    def test_phase_03_4_structure_event_contract(self):
        from src.technical_analysis.engine import (
            phase_034_structure_events
        )

        r = phase_034_structure_events(
            self.h, self.l, self.c, 1, 1
        )

        self.assertIn("events", r)
        self.assertIn("final_bias", r)
        self.assertFalse(r["trading_signal"])

    def test_phase_03_4_invalid_liquidity_tolerance(self):
        from src.technical_analysis.engine import (
            phase_034_liquidity_analysis
        )

        with self.assertRaises(TechnicalAnalysisInputError):
            phase_034_liquidity_analysis(
                self.h, self.l, self.c, 1, 1, -0.1
            )

    def test_phase_03_4_order_block_contract(self):
        from src.technical_analysis.engine import (
            phase_034_order_blocks
        )

        events = {
            "events": [{
                "index": 4,
                "direction": "upward",
                "event": "BOS"
            }]
        }

        r = phase_034_order_blocks(
            self.o, self.h, self.l, self.c, events
        )

        self.assertIn(
            r["status"],
            ("calculated", "no_candidate_detected")
        )
        self.assertIsInstance(r["blocks"], list)


    def test_phase_03_5_vpa_requires_volume(self):
        from src.technical_analysis.engine import phase_035_volume_price_analysis
        r = phase_035_volume_price_analysis(
            self.o, self.h, self.l, self.c
        )
        self.assertEqual(r["status"], "unavailable")

    def test_phase_03_5_vpa_calculates_with_volume(self):
        from src.technical_analysis.engine import phase_035_volume_price_analysis
        r = phase_035_volume_price_analysis(
            self.o, self.h, self.l, self.c,
            [100, 110, 90, 120, 130, 100, 150, 140,
             160, 170, 180, 130, 190, 200, 210]
        )
        self.assertEqual(r["status"], "calculated")
        self.assertEqual(len(r["observations"]), len(self.c))

    def test_phase_03_5_divergence_contract(self):
        from src.technical_analysis.engine import phase_035_divergence_analysis
        r = phase_035_divergence_analysis(
            [10, 9, 8, 9, 10, 8, 9, 10, 11],
            [5, 4, 3, 4, 5, 4, 5, 6, 7], 1, 1
        )
        self.assertIn(r["status"], (
            "calculated", "no_divergence_detected", "insufficient_data"
        ))

    def test_phase_03_5_convergence_contract(self):
        from src.technical_analysis.engine import phase_035_convergence_analysis
        r = phase_035_convergence_analysis(
            self.c, [x * 2 for x in self.c], 1, 1
        )
        self.assertIn(r["status"], ("calculated", "insufficient_data"))

    def test_phase_03_5_cycle_contract(self):
        from src.technical_analysis.engine import phase_035_price_cycles
        values = [
            10, 8, 9, 11, 13, 12, 10, 8, 9, 12,
            14, 12, 10, 7, 9, 12, 15, 13, 11, 8,
            10, 13, 15
        ]
        r = phase_035_price_cycles(values, 1, 1)
        self.assertIn(r["status"], (
            "calculated", "insufficient_cycle_history"
        ))

    def test_phase_03_5_comparison_length_validation(self):
        from src.technical_analysis.engine import (
            phase_035_divergence_analysis,
            phase_035_convergence_analysis
        )
        with self.assertRaises(TechnicalAnalysisInputError):
            phase_035_divergence_analysis([1, 2, 3], [1, 2], 1, 1)
        with self.assertRaises(TechnicalAnalysisInputError):
            phase_035_convergence_analysis([1, 2, 3], [1, 2], 1, 1)

    def test_phase_03_5_integrated_outputs(self):
        r = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1
        )
        for key in (
            "volume_price_analysis", "divergence_analysis",
            "convergence_analysis", "price_cycles"
        ):
            self.assertIn(key, r)
        self.assertEqual(r["divergence_analysis"]["status"], "unavailable")
        self.assertFalse(r["trading_signal"])

    def test_phase_03_5_integrated_comparison(self):
        r = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1,
            comparison_series=[x * 1.5 for x in self.c]
        )
        self.assertNotEqual(r["divergence_analysis"]["status"], "unavailable")
        self.assertNotEqual(r["convergence_analysis"]["status"], "unavailable")


    def test_phase_03_6_execution_task_count(self):
        result = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1
        )
        tasks = result["technical_execution_tasks"]
        self.assertEqual(tasks["task_count"], 18)
        self.assertEqual(
            [item["task"] for item in tasks["tasks"]],
            list(range(1, 19))
        )
        self.assertFalse(tasks["trading_signal"])

    def test_phase_03_6_execution_task_names(self):
        result = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1
        )
        names = [
            item["name"]
            for item in result["technical_execution_tasks"]["tasks"]
        ]
        self.assertIn("price_volatility", names)
        self.assertIn("analysis_evidence_and_reasoning_log", names)

    def test_phase_03_6_missing_indicator_data_not_fabricated(self):
        result = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1
        )
        tasks = result["technical_execution_tasks"]["tasks"]
        indicator_task = next(
            item for item in tasks if item["task"] == 6
        )
        self.assertEqual(indicator_task["status"], "unavailable")

    def test_phase_03_6_volatility_calculated(self):
        result = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1
        )
        tasks = result["technical_execution_tasks"]["tasks"]
        volatility_task = next(
            item for item in tasks if item["task"] == 9
        )
        self.assertEqual(volatility_task["status"], "calculated")
        self.assertGreaterEqual(
            volatility_task["evidence"]["value"], 0
        )

    def test_phase_03_6_direct_indicator_input(self):
        from src.technical_analysis.engine import (
            phase_036_execution_tasks
        )
        result = analyze_price_action(
            self.o, self.h, self.l, self.c,
            [100] * len(self.c), 1, 1
        )
        report = phase_036_execution_tasks(
            result,
            self.c,
            [100] * len(self.c),
            indicator_results={
                "momentum": {"status": "calculated"},
                "moving_average_distances": {"status": "calculated"},
                "overbought_oversold": {"status": "calculated"},
                "conflicting_signals": [],
            }
        )
        self.assertEqual(report["task_count"], 18)
        self.assertEqual(report["tasks"][5]["status"], "available")
        self.assertEqual(report["tasks"][12]["status"], "available")
        self.assertEqual(report["tasks"][14]["status"], "available")

    def test_phase_03_6_invalid_close_rejected(self):
        from src.technical_analysis.engine import (
            phase_036_execution_tasks
        )
        with self.assertRaises(TechnicalAnalysisInputError):
            phase_036_execution_tasks({}, [1, float("nan")])


if __name__=="__main__": unittest.main()
