"""Machine-readable Stage 08 capability map for roadmap references 74–95."""
from __future__ import annotations
from .catalog import roadmap_coverage


def capability_map():
    return [dict(item) for item in roadmap_coverage()]


def get_capability(roadmap_item: int):
    for item in roadmap_coverage():
        if item["item"]==roadmap_item: return item
    raise KeyError(roadmap_item)
