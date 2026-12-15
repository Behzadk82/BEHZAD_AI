# BEHZAD_AI - PHASE 03.5 INSTALLER
# VPA / Divergence / Convergence / Price Cycles

from pathlib import Path
from datetime import datetime
import ast
import shutil
import sys

ROOT = Path.cwd()
ENGINE = ROOT / "src/technical_analysis/engine.py"
INIT = ROOT / "src/technical_analysis/__init__.py"
TESTS = ROOT / "tests/test_technical_analysis.py"

MARKER = "BEHZAD_PHASE_03_5_VOLUME_DIVERGENCE_CYCLES"

for path in (ENGINE, INIT, TESTS):
    if not path.is_file():
        raise SystemExit(f"STOP: missing file: {path}")

engine = ENGINE.read_text(encoding="utf-8")
init = INIT.read_text(encoding="utf-8")
tests = TESTS.read_text(encoding="utf-8")

if MARKER in engine or "test_phase_03_5_" in tests:
    raise SystemExit("STOP: Phase 03.5 appears already installed.")

tree = ast.parse(engine)
functions = {
    n.name for n in tree.body
    if isinstance(n, ast.FunctionDef)
}

required = {
    "_series", "_pivots", "validate_ohlcv",
    "analyze_price_action",
    "phase_034_order_blocks",
}

missing = required - functions
if missing:
    raise SystemExit(f"STOP: missing functions: {sorted(missing)}")

signature_old = (
    "def analyze_price_action(open_,high,low,close,volume=None,"
    "left=2,right=2,timeframes=None,benchmark_close=None,"
    "short_window=20,medium_window=50,long_window=200):"
)

integration_old = '''    result["order_blocks"] = phase_034_order_blocks(
        o, h, l, c,
        result["market_structure_events"]
    )

    return result
'''

if engine.count(signature_old) != 1:
    raise SystemExit("STOP: analysis function signature mismatch.")

if engine.count(integration_old) != 1:
    raise SystemExit("STOP: Phase 03.4 integration anchor mismatch.")

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

for path in (ENGINE, INIT, TESTS):
    backup = path.with_name(path.name + ".pre_035_" + stamp)
    shutil.copy2(path, backup)
    print("BACKUP:", backup.relative_to(ROOT))

functions_source = r'''

# BEHZAD_PHASE_03_5_VOLUME_DIVERGENCE_CYCLES

def phase_035_volume_price_analysis(
    open_, high, low, close, volume=None, baseline_period=5
):
    o, h, l, c, v = validate_ohlcv(
        open_, high, low, close, volume
    )

    if (
        not isinstance(baseline_period, int)
        or isinstance(baseline_period, bool)
        or baseline_period < 2
    ):
        raise TechnicalAnalysisInputError(
            "baseline_period must be an integer >= 2"
        )

    if v is None:
        return {
            "status": "unavailable",
            "reason": "volume_data_not_provided",
            "data_points": len(c),
            "observations": [],
            "trading_signal": False,
        }

    observations = []

    for i in range(len(c)):
        spread = h[i] - l[i]
        body = c[i] - o[i]
        previous = v[max(0, i-baseline_period):i]

        if not previous:
            observations.append({
                "index": i,
                "status": "insufficient_volume_history",
                "volume": v[i],
                "relative_volume": None,
                "price_spread": spread,
                "interpretation": "not_assessed",
            })
            continue

        baseline = sum(previous) / len(previous)
        relative = v[i] / baseline if baseline > 0 else None

        if relative is None:
            interpretation = "zero_volume_baseline"
        elif relative >= 1.5:
            interpretation = "volume_expansion"
        elif relative <= 0.5:
            interpretation = "volume_contraction"
        else:
            interpretation = "ordinary_relative_volume"

        observations.append({
            "index": i,
            "status": "calculated",
            "volume": v[i],
            "baseline_volume": baseline,
            "relative_volume": relative,
            "price_spread": spread,
            "body_size": abs(body),
            "price_direction": (
                "up" if body > 0 else
                "down" if body < 0 else "neutral"
            ),
            "interpretation": interpretation,
        })

    return {
        "status": "calculated",
        "method": "rolling_previous_volume_baseline",
        "baseline_period": baseline_period,
        "data_points": len(c),
        "observations": observations,
        "trading_signal": False,
    }


def phase_035_divergence_analysis(
    price, comparison_series, left=2, right=2
):
    p = _series(price, "price")
    x = _series(comparison_series, "comparison_series")

    if len(p) != len(x):
        raise TechnicalAnalysisInputError(
            "price and comparison_series lengths must match"
        )

    lows = _pivots(p, left, right, "low")
    highs = _pivots(p, left, right, "high")

    events = []

    def compare(points, kind):
        pairs = [
            (item["index"], item["price"], x[item["index"]])
            for item in points
        ]

        for a, b in zip(pairs, pairs[1:]):
            dp = b[1] - a[1]
            dx = b[2] - a[2]

            if kind == "low":
                if dp < 0 and dx > 0:
                    label = "regular_bullish_divergence"
                elif dp > 0 and dx < 0:
                    label = "hidden_bullish_divergence"
                else:
                    continue
            else:
                if dp > 0 and dx < 0:
                    label = "regular_bearish_divergence"
                elif dp < 0 and dx > 0:
                    label = "hidden_bearish_divergence"
                else:
                    continue

            events.append({
                "type": label,
                "pivot_type": kind,
                "previous_index": a[0],
                "current_index": b[0],
                "previous_price": a[1],
                "current_price": b[1],
                "previous_comparison": a[2],
                "current_comparison": b[2],
            })

    compare(lows, "low")
    compare(highs, "high")
    events.sort(key=lambda item: item["current_index"])

    enough = len(lows) >= 2 or len(highs) >= 2

    return {
        "status": (
            "calculated" if events else
            "no_divergence_detected" if enough else
            "insufficient_data"
        ),
        "comparison_source": "user_supplied_series",
        "pivot_count": len(lows) + len(highs),
        "events": events,
        "trading_signal": False,
    }


def phase_035_convergence_analysis(
    price, comparison_series, left=2, right=2
):
    p = _series(price, "price")
    x = _series(comparison_series, "comparison_series")

    if len(p) != len(x):
        raise TechnicalAnalysisInputError(
            "price and comparison_series lengths must match"
        )

    lows = _pivots(p, left, right, "low")
    highs = _pivots(p, left, right, "high")
    events = []

    for kind, points in (("low", lows), ("high", highs)):
        pairs = [
            (item["index"], item["price"], x[item["index"]])
            for item in points
        ]

        for a, b in zip(pairs, pairs[1:]):
            dp = b[1] - a[1]
            dx = b[2] - a[2]

            if dp == 0 or dx == 0:
                relation = "flat_or_unchanged"
            elif (dp > 0) == (dx > 0):
                relation = "convergent_movement"
            else:
                relation = "divergent_movement"

            events.append({
                "pivot_type": kind,
                "previous_index": a[0],
                "current_index": b[0],
                "price_change": dp,
                "comparison_change": dx,
                "relation": relation,
            })

    events.sort(key=lambda item: item["current_index"])

    assessed = [
        e for e in events
        if e["relation"] != "flat_or_unchanged"
    ]

    return {
        "status": "calculated" if assessed else "insufficient_data",
        "comparison_source": "user_supplied_series",
        "convergent_count": sum(
            e["relation"] == "convergent_movement"
            for e in assessed
        ),
        "divergent_count": sum(
            e["relation"] == "divergent_movement"
            for e in assessed
        ),
        "events": events,
        "trading_signal": False,
    }


def phase_035_price_cycles(close, left=2, right=2):
    c = _series(close, "close")
    troughs = _pivots(c, left, right, "low")
    indices = [p["index"] for p in troughs]
    intervals = [
        indices[i] - indices[i-1]
        for i in range(1, len(indices))
    ]

    if len(intervals) < 2:
        return {
            "status": "insufficient_cycle_history",
            "data_points": len(c),
            "trough_count": len(indices),
            "troughs": troughs,
            "cycle_intervals": intervals,
            "median_cycle_length": None,
            "trading_signal": False,
        }

    ordered = sorted(intervals)
    middle = len(ordered) // 2

    median = (
        float(ordered[middle])
        if len(ordered) % 2
        else (ordered[middle-1] + ordered[middle]) / 2.0
    )

    mean = sum(intervals) / len(intervals)

    return {
        "status": "calculated",
        "method": "confirmed_local_trough_intervals",
        "data_points": len(c),
        "trough_count": len(indices),
        "troughs": troughs,
        "cycle_intervals": intervals,
        "median_cycle_length": median,
        "mean_cycle_length": mean,
        "mean_absolute_interval_deviation": (
            sum(abs(x-median) for x in intervals) / len(intervals)
        ),
        "limitations": [
            "Historical intervals do not guarantee future periodicity.",
            "Right-side pivot confirmation introduces detection delay.",
            "Cycle length is measured in observations, not calendar time.",
            "No deterministic price forecast is produced.",
        ],
        "trading_signal": False,
    }
'''

integration_new = '''    result["order_blocks"] = phase_034_order_blocks(
        o, h, l, c,
        result["market_structure_events"]
    )

    result["volume_price_analysis"] = (
        phase_035_volume_price_analysis(o, h, l, c, v)
    )
    result["price_cycles"] = phase_035_price_cycles(c, left, right)

    if comparison_series is None:
        result["divergence_analysis"] = {
            "status": "unavailable",
            "reason": "comparison_series_not_provided",
            "events": [],
            "trading_signal": False,
        }
        result["convergence_analysis"] = {
            "status": "unavailable",
            "reason": "comparison_series_not_provided",
            "events": [],
            "trading_signal": False,
        }
    else:
        result["divergence_analysis"] = (
            phase_035_divergence_analysis(
                c, comparison_series, left, right
            )
        )
        result["convergence_analysis"] = (
            phase_035_convergence_analysis(
                c, comparison_series, left, right
            )
        )

    return result
'''

signature_new = (
    "def analyze_price_action(open_,high,low,close,volume=None,"
    "left=2,right=2,timeframes=None,benchmark_close=None,"
    "short_window=20,medium_window=50,long_window=200,"
    "comparison_series=None):"
)

engine = engine.replace(signature_old, signature_new, 1)
engine = engine.replace(integration_old, integration_new, 1)
engine += "\n" + functions_source

# Validate before writing.
ast.parse(engine)

export_block = '''

from .engine import (
    phase_035_volume_price_analysis,
    phase_035_divergence_analysis,
    phase_035_convergence_analysis,
    phase_035_price_cycles,
)

for _name in (
    "phase_035_volume_price_analysis",
    "phase_035_divergence_analysis",
    "phase_035_convergence_analysis",
    "phase_035_price_cycles",
):
    if _name not in __all__:
        __all__.append(_name)
'''

init_new = init.rstrip() + "\n" + export_block
ast.parse(init_new)

test_block = r'''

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
'''

anchor = '\n\nif __name__=="__main__": unittest.main()'
if tests.count(anchor) != 1:
    raise SystemExit("STOP: test insertion anchor mismatch.")

tests_new = tests.replace(anchor, test_block + anchor, 1)
ast.parse(tests_new)

ENGINE.write_text(engine, encoding="utf-8")
INIT.write_text(init_new, encoding="utf-8")
TESTS.write_text(tests_new, encoding="utf-8")

print("\nPHASE 03.5 SOURCE INTEGRATED")
print("UPDATED:", ENGINE.relative_to(ROOT))
print("UPDATED:", INIT.relative_to(ROOT))
print("UPDATED:", TESTS.relative_to(ROOT))
print("NO NEW PROJECT SOURCE FILES")
print("NO DATABASE MIGRATION")
print("INSTALLATION COMPLETE")
