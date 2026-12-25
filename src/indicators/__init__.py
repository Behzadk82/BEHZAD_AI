"""BEHZAD_AI indicator calculation engine (Phase 02 ZIP 01)."""
from .engine import IndicatorInputError

class IndicatorEngine:
    """Small public facade for deterministic indicator calculations."""
    @staticmethod
    def calculate(name, **kwargs):
        from . import engine
        key=name.upper()
        aliases={"BOLLINGER":"bollinger", "SUPPORT_RESISTANCE":"support_resistance", "STOCHASTIC":"stochastic"}
        if key not in engine.INDICATORS:
            raise ValueError(f"Unknown indicator: {name}")
        return getattr(engine, aliases.get(key,key.lower()))(**kwargs)

__all__ = ["IndicatorEngine", "IndicatorInputError"]

from .market_data_adapter import calculate_market_indicator_snapshot
