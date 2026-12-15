"""Per-component installation evidence and compatibility helpers."""
from __future__ import annotations
import json
from pathlib import Path

def load_inventory(path=None):
    p = Path(path) if path else Path(__file__).with_name("catalog.json")
    return json.loads(p.read_text(encoding="utf-8"))

def summarize(inventory):
    entries = inventory.get("entries", [])
    return {
        "components": len(entries),
        "categories": len(inventory.get("categories", {})),
        "by_type": _count(entries, "component_type"),
        "by_termux_status": _count(entries, "termux_status"),
        "by_install_method": _count(entries, "install_method"),
    }

def _count(entries, key):
    out = {}
    for e in entries:
        value = e.get(key, "unknown")
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items()))
