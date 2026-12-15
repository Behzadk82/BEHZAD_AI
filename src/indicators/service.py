"""Compatibility facade for the unified indicator service."""
from __future__ import annotations

from .advanced_service import AdvancedIndicatorService


class IndicatorService(AdvancedIndicatorService):
    """Legacy API backed by the unified indicator service."""

    def catalog(self):
        return self.db.execute(
            """
            SELECT indicator_id, name, category, inputs_json,
                   parameters_json, description, version
            FROM indicator_definitions
            ORDER BY indicator_id
            """
        )
