"""Reconcile source capture, staging, quarantine and persistence counts."""
from __future__ import annotations


def reconcile_ingestion_counts(
    *, captured, staged, quarantined, persisted, duplicates=0,
    failed=0, not_attempted=0,
):
    values = {
        "captured": captured, "staged": staged, "quarantined": quarantined,
        "persisted": persisted, "duplicates": duplicates,
        "failed": failed, "not_attempted": not_attempted,
    }
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    issues = []
    if captured != staged + quarantined:
        issues.append("capture_to_staging_count_mismatch")
    if staged != persisted + duplicates + failed + not_attempted:
        issues.append("staging_to_persistence_count_mismatch")
    if persisted > staged:
        issues.append("persisted_exceeds_staged")
    return {
        "status": "RECONCILED" if not issues else "DISCREPANCY",
        "counts": values,
        "capture_balance": captured - staged - quarantined,
        "persistence_balance": staged - persisted - duplicates - failed - not_attempted,
        "issues": issues,
        "records_dropped_silently": False,
    }


__all__ = ["reconcile_ingestion_counts"]
