from pathlib import Path
from datetime import datetime
import ast
import shutil

ROOT = Path.cwd()
ENGINE = ROOT / "src/technical_analysis/engine.py"
INIT = ROOT / "src/technical_analysis/__init__.py"
TESTS = ROOT / "tests/test_technical_analysis.py"

MARKER = "BEHZAD_PHASE_03_6_EXECUTION_TASKS"

for path in (ENGINE, INIT, TESTS):
    if not path.is_file():
        raise SystemExit(f"STOP: missing file: {path}")

engine = ENGINE.read_text(encoding="utf-8")
init = INIT.read_text(encoding="utf-8")
tests = TESTS.read_text(encoding="utf-8")

if MARKER in engine or "test_phase_03_6_" in tests:
    raise SystemExit("STOP: Phase 03.6 already appears installed.")

tree = ast.parse(engine)

analyze_nodes = [
    node for node in tree.body
    if isinstance(node, ast.FunctionDef)
    and node.name == "analyze_price_action"
]

if len(analyze_nodes) != 1:
    raise SystemExit("STOP: analyze_price_action missing or ambiguous.")

if "phase_035_price_cycles" not in engine:
    raise SystemExit("STOP: Phase 03.5 integration not found.")

if "    return result" not in engine:
    raise SystemExit("STOP: analysis return anchor not found.")

if "class TechnicalAnalysisTests" not in tests:
    raise SystemExit("STOP: test class missing.")

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

for path in (ENGINE, INIT, TESTS):
    backup = path.with_name(path.name + ".pre_036_" + stamp)
    shutil.copy2(path, backup)
    print("BACKUP:", backup.relative_to(ROOT))


function_source = r'''

# BEHZAD_PHASE_03_6_EXECUTION_TASKS

def phase_036_execution_tasks(
    analysis,
    close,
    volume=None,
    indicator_results=None
):
    """
    Consolidated execution checklist for technical analysis.
    Descriptive and evidence-based; never emits trading signals.
    """
    c = _series(close, "close")

    if not isinstance(analysis, dict):
        raise TechnicalAnalysisInputError(
            "analysis must be a dictionary"
        )

    if volume is not None:
        v = _series(volume, "volume")
        if len(v) != len(c):
            raise TechnicalAnalysisInputError(
                "volume length must match close"
            )
        if any(value < 0 for value in v):
            raise TechnicalAnalysisInputError(
                "volume cannot be negative"
            )

    if indicator_results is not None and not isinstance(
        indicator_results, dict
    ):
        raise TechnicalAnalysisInputError(
            "indicator_results must be a dictionary or None"
        )

    tasks = []

    def add(number, name, status, source, evidence=None, limitation=None):
        item = {
            "task": number,
            "name": name,
            "status": status,
            "source": source,
            "evidence": evidence,
        }
        if limitation:
            item["limitation"] = limitation
        tasks.append(item)

    def source_status(value, key="status"):
        if value is None:
            return "unavailable"
        if isinstance(value, dict):
            return value.get(key, "available")
        return "available"

    # 1. Main, medium-term and short-term trend
    trend = analysis.get("trend_analysis")
    add(
        1,
        "primary_medium_short_term_trend",
        source_status(trend),
        "trend_analysis",
        trend,
        "Trend classification depends on available price history."
    )

    # 2. Support and resistance
    zones = analysis.get("support_resistance")
    add(
        2,
        "support_and_resistance",
        source_status(zones),
        "support_resistance",
        zones
    )

    # 3. Trend change
    structure_events = analysis.get("market_structure_events")
    change_events = []
    if isinstance(structure_events, dict):
        change_events = [
            event for event in structure_events.get("events", [])
            if isinstance(event, dict)
            and str(event.get("event", "")).upper() in (
                "CHOCH", "CHANGE_OF_CHARACTER",
                "TREND_CHANGE", "STRUCTURE_CHANGE"
            )
        ]

    add(
        3,
        "trend_change_detection",
        (
            "detected" if change_events else
            "not_detected"
            if isinstance(structure_events, dict)
            else "unavailable"
        ),
        "market_structure_events",
        change_events
    )

    # 4. Chart and candlestick patterns
    patterns = {
        "chart_patterns": analysis.get("chart_patterns"),
        "candlestick_analysis": analysis.get("candlestick_analysis"),
        "candlestick_patterns": analysis.get("candlestick_patterns"),
        "elliott_wave_analysis": analysis.get("elliott_wave_analysis"),
        "harmonic_pattern_analysis": analysis.get("harmonic_pattern_analysis"),
    }
    pattern_available = any(value is not None for value in patterns.values())
    add(
        4,
        "price_and_candlestick_patterns",
        "available" if pattern_available else "unavailable",
        "pattern_analysis_outputs",
        patterns
    )

    # 5. Volume analysis
    vpa = analysis.get("volume_price_analysis")
    add(
        5,
        "volume_analysis",
        source_status(vpa),
        "volume_price_analysis",
        vpa,
        "Real volume data is required; OHLC alone is insufficient."
    )

    # 6. Indicator calculations
    indicators = indicator_results
    add(
        6,
        "indicator_calculations",
        "available" if indicators is not None else "unavailable",
        "explicit_indicator_results",
        indicators,
        "No indicator values are fabricated when results are not supplied."
    )

    # 7. Divergence
    divergence = analysis.get("divergence_analysis")
    add(
        7,
        "divergence_analysis",
        source_status(divergence),
        "divergence_analysis",
        divergence,
        "Requires an explicitly supplied comparison series."
    )

    # 8. Trend strength and momentum
    momentum = None
    if isinstance(indicators, dict):
        momentum = indicators.get("momentum")
    trend_strength = {
        "trend_analysis": trend,
        "momentum": momentum,
    }
    strength_status = (
        "available" if trend is not None and momentum is not None
        else "partial" if trend is not None or momentum is not None
        else "unavailable"
    )
    add(
        8,
        "trend_strength_and_momentum",
        strength_status,
        "trend_analysis_and_indicator_results",
        trend_strength
    )

    # 9. Volatility: population standard deviation of close-to-close returns
    returns = []
    for previous, current in zip(c, c[1:]):
        if previous != 0:
            returns.append((current / previous) - 1.0)

    if len(returns) >= 2:
        average = sum(returns) / len(returns)
        variance = sum(
            (value - average) ** 2 for value in returns
        ) / len(returns)
        volatility = {
            "method": "population_stddev_of_close_returns",
            "observations": len(returns),
            "value": math.sqrt(variance),
            "unit": "decimal_return_per_observation",
        }
        volatility_status = "calculated"
    else:
        volatility = None
        volatility_status = "insufficient_data"

    add(
        9,
        "price_volatility",
        volatility_status,
        "close_series",
        volatility,
        "This is descriptive realized volatility, not an implied-volatility measure."
    )

    # 10. Breakouts and failed breakouts
    breakout = {
        "breakouts": analysis.get("breakout_analysis"),
        "false_breakouts": analysis.get("false_breakout_analysis"),
    }
    breakout_status = (
        "available"
        if any(value is not None for value in breakout.values())
        else "unavailable"
    )
    add(
        10,
        "breakouts_and_failed_breakouts",
        breakout_status,
        "breakout_analysis_and_false_breakout_analysis",
        breakout
    )

    # 11. Multi-timeframe analysis
    multi = analysis.get("multi_timeframe_analysis")
    add(
        11,
        "multi_timeframe_analysis",
        source_status(multi),
        "explicit_timeframe_inputs",
        multi,
        "No timeframe is synthetically resampled."
    )

    # 12. Price gaps and market structure
    gaps_structure = {
        "gaps": analysis.get("gaps"),
        "market_structure": analysis.get("market_structure"),
        "market_structure_events": structure_events,
        "fair_value_gaps": analysis.get("fair_value_gaps"),
        "liquidity_analysis": analysis.get("liquidity_analysis"),
    }
    gaps_status = (
        "available"
        if any(value is not None for value in gaps_structure.values())
        else "unavailable"
    )
    add(
        12,
        "price_gaps_and_market_structure",
        gaps_status,
        "price_action_and_phase_03_4_outputs",
        gaps_structure
    )

    # 13. Distance from moving averages
    distances = None
    if isinstance(indicators, dict):
        distances = indicators.get("moving_average_distances")
    add(
        13,
        "distance_from_moving_averages",
        "available" if distances is not None else "unavailable",
        "explicit_moving_average_distance_results",
        distances,
        "Requires explicit moving-average values or distance calculations."
    )

    # 14. Price behavior around important zones
    zone_behavior = analysis.get("price_zone_behavior")
    add(
        14,
        "price_behavior_at_important_zones",
        "available" if zone_behavior is not None else "unavailable",
        "explicit_price_zone_behavior",
        zone_behavior,
        "Support/resistance zones alone do not prove a reaction or retest."
    )

    # 15. Overbought and oversold
    overbought = None
    if isinstance(indicators, dict):
        overbought = indicators.get("overbought_oversold")
    add(
        15,
        "overbought_oversold_assessment",
        "available" if overbought is not None else "unavailable",
        "explicit_indicator_results",
        overbought,
        "No fixed threshold is assumed without an indicator result."
    )

    # 16. Indicator convergence
    convergence = analysis.get("convergence_analysis")
    add(
        16,
        "indicator_convergence",
        source_status(convergence),
        "convergence_analysis",
        convergence
    )

    # 17. Conflicting signals
    conflicts = None
    if isinstance(indicators, dict):
        conflicts = indicators.get("conflicting_signals")
    add(
        17,
        "conflicting_signal_review",
        "available" if conflicts is not None else "not_assessed",
        "explicit_conflict_analysis",
        conflicts,
        "Conflicts are not inferred from unrelated or missing indicators."
    )

    # 18. Evidence and reasoning record
    evidence = []
    for task in tasks:
        evidence.append({
            "task": task["task"],
            "name": task["name"],
            "status": task["status"],
            "source": task["source"],
            "evidence_present": task["evidence"] is not None,
        })

    add(
        18,
        "analysis_evidence_and_reasoning_log",
        "recorded",
        "phase_03_6_task_results",
        evidence
    )

    return {
        "status": "calculated",
        "task_count": len(tasks),
        "completed_or_assessed": sum(
            item["status"] in (
                "available", "calculated", "detected",
                "not_detected", "recorded"
            )
            for item in tasks
        ),
        "unavailable_or_partial": sum(
            item["status"] in (
                "unavailable", "partial", "not_assessed",
                "insufficient_data"
            )
            for item in tasks
        ),
        "tasks": tasks,
        "trading_signal": False,
    }
'''

# Insert the new function after all existing engine functions.
engine_new = engine.rstrip() + "\n\n" + MARKER + "\n" + function_source

# Find the final return inside analyze_price_action and insert the integration.
tree_new = ast.parse(engine_new)
analyze = [
    node for node in tree_new.body
    if isinstance(node, ast.FunctionDef)
    and node.name == "analyze_price_action"
][0]

returns = [
    node for node in ast.walk(analyze)
    if isinstance(node, ast.Return)
]
if not returns:
    raise SystemExit("STOP: analyze_price_action has no return.")

final_return = max(returns, key=lambda node: node.lineno)

lines = engine_new.splitlines()
insert_at = final_return.lineno - 1

integration = (
    '    result["technical_execution_tasks"] = '
    'phase_036_execution_tasks(result, c, v)\n'
)

if "technical_execution_tasks" in engine_new:
    raise SystemExit("STOP: execution task integration already exists.")

lines.insert(insert_at, integration.rstrip())
engine_new = "\n".join(lines) + "\n"

# Package exports
if "phase_036_execution_tasks" in init:
    raise SystemExit("STOP: Phase 03.6 export already exists.")

init_new = init.rstrip() + '''

from .engine import phase_036_execution_tasks

if "phase_036_execution_tasks" not in __all__:
    __all__.append("phase_036_execution_tasks")
''' + "\n"

# Tests
test_block = r'''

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
'''

anchor = '\n\nif __name__=="__main__": unittest.main()'
if tests.count(anchor) != 1:
    raise SystemExit("STOP: test insertion anchor missing or ambiguous.")

if "test_phase_03_6_" in tests:
    raise SystemExit("STOP: Phase 03.6 tests already exist.")

tests_new = tests.replace(anchor, test_block + anchor, 1)

# Syntax validation before writing.
ast.parse(engine_new)
ast.parse(init_new)
ast.parse(tests_new)

ENGINE.write_text(engine_new, encoding="utf-8")
INIT.write_text(init_new, encoding="utf-8")
TESTS.write_text(tests_new, encoding="utf-8")

print("\nPHASE 03.6 SOURCE INTEGRATED")
print("UPDATED:", ENGINE.relative_to(ROOT))
print("UPDATED:", INIT.relative_to(ROOT))
print("UPDATED:", TESTS.relative_to(ROOT))
print("NO NEW PROJECT SOURCE FILES")
print("NO DATABASE MIGRATION")
print("NO NEW DATABASE")
print("PHASE 03.6 INSTALLATION COMPLETE")
