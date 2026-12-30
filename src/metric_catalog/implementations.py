"""Registry: canonical_280 ID → implementation (module, function)."""

IMPLEMENTATIONS = {
    21:  ("src.indicators.canonical_batch1", "aroon"),
    22:  ("src.indicators.canonical_batch1", "aroon_oscillator"),
    23:  ("src.indicators.canonical_batch1", "vortex"),
    50:  ("src.indicators.canonical_batch1", "dpo"),
    170: ("src.indicators.canonical_batch1", "price_channel"),
}


def resolve(indicator_id):
    return IMPLEMENTATIONS.get(indicator_id)


def implemented_ids():
    return sorted(IMPLEMENTATIONS.keys())


def count():
    return len(IMPLEMENTATIONS)
