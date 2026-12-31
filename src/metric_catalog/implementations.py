"""Registry: canonical_280 ID → implementation (module, function)."""

IMPLEMENTATIONS = {
    # Batch 1 (Stage 04.A)
    21:  ("src.indicators.canonical_batch1", "aroon"),
    22:  ("src.indicators.canonical_batch1", "aroon_oscillator"),
    23:  ("src.indicators.canonical_batch1", "vortex"),
    50:  ("src.indicators.canonical_batch1", "dpo"),
    170: ("src.indicators.canonical_batch1", "price_channel"),
    # Batch 2 (Stage 04.A continued)
    13:  ("src.indicators.canonical_batch2", "macd"),
    36:  ("src.indicators.canonical_batch2", "rsi"),
    37:  ("src.indicators.canonical_batch2", "stochastic"),
    91:  ("src.indicators.canonical_batch2", "bollinger"),
    94:  ("src.indicators.canonical_batch2", "atr"),
}


def resolve(indicator_id):
    return IMPLEMENTATIONS.get(indicator_id)


def implemented_ids():
    return sorted(IMPLEMENTATIONS.keys())


def count():
    return len(IMPLEMENTATIONS)
