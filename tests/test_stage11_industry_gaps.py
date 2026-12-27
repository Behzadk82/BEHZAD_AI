"""Stage 11 industry analysis gaps: finiteness probing and the company bundle
that couples a company, its industry and an optional peer comparison.

Targets with no test reference: `isfinite_number`, `industry_company_bundle`.
Both are used by the higher-level industry analysis, so their contract is
checked directly: a bundle must never invent a peer comparison when no peers
were supplied.
"""

from __future__ import annotations

import pytest

from src.market_intelligence.industry import (
    industry_company_bundle,
    isfinite_number,
    peer_comparison,
)

COMPANY = {"revenue": 100.0, "net_income": 12.0}
PEERS = [{"revenue": 80.0, "net_income": 8.0}, {"revenue": 120.0, "net_income": 15.0}]


def test_isfinite_number_accepts_numeric_strings_and_numbers():
    assert isfinite_number(0) is True
    assert isfinite_number(-1.5) is True
    assert isfinite_number("3.25") is True


def test_isfinite_number_rejects_boolean_nan_infinity_and_text():
    assert isfinite_number(True) is False
    assert isfinite_number(float("nan")) is False
    assert isfinite_number(float("inf")) is False
    assert isfinite_number("not-a-number") is False
    assert isfinite_number(None) is False


def test_industry_company_bundle_without_peers_reports_no_comparison():
    bundle = industry_company_bundle(COMPANY, {"name": "steel"})

    assert bundle["company"] == COMPANY
    assert bundle["industry"] == {"name": "steel"}
    assert bundle["peer_comparison"] is None


def test_industry_company_bundle_computes_peer_comparison_when_peers_exist():
    bundle = industry_company_bundle(COMPANY, {"name": "steel"}, peers=PEERS)

    comparison = bundle["peer_comparison"]
    assert set(comparison) == set(COMPANY)
    assert comparison["revenue"] == {
        "subject": 100.0,
        "peer_mean": pytest.approx(100.0),
        "peer_count": 2,
    }
    assert comparison["net_income"]["subject"] == 12.0
    assert comparison["net_income"]["peer_mean"] == pytest.approx(11.5)


def test_industry_company_bundle_skips_missing_peer_metrics():
    bundle = industry_company_bundle(COMPANY, {}, peers=[{"revenue": 50.0}])

    assert bundle["peer_comparison"]["revenue"]["peer_count"] == 1
    assert bundle["peer_comparison"]["revenue"]["peer_mean"] == pytest.approx(50.0)
    assert bundle["peer_comparison"]["net_income"] == {
        "subject": 12.0,
        "peer_mean": None,
        "peer_count": 0,
    }


def test_industry_company_bundle_surfaces_invalid_peer_values():
    with pytest.raises(ValueError, match="peer.revenue"):
        industry_company_bundle(COMPANY, {}, peers=[{"revenue": float("nan")}])
    with pytest.raises(ValueError, match="peer observations required"):
        peer_comparison(COMPANY, [], ["revenue"])
