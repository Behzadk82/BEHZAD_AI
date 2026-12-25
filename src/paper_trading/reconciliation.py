"""Independent replay and reconciliation helpers for virtual paper portfolios."""
from __future__ import annotations


def reconcile_virtual_ledger(ledger):
    if not hasattr(ledger, "reconcile") or not hasattr(ledger, "verify_chain"):
        raise TypeError("ledger must implement reconciliation and chain verification")
    result = ledger.reconcile()
    return {
        **result,
        "reconciliation_scope": "in_memory_virtual_portfolio",
        "external_accounts_checked": False,
        "real_orders_checked": False,
    }


__all__ = ["reconcile_virtual_ledger"]
