"""Basic field validation for canonical 280 indicators."""

REQUIRED = ["id", "slug", "name_en", "group_id", "subsystem", "data_requirement",
            "formula", "formula_version", "input_fields", "parameters",
            "supported_timeframes", "trading_calendar", "price_basis",
            "warmup_period", "missing_data_policy", "adjustment_policy",
            "output_schema", "interpretation_limits", "unit_tests",
            "reference_cases", "provenance", "source_version", "status", "evidence"]

def is_complete_record(rec):
    return all(k in rec for k in REQUIRED)

def find_incomplete(definitions):
    return [it["id"] for it in definitions if not is_complete_record(it)]

def find_pending(definitions):
    return [it["id"] for it in definitions if it.get("status") == "PENDING_STAGE04"]

def find_verified(definitions):
    return [it["id"] for it in definitions if it.get("status") == "VERIFIED"]

__all__ = ["REQUIRED", "is_complete_record", "find_incomplete", "find_pending", "find_verified"]
