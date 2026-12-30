"""Registry queries for canonical 280 indicators."""
from . import definitions

def list_ids():
    return [it["id"] for it in definitions.all_definitions()]

def list_slugs():
    return [it["slug"] for it in definitions.all_definitions()]

def count():
    return len(definitions.all_definitions())

def subsystems():
    d = definitions.all_definitions()
    return sorted(set(it["subsystem"] for it in d))

def groups():
    d = definitions.all_definitions()
    return sorted(set(it["group_id"] for it in d))

def coverage_summary():
    d = definitions.all_definitions()
    return {
        "total": len(d),
        "by_status": {st: sum(1 for it in d if it["status"] == st) for st in set(it["status"] for it in d)},
        "by_subsystem": {s: sum(1 for it in d if it["subsystem"] == s) for s in set(it["subsystem"] for it in d)},
    }

__all__ = ["list_ids", "list_slugs", "count", "subsystems", "groups", "coverage_summary"]
