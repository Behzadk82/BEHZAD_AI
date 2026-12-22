import math
import pytest

from src.valuation.engine import (
    phase_051_relative_valuation,
    valuation_stage_05_execute,
)


def sample():
    return {
        "subject": {
            "net_income": 100.0,
            "book_value": 500.0,
            "revenue": 800.0,
            "ebitda": 160.0,
            "sales": 800.0,
            "net_debt": 100.0,
            "shares_outstanding": 50.0,
        },
        "peers": [
            {"multiples": {"PE": 10, "PB": 2.5, "PS": 1.0,
                           "EV_EBITDA": 7.3333333333, "EV_SALES": 1.375}},
            {"multiples": {"PE": 15, "PB": 3.0, "PS": 1.5,
                           "EV_EBITDA": 8.0, "EV_SALES": 1.6}},
            {"multiples": {"PE": 9, "PB": 3.0, "PS": 1.5,
                           "EV_EBITDA": 7.0, "EV_SALES": 1.75}},
        ],
    }


def test_relative_valuation_medians_and_equity_conversion():
    result = phase_051_relative_valuation(sample())
    assert result["status"] == "calculated"
    assert result["results"]["PE"]["peer_median_multiple"] == 10
    assert result["results"]["PB"]["peer_median_multiple"] == 3
    assert result["results"]["PS"]["peer_median_multiple"] == 1.5
    assert result["results"]["EV_EBITDA"]["peer_median_multiple"] == pytest.approx(7.3333333333)
    assert result["results"]["EV_SALES"]["peer_median_multiple"] == 1.6
    assert result["results"]["EV_EBITDA"]["implied_equity_value"] == pytest.approx(1073.333333328)
    assert result["results"]["EV_EBITDA"]["implied_value_per_share"] == pytest.approx(21.46666666656)
    assert len(result["provenance"]["sha256"]) == 64


def test_relative_valuation_missing_inputs_remain_unavailable():
    data = sample()
    data["subject"].pop("book_value")
    data["peers"][0]["multiples"].pop("PB")
    data["peers"][1]["multiples"].pop("PB")
    data["peers"][2]["multiples"].pop("PB")
    result = phase_051_relative_valuation(data)
    assert result["status"] == "partial"
    assert result["results"]["PB"]["status"] == "unavailable"


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1, 0])
def test_relative_valuation_rejects_invalid_peer_multiples(bad):
    data = sample()
    data["peers"][0]["multiples"]["PE"] = bad
    with pytest.raises(ValueError):
        phase_051_relative_valuation(data)


def test_stage05_executor_routes_peer_data_through_existing_relative_id():
    data = sample()
    output = valuation_stage_05_execute({"VAL-5.2-01": data})
    item = next(x for x in output["results"] if x["id"] == "VAL-5.2-01")
    assert item["status"] == "partial" or item["status"] == "calculated"
    assert item["method"] == "RELATIVE_VALUATION_MULTI_MULTIPLE"
