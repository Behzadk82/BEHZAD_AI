"""Stage 03 deterministic technical analysis with source lineage."""
from .engine import (
    TechnicalAnalysisInputError, analyze_price_action, validate_ohlcv,
    swing_points, market_structure, candlestick_patterns, break_of_structure,
    fibonacci_levels, price_gaps, trend_analysis, price_action_context,
    multi_timeframe_analysis, relative_chart_strength, chart_pattern_analysis,
    candlestick_analysis, elliott_wave_analysis, harmonic_pattern_analysis,
    support_resistance_analysis, breakout_analysis, false_breakout_analysis,
    pullback_analysis, fibonacci_analysis, gann_analysis,
    andrews_pitchfork_analysis, price_channel_analysis,
    phase_034_structure_events, phase_034_supply_demand_zones,
    phase_034_fair_value_gaps, phase_034_liquidity_analysis,
    phase_034_order_blocks, phase_035_volume_price_analysis,
    phase_035_divergence_analysis, phase_035_convergence_analysis,
    phase_035_price_cycles, phase_036_execution_tasks,
)
from .catalog import CAPABILITY_REGISTRY, OUTPUT_CAPABILITY_IDS, capability_catalog, acceptance_catalog
from .provenance import TechnicalProvenanceError, validate_provenance, input_data_hash, attach_output_lineage

__all__ = [
    "TechnicalAnalysisInputError", "analyze_price_action", "validate_ohlcv",
    "swing_points", "market_structure", "candlestick_patterns", "break_of_structure",
    "fibonacci_levels", "price_gaps", "trend_analysis", "price_action_context",
    "multi_timeframe_analysis", "relative_chart_strength", "chart_pattern_analysis",
    "candlestick_analysis", "elliott_wave_analysis", "harmonic_pattern_analysis",
    "support_resistance_analysis", "breakout_analysis", "false_breakout_analysis",
    "pullback_analysis", "fibonacci_analysis", "gann_analysis",
    "andrews_pitchfork_analysis", "price_channel_analysis",
    "phase_034_structure_events", "phase_034_supply_demand_zones",
    "phase_034_fair_value_gaps", "phase_034_liquidity_analysis",
    "phase_034_order_blocks", "phase_035_volume_price_analysis",
    "phase_035_divergence_analysis", "phase_035_convergence_analysis",
    "phase_035_price_cycles", "phase_036_execution_tasks",
    "CAPABILITY_REGISTRY", "OUTPUT_CAPABILITY_IDS", "capability_catalog",
    "acceptance_catalog", "TechnicalProvenanceError", "validate_provenance",
    "input_data_hash", "attach_output_lineage",
]
