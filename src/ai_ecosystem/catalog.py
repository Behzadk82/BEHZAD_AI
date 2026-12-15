"""Stage 08 ecosystem inventory and runtime-aware capability planning.

This module is deliberately side-effect free: it never installs packages,
opens network connections, writes files, or connects to project storage.
"""
from __future__ import annotations
import json
import platform
import sys
from pathlib import Path
from typing import Any

_DATA = json.loads((Path(__file__).with_name("catalog.json")).read_text(encoding="utf-8"))


def categories() -> dict[str, list[str]]:
    return {k: list(v.split("|")) for k, v in _DATA["categories"].items()}


def all_components() -> list[dict[str, Any]]:
    return [dict(x) for x in _DATA["entries"]]


def get_component(name_or_id: str) -> dict[str, Any]:
    key = str(name_or_id).casefold().strip()
    matches = [x for x in _DATA["entries"] if x["id"].casefold() == key or x["name"].casefold() == key]
    if not matches:
        raise KeyError(name_or_id)
    if len(matches) > 1:
        raise ValueError(f"ambiguous component name {name_or_id!r}; use an independent component ID")
    return dict(matches[0])


def get_components_by_name(name: str) -> list[dict[str, Any]]:
    key = str(name).casefold().strip()
    return [dict(x) for x in _DATA["entries"] if x["name"].casefold() == key]


def validate_inventory() -> dict[str, Any]:
    entries = _DATA.get("entries", [])
    ids = [x.get("id") for x in entries]
    missing = [x.get("id", "<missing>") for x in entries if not all(x.get(k) for k in ("id", "name", "category", "artifact_kind", "install_strategy", "runtime_profiles"))]
    return {
        "stage": _DATA.get("stage"),
        "components": len(entries),
        "categories": len(_DATA.get("categories", {})),
        "unique_ids": len(set(ids)) == len(ids),
        "missing_required_metadata_ids": missing,
        "roadmap_items": len(_DATA.get("roadmap_items", [])),
        "duplicate_names": {n: [x["id"] for x in entries if x["name"] == n] for n in sorted({x["name"] for x in entries}) if sum(y["name"] == n for y in entries) > 1},
    }


def runtime_report() -> dict[str, Any]:
    return {
        "python": sys.version.split()[0], "implementation": platform.python_implementation(),
        "system": platform.system(), "machine": platform.machine(), "platform": platform.platform(),
        "cuda_detected": None,
        "cuda_detection_state": "not_probed",
        "cuda_detection_note": "CUDA acceptance belongs to the infrastructure phase.",
    }


def plan_profile(profile: str) -> dict[str, Any]:
    profiles = _DATA["runtime_profiles"]
    if profile not in profiles:
        raise ValueError(f"unknown profile: {profile}; choose one of {sorted(profiles)}")
    item = dict(profiles[profile])
    item.update({"profile": profile, "automatic_install": False, "requires_operator_review": True})
    return item


def roadmap_coverage() -> list[dict[str, Any]]:
    return [dict(x) for x in _DATA["roadmap_coverage"]]
