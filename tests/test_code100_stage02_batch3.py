from src.indicators import registry
from src.indicators.mother_catalog import build_mapped_catalog


def test_five_mother_references_are_registered_and_mapped():
    expected = {
        "Negative Volume Index": "NVI",
        "Positive Volume Index": "PVI",
        "Volume Rate of Change": "VOLUME_ROC",
        "Support and Resistance Zones": "SUPPORT_RESISTANCE_ZONES",
        "Market Structure High/Low": "MARKET_STRUCTURE",
    }
    rows = {x["exact_name"]: x for x in build_mapped_catalog(registry.CATALOG)}
    for name, key in expected.items():
        assert rows[name]["implementation_key"] == key
        assert rows[name]["implementation_status"] == "implemented"
        assert callable(registry.FUNCTIONS[key])


def test_nvi_pvi_volume_roc_calculations():
    close = [10, 11, 10, 12, 13, 12]
    volume = [100, 90, 110, 100, 120, 80]
    nvi = registry.FUNCTIONS["NVI"](close, volume)
    pvi = registry.FUNCTIONS["PVI"](close, volume)
    roc = registry.FUNCTIONS["VOLUME_ROC"](volume, period=2)
    assert len(nvi) == len(pvi) == len(roc) == len(close)
    assert nvi[1] > nvi[0]       # price rose while volume fell
    assert pvi[1] == pvi[0]      # volume fell: PVI unchanged
    assert abs(roc[2] - 10.0) < 1e-10  # 110 vs 100 two bars earlier


def test_support_resistance_and_market_structure():
    high = [10, 12, 11, 13, 12, 14, 13, 15, 14]
    low = [8, 9, 8, 10, 9, 11, 10, 12, 11]
    zones = registry.FUNCTIONS["SUPPORT_RESISTANCE_ZONES"](
        high, low, tolerance_pct=20.0, min_touches=2
    )
    structure = registry.FUNCTIONS["MARKET_STRUCTURE"](high, low, left=1, right=1)
    assert isinstance(zones, list)
    assert set(structure) == {"structure", "fractals"}
    assert len(structure["structure"]) == len(high)
