from src.indicators import registry
from src.indicators.mother_catalog import build_mapped_catalog


def test_five_mother_references_map_to_registered_functions():
    mapped = build_mapped_catalog(registry.CATALOG)
    wanted = {
        "Elder Ray Index": "ELDER_RAY",
        "Relative Momentum Index": "RMI",
        "Keltner Channels": "KELTNER",
        "Donchian Channels": "DONCHIAN",
        "Standard Deviation": "ROLLING_STD",
    }
    by_name = {item["exact_name"]: item for item in mapped}
    for name, key in wanted.items():
        assert by_name[name]["implementation_key"] == key
        assert by_name[name]["implementation_status"] == "implemented"
        assert key in registry.FUNCTIONS
        assert callable(registry.FUNCTIONS[key])


def test_existing_calculations_are_executable_and_aligned():
    close = [10, 11, 12, 11, 13, 14, 13, 15]
    high = [x + 1 for x in close]
    low = [x - 1 for x in close]
    assert len(registry.FUNCTIONS["ELDER_RAY"](high, low, close, period=3)["bull_power"]) == len(close)
    assert len(registry.FUNCTIONS["RMI"](close, period=3, momentum_period=1)) == len(close)
    assert set(registry.FUNCTIONS["KELTNER"](high, low, close, close, [1.0]*len(close))) == {"middle", "upper", "lower"}
    assert len(registry.FUNCTIONS["DONCHIAN"](high, low, period=3)["upper"]) == len(close)
    assert len(registry.FUNCTIONS["ROLLING_STD"](close, period=3)) == len(close)
