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

}



def resolve(indicator_id):
    return IMPLEMENTATIONS.get(indicator_id)


def implemented_ids():
    return sorted(IMPLEMENTATIONS.keys())


def count():
    return len(IMPLEMENTATIONS)
