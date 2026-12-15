"""Stable Stage 03 capability IDs and output-to-capability mapping."""
from __future__ import annotations

# IDs are independent even where two capabilities share a calculation primitive.
_CAPABILITIES = [
    ("P03-CAP-001", "trend_analysis", "trend_analysis", "close", "short/medium/long trend descriptors"),
    ("P03-CAP-002", "price_action_context", "price_action_context", "OHLC", "descriptive candle context"),
    ("P03-CAP-003", "market_structure", "market_structure", "high,low", "confirmed HH/HL/LH/LL/EH/EL pivots"),
    ("P03-CAP-004", "candlestick_patterns", "candlestick_patterns", "OHLC", "candle geometry only"),
    ("P03-CAP-005", "break_of_structure", "breaks", "close,high,low", "mechanical level-break events"),
    ("P03-CAP-006", "price_gaps", "gaps", "OHLC", "adjacent-bar gaps"),
    ("P03-CAP-007", "multi_timeframe_analysis", "multi_timeframe_analysis", "timeframe OHLC series", "caller-supplied aligned timeframes"),
    ("P03-CAP-008", "relative_chart_strength", "relative_chart_strength", "close,benchmark_close", "caller-supplied benchmark alignment"),
    ("P03-CAP-009", "chart_pattern_analysis", "chart_patterns", "high,low", "heuristic candidates; no prediction"),
    ("P03-CAP-010", "candlestick_analysis", "candlestick_analysis", "OHLC", "descriptive pattern labels"),
    ("P03-CAP-011", "elliott_wave_analysis", "elliott_wave_analysis", "high,low", "heuristic count; alternate counts possible"),
    ("P03-CAP-012", "harmonic_pattern_analysis", "harmonic_pattern_analysis", "high,low", "ratio candidates; no confirmation"),
    ("P03-CAP-013", "support_resistance_analysis", "support_resistance", "high,low,close", "historical zones are not guaranteed levels"),
    ("P03-CAP-014", "breakout_analysis", "breakout_analysis", "close,support_resistance", "level crossing only"),
    ("P03-CAP-015", "false_breakout_analysis", "false_breakout_analysis", "close,breakout events", "rule-based retest classification"),
    ("P03-CAP-016", "pullback_analysis", "pullback_analysis", "high,low,close,breakout events", "historical pullback descriptors"),
    ("P03-CAP-017", "fibonacci_analysis", "fibonacci_analysis", "high,low", "depends on confirmed swing selection"),
    ("P03-CAP-018", "gann_analysis", "gann_analysis", "close,anchor,scale", "scale is explicit assumption"),
    ("P03-CAP-019", "andrews_pitchfork_analysis", "andrews_pitchfork", "high,low", "three-pivot geometric construction"),
    ("P03-CAP-020", "price_channel_analysis", "price_channels", "high,low,close", "period-dependent channel"),
    ("P03-CAP-021", "market_structure_events", "market_structure_events", "high,low,close", "BOS/CHoCH event heuristics"),
    ("P03-CAP-022", "supply_demand_zones", "supply_demand_zones", "high,low,close", "zone candidates; not order intent"),
    ("P03-CAP-023", "fair_value_gaps", "fair_value_gaps", "OHLC", "three-candle gap convention"),
    ("P03-CAP-024", "liquidity_analysis", "liquidity_analysis", "high,low,close", "equal-high/low pools are heuristic"),
    ("P03-CAP-025", "order_blocks", "order_blocks", "OHLC,structure events", "candidate zones; no institutional attribution"),
    ("P03-CAP-026", "volume_price_analysis", "volume_price_analysis", "OHLCV", "unavailable without real volume input"),
    ("P03-CAP-027", "price_cycles", "price_cycles", "close", "historical intervals do not guarantee periodicity"),
    ("P03-CAP-028", "divergence_analysis", "divergence_analysis", "close,comparison_series", "requires explicit comparison series"),
    ("P03-CAP-029", "convergence_analysis", "convergence_analysis", "close,comparison_series", "requires explicit comparison series"),
    ("P03-CAP-030", "technical_execution_tasks", "technical_execution_tasks", "all available technical outputs", "status/evidence checklist, not a trading signal"),
]

CAPABILITY_REGISTRY = tuple({
    "capability_id": cid,
    "name": name,
    "output_key": key,
    "inputs": inputs,
    "limitation": limitation,
    "acceptance_test": f"tests/test_stage03_registry.py::{cid}",
} for cid, name, key, inputs, limitation in _CAPABILITIES)

OUTPUT_CAPABILITY_IDS = {item["output_key"]: item["capability_id"] for item in CAPABILITY_REGISTRY}

# Additional project-control acceptance items from the user's missing-items list.
ACCEPTANCE_REQUIREMENTS = (
    {"id": "P03-034", "name": "output_lineage", "status": "implemented_unit_tested"},
    {"id": "P03-035", "name": "elliott_labeled_fixture_validation", "status": "controlled_fixture_tested_real_data_pending"},
    {"id": "P03-036", "name": "harmonic_labeled_fixture_validation", "status": "controlled_fixture_tested_real_data_pending"},
    {"id": "P03-037", "name": "gann_labeled_fixture_validation", "status": "controlled_fixture_tested_real_data_pending"},
    {"id": "P03-038", "name": "andrews_pitchfork_labeled_fixture_validation", "status": "controlled_fixture_tested_real_data_pending"},
    {"id": "P03-039", "name": "independent_capability_acceptance", "status": "implemented_unit_tested"},
    {"id": "P03-040", "name": "real_database_operational_acceptance", "status": "awaiting_source"},
)


def capability_catalog():
    return [dict(item) for item in CAPABILITY_REGISTRY]


def acceptance_catalog():
    return [dict(item) for item in ACCEPTANCE_REQUIREMENTS]
