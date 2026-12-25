"""Central orchestration and component health registry."""
from __future__ import annotations
from typing import Callable
from .database import Database


class Orchestrator:
    def __init__(self, database: Database):
        self.database = database
        self._health_checks: dict[str, Callable[[], dict]] = {
            "central_database": self.database.health_check
        }

    def register_health_check(self, component_id: str, check: Callable[[], dict]) -> None:
        if not component_id or component_id in self._health_checks:
            raise ValueError(f"Invalid or duplicate component id: {component_id!r}")
        self._health_checks[component_id] = check

    def health_report(self) -> dict:
        components = {}
        for component_id, check in self._health_checks.items():
            try:
                components[component_id] = check()
            except Exception as exc:
                components[component_id] = {"ok": False, "error": str(exc)}
        return {
            "application": "BEHZAD_AI",
            "ok": all(item.get("ok", False) for item in components.values()),
            "components": components,
        }

    def build_research_snapshot(self, **inputs) -> dict:
        """Delegate integrated market/fundamental/event/AI analysis to one service."""
        from .research_orchestration import build_research_snapshot
        return build_research_snapshot(**inputs)
