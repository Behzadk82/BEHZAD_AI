from .engine import real_interest_rate, yoy_change, correlation, rolling_correlation, beta, MacroInputError

from .engine import (
    yield_curve_slope,
    rate_differential,
    inflation_adjusted_return,
    series_change,
    intermarket_correlations,
    macro_intermarket_snapshot,
)


from .catalog import MACRO_INDICATOR_CATALOG, get_indicator_definition, list_indicators
from .repository import MacroRepository, MacroRepositoryError
from .engine import (
    align_macro_series,
    lagged_correlation,
    macro_shock_transmission_analysis,
    derive_macro_metrics,
)
