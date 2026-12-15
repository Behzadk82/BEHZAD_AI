from src.indicators import registry
from src.indicators.mother_catalog import build_mapped_catalog
from src.indicators.advanced_service import AdvancedIndicatorService


def test_first_five_mother_references_map_to_existing_independent_functions():
    rows = build_mapped_catalog(registry.CATALOG)
    wanted = {
        "01.2.1.018": "VORTEX",
        "01.2.1.022": "LINEAR_REGRESSION_INDICATOR",
        "01.2.2.003": "STOCHASTIC",
        "01.2.2.012": "RVI",
        "01.2.2.013": "CMO",
    }
    by_id = {row["reference_id"]: row for row in rows}
    for ref_id, key in wanted.items():
        assert by_id[ref_id]["implementation_status"] == "implemented"
        assert by_id[ref_id]["implementation_key"] == key
        assert callable(registry.FUNCTIONS[key])
    assert len({by_id[x]["reference_id"] for x in wanted}) == 5


def test_five_indicators_dispatch_through_service_without_persistence():
    svc = AdvancedIndicatorService.__new__(AdvancedIndicatorService)
    base = list(range(1, 41))
    high = [x + 2 for x in base]
    low = [x - 2 for x in base]
    close = base
    open_ = [x - 0.5 for x in base]
    cases = [
        ("VORTEX", {"high": high, "low": low, "close": close}, {"period": 5}, {"vortex_plus", "vortex_minus"}),
        ("LINEAR_REGRESSION_INDICATOR", {"values": close}, {"period": 5}, {"slope", "intercept", "r_squared"}),
        ("STOCHASTIC", {"high": high, "low": low, "close": close}, {"k_period": 5, "d_period": 3}, {"k", "d"}),
        ("RVI", {"open": open_, "high": high, "low": low, "close": close}, {"period": 5, "signal": 3}, {"rvi", "signal"}),
        ("CMO", {"close": close}, {"period": 5}, {"value"}),
    ]
    for name, inputs, params, expected in cases:
        result = svc.calculate(name, inputs, params, persist=False)
        assert result["persisted"] is False
        assert result["trading_signal"] is False
        assert set(result["outputs"]) == expected
        assert all(len(series) == len(close) for series in result["outputs"].values())
