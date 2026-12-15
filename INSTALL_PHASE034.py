from pathlib import Path
from datetime import datetime
import shutil
import sys

ENGINE = Path("src/technical_analysis/engine.py")
INIT = Path("src/technical_analysis/__init__.py")
TESTS = Path("tests/test_technical_analysis.py")

for path in (ENGINE, INIT, TESTS):
    if not path.is_file():
        sys.exit(f"STOP: Missing file: {path}")

engine = ENGINE.read_text(encoding="utf-8")
init = INIT.read_text(encoding="utf-8")
tests = TESTS.read_text(encoding="utf-8")

if "def phase_034_structure_events(" in engine:
    sys.exit("STOP: Phase 03.4 already exists. No changes made.")

if "# BEHZAD_PHASE_03_2_PATTERNS_CANDLES_WAVES_HARMONICS" not in engine:
    sys.exit("STOP: Engine marker missing.")

if '    result["price_channels"] = price_channel_analysis(h, l, c)' not in engine:
    sys.exit("STOP: Integration marker missing.")

if '\nif __name__=="__main__": unittest.main()' not in tests:
    sys.exit("STOP: Test marker missing.")

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

for path in (ENGINE, INIT, TESTS):
    backup = path.with_name(path.name + ".pre_034_" + stamp)
    shutil.copy2(path, backup)
    print("BACKUP:", backup)


FUNCTIONS = r'''

# BEHZAD_PHASE_03_4_MARKET_STRUCTURE_AND_LIQUIDITY

def phase_034_structure_events(high, low, close, left=2, right=2):
    """Confirmed pivot BOS and CHoCH analysis."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")

    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError(
            "high, low and close lengths differ"
        )

    piv = swing_points(h, l, left, right)

    highs = {
        p["index"] + right: p["price"]
        for p in piv["swing_highs"]
    }
    lows = {
        p["index"] + right: p["price"]
        for p in piv["swing_lows"]
    }

    last_high = None
    last_low = None
    broken_high = None
    broken_low = None
    trend = "unknown"
    events = []

    for idx, price in enumerate(c):

        if idx in highs:
            last_high = highs[idx]

        if idx in lows:
            last_low = lows[idx]

        previous = c[idx - 1] if idx else price

        if last_high is not None and last_high != broken_high:
            if previous <= last_high < price:

                event = "CHoCH" if trend == "down" else "BOS"

                events.append({
                    "index": idx,
                    "direction": "upward",
                    "event": event,
                    "level": last_high,
                    "confirmation": "close_above_confirmed_swing_high"
                })

                trend = "up"
                broken_high = last_high

        if last_low is not None and last_low != broken_low:
            if previous >= last_low > price:

                event = "CHoCH" if trend == "up" else "BOS"

                events.append({
                    "index": idx,
                    "direction": "downward",
                    "event": event,
                    "level": last_low,
                    "confirmation": "close_below_confirmed_swing_low"
                })

                trend = "down"
                broken_low = last_low

    return {
        "status": "calculated" if events else "no_structure_break_detected",
        "events": events,
        "final_bias": trend,
        "pivot_confirmation_delay": right,
        "trading_signal": False
    }


def phase_034_supply_demand_zones(high, low, close, left=2, right=2):
    """Supply and demand zones based on confirmed swing candles."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")

    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError(
            "high, low and close lengths differ"
        )

    piv = swing_points(h, l, left, right)
    zones = []

    for p in piv["swing_highs"]:
        idx = p["index"]

        zones.append({
            "type": "supply",
            "index": idx,
            "lower": l[idx],
            "upper": h[idx],
            "status": (
                "revisited"
                if any(x >= l[idx] for x in c[idx + 1:])
                else "unrevisited"
            ),
            "method": "confirmed_swing_high_candle_range"
        })

    for p in piv["swing_lows"]:
        idx = p["index"]

        zones.append({
            "type": "demand",
            "index": idx,
            "lower": l[idx],
            "upper": h[idx],
            "status": (
                "revisited"
                if any(x <= h[idx] for x in c[idx + 1:])
                else "unrevisited"
            ),
            "method": "confirmed_swing_low_candle_range"
        })

    zones.sort(key=lambda x: x["index"])

    return {
        "status": "calculated" if zones else "insufficient_swings",
        "zones": zones,
        "trading_signal": False
    }


def phase_034_fair_value_gaps(open_, high, low, close):
    """Three-candle Fair Value Gap detection."""
    o, h, l, c, _ = validate_ohlcv(
        open_, high, low, close
    )

    gaps = []

    for idx in range(2, len(c)):

        if l[idx] > h[idx - 2]:
            gaps.append({
                "index": idx,
                "type": "bullish",
                "lower": h[idx - 2],
                "upper": l[idx],
                "size": l[idx] - h[idx - 2],
                "method": "three_candle_gap"
            })

        elif h[idx] < l[idx - 2]:
            gaps.append({
                "index": idx,
                "type": "bearish",
                "lower": h[idx],
                "upper": l[idx - 2],
                "size": l[idx - 2] - h[idx],
                "method": "three_candle_gap"
            })

    return {
        "status": "calculated" if gaps else "no_gap_detected",
        "gaps": gaps,
        "trading_signal": False
    }


def phase_034_liquidity_analysis(
    high, low, close,
    left=2, right=2,
    tolerance_pct=0.005
):
    """Price-based liquidity pools and wick sweeps."""
    h = _series(high, "high")
    l = _series(low, "low")
    c = _series(close, "close")

    if not (len(h) == len(l) == len(c)):
        raise TechnicalAnalysisInputError(
            "high, low and close lengths differ"
        )

    try:
        tolerance = float(tolerance_pct)
    except (TypeError, ValueError):
        raise TechnicalAnalysisInputError(
            "tolerance_pct must be numeric"
        )

    if not math.isfinite(tolerance) or tolerance < 0 or tolerance >= 1:
        raise TechnicalAnalysisInputError(
            "tolerance_pct must be in [0, 1)"
        )

    piv = swing_points(h, l, left, right)

    def build_pools(points, pool_type):
        groups = []

        for point in points:
            matched = None

            for group in groups:
                center = sum(
                    x["price"] for x in group
                ) / len(group)

                if abs(point["price"] - center) <= (
                    max(abs(center), 1e-12) * tolerance
                ):
                    matched = group
                    break

            if matched is None:
                groups.append([point])
            else:
                matched.append(point)

        output = []

        for group in groups:
            level = sum(
                x["price"] for x in group
            ) / len(group)

            output.append({
                "type": pool_type,
                "level": level,
                "touch_count": len(group),
                "indices": [
                    x["index"] for x in group
                ],
                "status": (
                    "equal_highs_or_lows"
                    if len(group) > 1
                    else "single_swing_level"
                )
            })

        return output

    buy_pools = build_pools(
        piv["swing_highs"],
        "buy_side_above_highs"
    )

    sell_pools = build_pools(
        piv["swing_lows"],
        "sell_side_below_lows"
    )

    sweeps = []

    for pool in buy_pools:
        level = pool["level"]

        for idx in range(pool["indices"][-1] + 1, len(c)):
            if h[idx] > level and c[idx] < level:
                sweeps.append({
                    "index": idx,
                    "type": "buy_side_liquidity_sweep",
                    "level": level,
                    "confirmation": "wick_above_close_below"
                })
                break

    for pool in sell_pools:
        level = pool["level"]

        for idx in range(pool["indices"][-1] + 1, len(c)):
            if l[idx] < level and c[idx] > level:
                sweeps.append({
                    "index": idx,
                    "type": "sell_side_liquidity_sweep",
                    "level": level,
                    "confirmation": "wick_below_close_above"
                })
                break

    return {
        "status": (
            "calculated"
            if buy_pools or sell_pools
            else "insufficient_swings"
        ),
        "buy_side_liquidity": buy_pools,
        "sell_side_liquidity": sell_pools,
        "sweeps": sorted(
            sweeps,
            key=lambda x: x["index"]
        ),
        "scope": "OHLC_PRICE_BASED_NOT_ORDER_BOOK_LIQUIDITY",
        "trading_signal": False
    }


def phase_034_order_blocks(
    open_, high, low, close,
    structure_events,
    lookback=10
):
    """Heuristic last opposite candle preceding BOS/CHoCH."""
    o, h, l, c, _ = validate_ohlcv(
        open_, high, low, close
    )

    if not isinstance(lookback, int) or lookback < 1:
        raise TechnicalAnalysisInputError(
            "lookback must be a positive integer"
        )

    if not isinstance(structure_events, dict):
        raise TechnicalAnalysisInputError(
            "structure_events must be a dictionary"
        )

    blocks = []

    for event in structure_events.get("events", []):
        idx = event.get("index")
        direction = event.get("direction")

        if not isinstance(idx, int) or idx < 0 or idx >= len(c):
            continue

        start = max(0, idx - lookback)
        candidate = None

        for j in range(idx - 1, start - 1, -1):
            bearish = c[j] < o[j]
            bullish = c[j] > o[j]

            if (
                direction == "upward" and bearish
            ) or (
                direction == "downward" and bullish
            ):
                candidate = j
                break

        if candidate is not None:
            blocks.append({
                "index": candidate,
                "related_event_index": idx,
                "type": (
                    "bullish_order_block"
                    if direction == "upward"
                    else "bearish_order_block"
                ),
                "lower": l[candidate],
                "upper": h[candidate],
                "method": (
                    "last_opposite_candle_before_structure_break"
                ),
                "status": "heuristic_candidate_not_verified_order_flow"
            })

    return {
        "status": (
            "calculated"
            if blocks
            else "no_candidate_detected"
        ),
        "blocks": blocks,
        "trading_signal": False
    }

'''

# Insert functions in the existing engine.
marker = "# BEHZAD_PHASE_03_2_PATTERNS_CANDLES_WAVES_HARMONICS"
engine = engine.replace(
    marker,
    FUNCTIONS + "\n" + marker,
    1
)

# Integrate the new outputs into the existing analysis.
integration_marker = (
    '    result["price_channels"] = price_channel_analysis(h, l, c)\n'
)

integration = '''    result["market_structure_events"] = phase_034_structure_events(
        h, l, c, left, right
    )
    result["supply_demand_zones"] = phase_034_supply_demand_zones(
        h, l, c, left, right
    )
    result["fair_value_gaps"] = phase_034_fair_value_gaps(
        o, h, l, c
    )
    result["liquidity_analysis"] = phase_034_liquidity_analysis(
        h, l, c, left, right
    )
    result["order_blocks"] = phase_034_order_blocks(
        o, h, l, c,
        result["market_structure_events"]
    )
'''

engine = engine.replace(
    integration_marker,
    integration_marker + integration,
    1
)

# Export functions from the existing package.
exports = (
    "\nfrom .engine import (\n"
    "    phase_034_structure_events,\n"
    "    phase_034_supply_demand_zones,\n"
    "    phase_034_fair_value_gaps,\n"
    "    phase_034_liquidity_analysis,\n"
    "    phase_034_order_blocks,\n"
    ")\n"
)

init = init.rstrip() + exports

init = init.replace(
    "__all__ = [",
    '__all__ = [\n'
    '    "phase_034_structure_events",\n'
    '    "phase_034_supply_demand_zones",\n'
    '    "phase_034_fair_value_gaps",\n'
    '    "phase_034_liquidity_analysis",\n'
    '    "phase_034_order_blocks",',
    1
)

# Add tests to the existing test file.
NEW_TESTS = r'''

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

'''

test_marker = '\nif __name__=="__main__": unittest.main()'

tests = tests.replace(
    test_marker,
    "\n" + NEW_TESTS + test_marker,
    1
)

# Compile before writing any modified source.
compile(engine, str(ENGINE), "exec")
compile(init, str(INIT), "exec")
compile(tests, str(TESTS), "exec")

ENGINE.write_text(engine, encoding="utf-8")
INIT.write_text(init, encoding="utf-8")
TESTS.write_text(tests, encoding="utf-8")

print("\nPHASE 03.4 SOURCE INTEGRATED")
print("UPDATED:", ENGINE)
print("UPDATED:", INIT)
print("UPDATED:", TESTS)
print("NO NEW PROJECT SOURCE FILES")
print("NO DATABASE MIGRATION")
