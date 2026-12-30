"""Loads canonical_280 definitions."""
from pathlib import Path
import json

_JSON = Path(__file__).resolve().parent.parent.parent / "docs/indicators/canonical_280.json"

def all_definitions():
    return json.loads(_JSON.read_text(encoding="utf-8"))["indicators"]

def by_id(iid):
    for it in all_definitions():
        if it["id"] == iid:
            return it
    return None

def by_subsystem(sub):
    return [it for it in all_definitions() if it["subsystem"] == sub]

def by_group(gid):
    return [it for it in all_definitions() if it["group_id"] == gid]

__all__ = ["all_definitions", "by_id", "by_subsystem", "by_group"]
