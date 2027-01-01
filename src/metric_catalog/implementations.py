"""Registry: canonical_280 ID → implementation (module, function)."""

IMPLEMENTATIONS = {
    # ═══════════════════════════════════════════════════════════
    # Group 1 — Trend (1-35) — COMPLETE 35/35
    # ═══════════════════════════════════════════════════════════
    1:   ("src.indicators.canonical_batch6", "sma"),
    2:   ("src.indicators.canonical_batch6", "ema"),
    3:   ("src.indicators.canonical_batch6", "wma"),
    4:   ("src.indicators.canonical_batch7", "vwma"),
    5:   ("src.indicators.canonical_batch9", "smma"),
    6:   ("src.indicators.canonical_batch7", "dema"),
    7:   ("src.indicators.canonical_batch7", "tema"),
    8:   ("src.indicators.canonical_batch6", "hma"),
    9:   ("src.indicators.canonical_batch6", "kama"),
    10:  ("src.indicators.canonical_batch9", "alma"),
    11:  ("src.indicators.canonical_batch9", "zlema"),
    12:  ("src.indicators.canonical_batch9", "mcginley_dynamic"),
    13:  ("src.indicators.canonical_batch2", "macd"),
    14:  ("src.indicators.canonical_batch2", "macd_histogram"),
    15:  ("src.indicators.canonical_batch3", "adx"),
    16:  ("src.indicators.canonical_batch9", "adxr"),
    17:  ("src.indicators.canonical_batch5", "dmi"),
    18:  ("src.indicators.canonical_batch5", "parabolic_sar"),
    19:  ("src.indicators.canonical_batch5", "supertrend"),
    20:  ("src.indicators.canonical_batch7", "ichimoku"),
    21:  ("src.indicators.canonical_batch1", "aroon"),
    22:  ("src.indicators.canonical_batch1", "aroon_oscillator"),
    23:  ("src.indicators.canonical_batch1", "vortex"),
    24:  ("src.indicators.canonical_batch7", "trix"),
    25:  ("src.indicators.canonical_batch10", "alligator"),
    26:  ("src.indicators.canonical_batch10", "gator_oscillator"),
    27:  ("src.indicators.canonical_batch10", "ma_ribbon"),
    28:  ("src.indicators.canonical_batch10", "gmma"),
    29:  ("src.indicators.canonical_batch11", "lr_slope"),
    30:  ("src.indicators.canonical_batch11", "lr_indicator"),
    31:  ("src.indicators.canonical_batch11", "trend_intensity_index"),
    32:  ("src.indicators.canonical_batch11", "chande_trend_meter"),
    33:  ("src.indicators.canonical_batch11", "stc"),
    34:  ("src.indicators.canonical_batch11", "kst"),
    35:  ("src.indicators.canonical_batch11", "elder_ray"),
    # ═══════════════════════════════════════════════════════════
    # Group 2 — Momentum — 5 (36, 37, 39, 40, 41, 42) + batch 3
    # ═══════════════════════════════════════════════════════════
    36:  ("src.indicators.canonical_batch2", "rsi"),
    37:  ("src.indicators.canonical_batch2", "stochastic"),
    39:  ("src.indicators.canonical_batch3", "cci"),
    40:  ("src.indicators.canonical_batch3", "williams_r"),
    41:  ("src.indicators.canonical_batch3", "roc"),
    42:  ("src.indicators.canonical_batch3", "momentum"),
    # ═══════════════════════════════════════════════════════════
    # Group 3 — Volume
    # ═══════════════════════════════════════════════════════════
    68:  ("src.indicators.canonical_batch4", "obv"),
    69:  ("src.indicators.canonical_batch4", "accumulation_distribution"),
    70:  ("src.indicators.canonical_batch4", "cmf"),
    72:  ("src.indicators.canonical_batch4", "mfi"),
    82:  ("src.indicators.canonical_batch4", "vwap"),
    # ═══════════════════════════════════════════════════════════
    # Group 4 — Volatility
    # ═══════════════════════════════════════════════════════════
    91:  ("src.indicators.canonical_batch2", "bollinger"),
    92:  ("src.indicators.canonical_batch5", "bollinger_pct_b"),
    93:  ("src.indicators.canonical_batch5", "bollinger_pct_b"),
    94:  ("src.indicators.canonical_batch2", "atr"),
    # ═══════════════════════════════════════════════════════════
    # Group 5 — Support/Resistance
    # ═══════════════════════════════════════════════════════════
    170: ("src.indicators.canonical_batch1", "price_channel"),
    # ═══════════════════════════════════════════════════════════
    # Group 7 — Market Structure
    # ═══════════════════════════════════════════════════════════
    50:  ("src.indicators.canonical_batch1", "dpo"),
    # ═══════════════════════════════════════════════════════════
    # Group 8 — Statistical
    # ═══════════════════════════════════════════════════════════
    171: ("src.indicators.canonical_batch8", "linear_regression"),
    173: ("src.indicators.canonical_batch8", "beta"),
    176: ("src.indicators.canonical_batch8", "z_score"),
    181: ("src.indicators.canonical_batch8", "skewness"),
    182: ("src.indicators.canonical_batch8", "kurtosis"),
    # Batch 12-16 — Momentum (38, 43-64)
    38:  ("src.indicators.canonical_batch12", "stoch_rsi"),
    43:  ("src.indicators.canonical_batch12", "tsi"),
    44:  ("src.indicators.canonical_batch12", "rmi"),
    45:  ("src.indicators.canonical_batch12", "rvi"),
    46:  ("src.indicators.canonical_batch12", "ultimate_oscillator"),
    47:  ("src.indicators.canonical_batch13", "awesome_oscillator"),
    48:  ("src.indicators.canonical_batch13", "accelerator_oscillator"),
    49:  ("src.indicators.canonical_batch13", "ppo"),
    51:  ("src.indicators.canonical_batch13", "fisher_transform"),
    52:  ("src.indicators.canonical_batch13", "inverse_fisher_transform"),
    53:  ("src.indicators.canonical_batch14", "connors_rsi"),
    54:  ("src.indicators.canonical_batch14", "cmo"),
    55:  ("src.indicators.canonical_batch14", "qstick"),
    56:  ("src.indicators.canonical_batch14", "relative_momentum"),
    57:  ("src.indicators.canonical_batch14", "price_oscillator"),
    58:  ("src.indicators.canonical_batch15", "bop"),
    59:  ("src.indicators.canonical_batch15", "elder_force_index"),
    60:  ("src.indicators.canonical_batch15", "bull_bear_power"),
    61:  ("src.indicators.canonical_batch15", "psychological_line"),
    62:  ("src.indicators.canonical_batch15", "smi"),
    63:  ("src.indicators.canonical_batch16", "kdj"),
    64:  ("src.indicators.canonical_batch16", "dmi_oscillator"),

    # Batch 17-19 — Volume, Volatility, Support/Resistance
    65:  ("src.indicators.canonical_batch17", "volume"),
    66:  ("src.indicators.canonical_batch17", "volume_sma"),
    67:  ("src.indicators.canonical_batch17", "volume_ema"),
    71:  ("src.indicators.canonical_batch17", "chaikin_oscillator"),
    73:  ("src.indicators.canonical_batch17", "force_index"),
    74:  ("src.indicators.canonical_batch17", "eom"),
    75:  ("src.indicators.canonical_batch17", "vpt"),
    76:  ("src.indicators.canonical_batch17", "vroc"),
    77:  ("src.indicators.canonical_batch17", "nvi"),
    78:  ("src.indicators.canonical_batch17", "pvi"),
    79:  ("src.indicators.canonical_batch17", "volume_oscillator"),
    80:  ("src.indicators.canonical_batch17", "klinger_volume_oscillator"),
    81:  ("src.indicators.canonical_batch17", "price_volume_rank"),
    83:  ("src.indicators.canonical_batch17", "anchored_vwap"),
    84:  ("src.indicators.canonical_batch17", "volume_profile"),
    85:  ("src.indicators.canonical_batch17", "fixed_range_volume_profile"),
    86:  ("src.indicators.canonical_batch17", "visible_range_volume_profile"),
    87:  ("src.indicators.canonical_batch17", "money_flow_volume"),
    88:  ("src.indicators.canonical_batch17", "demand_index"),
    89:  ("src.indicators.canonical_batch17", "rvol"),
    90:  ("src.indicators.canonical_batch17", "volume_weighted_macd"),
    95:  ("src.indicators.canonical_batch18", "normalized_atr"),
    96:  ("src.indicators.canonical_batch18", "keltner_channels"),
    97:  ("src.indicators.canonical_batch18", "donchian_channels"),
    98:  ("src.indicators.canonical_batch18", "standard_deviation"),
    99:  ("src.indicators.canonical_batch18", "historical_volatility"),
    100: ("src.indicators.canonical_batch18", "chaikin_volatility"),
    101: ("src.indicators.canonical_batch18", "ulcer_index"),
    102: ("src.indicators.canonical_batch18", "mass_index"),
    103: ("src.indicators.canonical_batch18", "volatility_ratio"),
    104: ("src.indicators.canonical_batch18", "average_range"),
    105: ("src.indicators.canonical_batch18", "true_range"),
    106: ("src.indicators.canonical_batch18", "ma_envelopes"),
    107: ("src.indicators.canonical_batch18", "projection_bands"),
    108: ("src.indicators.canonical_batch18", "fractal_chaos_bands"),
    109: ("src.indicators.canonical_batch18", "squeeze_momentum"),
    110: ("src.indicators.canonical_batch18", "relative_volatility_index"),
    111: ("src.indicators.canonical_batch19", "pivot_points_classic"),
    112: ("src.indicators.canonical_batch19", "fibonacci_pivots"),
    113: ("src.indicators.canonical_batch19", "camarilla_pivots"),
    114: ("src.indicators.canonical_batch19", "woodie_pivots"),
    115: ("src.indicators.canonical_batch19", "demark_pivots"),
    116: ("src.indicators.canonical_batch19", "fibonacci_retracement"),
    117: ("src.indicators.canonical_batch19", "fibonacci_extension"),
    118: ("src.indicators.canonical_batch19", "fibonacci_time_zones"),
    119: ("src.indicators.canonical_batch19", "fibonacci_arcs"),
    120: ("src.indicators.canonical_batch19", "fibonacci_fans"),
    121: ("src.indicators.canonical_batch19", "gann_fan"),
    122: ("src.indicators.canonical_batch19", "gann_angles"),
    123: ("src.indicators.canonical_batch19", "donchian_sr"),
    124: ("src.indicators.canonical_batch19", "auto_support_resistance"),
    125: ("src.indicators.canonical_batch19", "dynamic_support_resistance"),
    126: ("src.indicators.canonical_batch19", "floor_trader_pivots"),
    127: ("src.indicators.canonical_batch19", "cpr"),
    128: ("src.indicators.canonical_batch19", "supply_demand_zones"),
    129: ("src.indicators.canonical_batch19", "previous_hl"),
    130: ("src.indicators.canonical_batch19", "weekly_monthly_pivots"),

}




def resolve(indicator_id):
    return IMPLEMENTATIONS.get(indicator_id)


def implemented_ids():
    return sorted(IMPLEMENTATIONS.keys())


def count():
    return len(IMPLEMENTATIONS)
