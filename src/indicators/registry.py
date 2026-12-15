"""Unified indicator registry for the central BEHZAD_AI engine."""
from __future__ import annotations

from . import engine
from . import advanced

BASE_INDICATORS = dict(engine.INDICATORS)
ADVANCED_INDICATORS = dict(advanced.INDICATORS)

# The base engine defines functions individually rather than
# exposing a FUNCTIONS dictionary.
BASE_FUNCTIONS = {}
for name in BASE_INDICATORS:
    function = getattr(engine, name.lower(), None)
    if not callable(function):
        raise RuntimeError(
            f"Base indicator function is missing: {name}"
        )
    BASE_FUNCTIONS[name] = function

ADVANCED_FUNCTIONS = dict(advanced.FUNCTIONS)

INDICATORS = dict(BASE_INDICATORS)
INDICATORS.update(ADVANCED_INDICATORS)

FUNCTIONS = dict(BASE_FUNCTIONS)
FUNCTIONS.update(ADVANCED_FUNCTIONS)
# BEHZAD_CODE98_STAGE02_BATCH1_REGISTRY_V1
from . import stage02_batch1 as _stage02_batch1
INDICATORS.update(_stage02_batch1.INDICATORS)
FUNCTIONS.update(_stage02_batch1.FUNCTIONS)



# BEHZAD_CODE100_STAGE02_BATCH3_REGISTRY_V1
from . import volume as _stage02_volume
from . import price_structure as _stage02_price_structure
INDICATORS.update(_stage02_volume.INDICATORS)
FUNCTIONS.update(_stage02_volume.FUNCTIONS)
INDICATORS.update(_stage02_price_structure.INDICATORS)
FUNCTIONS.update(_stage02_price_structure.FUNCTIONS)


# BEHZAD_CODE101_STAGE02_IRAN_BATCH1_REGISTRY_V1
from . import stage02_iran_batch1 as _stage02_iran_batch1
INDICATORS.update(_stage02_iran_batch1.INDICATORS)
FUNCTIONS.update(_stage02_iran_batch1.FUNCTIONS)


# BEHZAD_CODE102_STAGE02_IRAN_BATCH2_REGISTRY_V1
from . import stage02_iran_batch2 as _stage02_iran_batch2
INDICATORS.update(_stage02_iran_batch2.INDICATORS)
FUNCTIONS.update(_stage02_iran_batch2.FUNCTIONS)


# BEHZAD_CODE103_STAGE02_IRAN_BATCH3_REGISTRY_V1
from . import stage02_iran_batch3 as _stage02_iran_batch3
INDICATORS.update(_stage02_iran_batch3.INDICATORS)
FUNCTIONS.update(_stage02_iran_batch3.FUNCTIONS)


# BEHZAD_CODE105_STAGE02_IRAN_BATCH5_REGISTRY_V1
from . import stage02_iran_batch5 as _stage02_iran_batch5
INDICATORS.update(_stage02_iran_batch5.INDICATORS)
FUNCTIONS.update(_stage02_iran_batch5.FUNCTIONS)


# BEHZAD_CODE104_STAGE02_IRAN_BATCH4_REGISTRY_V1
from . import stage02_iran_batch4 as _stage02_iran_batch4
INDICATORS.update(_stage02_iran_batch4.INDICATORS)
FUNCTIONS.update(_stage02_iran_batch4.FUNCTIONS)


# BEHZAD_CODE105_FIX1_STAGE02_IRAN_BATCH5_REGISTRY_V1
from . import stage02_iran_batch5_code105 as _stage02_iran_batch5_code105
INDICATORS.update(_stage02_iran_batch5_code105.INDICATORS)
FUNCTIONS.update(_stage02_iran_batch5_code105.FUNCTIONS)

MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))
EXTRA_FUNCTIONS = sorted(set(FUNCTIONS) - set(INDICATORS))

if MISSING_FUNCTIONS or EXTRA_FUNCTIONS:
    raise RuntimeError(
        f"Registry mismatch: missing={MISSING_FUNCTIONS}, "
        f"extra={EXTRA_FUNCTIONS}"
    )

CATALOG = [
    {
        "indicator_id": f"IND-{name}",
        "name": name,
        "category": meta[0],
        "inputs": meta[1],
        "parameters": meta[2],
        "description": meta[3],
        "output_type": "numeric_series_or_named_series",
        "trading_signal": False,
    }
    for name, meta in sorted(INDICATORS.items())
]

def validate_registry():
    names = set(INDICATORS)
    functions = set(FUNCTIONS)
    ids = [item["indicator_id"] for item in CATALOG]

    if names != functions:
        raise RuntimeError("Indicator/function catalog mismatch")

    if len(ids) != len(set(ids)):
        raise RuntimeError("Duplicate indicator IDs")

    return {
        "base_indicators": len(BASE_INDICATORS),
        "advanced_indicators": len(ADVANCED_INDICATORS),
        "indicator_count": len(INDICATORS),
        "function_count": len(FUNCTIONS),
        "catalog_count": len(CATALOG),
    }

validate_registry()
