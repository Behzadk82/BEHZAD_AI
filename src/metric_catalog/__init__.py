"""BEHZAD_AI metric_catalog — canonical 280 indicator registry."""
from pathlib import Path

_JSON = Path(__file__).parent.parent.parent / "docs/indicators/canonical_280.json"

def load():
    import json
    return json.loads(_JSON.read_text(encoding="utf-8"))

__all__ = ["load"]
