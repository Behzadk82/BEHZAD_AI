"""Stage 15 deep acceptance tests for derivative pricing, quotes and analytics.

Verifies every public function of ``src.derivatives.pricing``,
``src.derivatives.market_data`` and ``src.derivatives.engine`` against
textbook Black-Scholes benchmarks, closed-form identities and explicit
validation contracts, including regression coverage for non-finite inputs
that previously produced silent NaN prices or raw type errors.
"""
from __future__ import annotations

import math

import pytest

from src.derivatives import engine, market_data, pricing


# ---------------------------------------------------------------------------
# pricing.py
# ---------------------------------------------------------------------------

def test_forward_price_matches_continuous_compounding():
    assert pricing.forward_price(100, 0.05, 1) == pytest.approx(100 * math.exp(0.05))
    assert pricing.forward_price(100, 0.05, 1) == pytest.approx(105.12710963760242)
    # (rate - dividend) = 0.02
    assert pricing.forward_price(100, 0.05, 1, 0.03) == pytest.approx(100 * math.exp(0.02))
    assert pricing.forward_price(100, 0.05, 0) == pytest.approx(100.0)


@pytest.mark.parametrize(
    "args",
    [
        (100, float("nan"), 1),
        (100, float("inf"), 1),
        (100, "0.05", 1),
        (True, 0.05, 1),
        (100, 0.05, -1),
        (100, 0.05, float("nan")),
        (0, 0.05, 1),
        (-100, 0.05, 1),
    ],
)
def test_forward_price_rejects_invalid_inputs(args):
    """Regression: non-finite rate or maturity used to return a NaN forward price."""
    with pytest.raises(ValueError):
        pricing.forward_price(*args)


def test_swap_fixed_rate_matches_closed_form():
    # annuity = 0.99*0.5 + 0.97*0.5 = 0.98 ; (1 - 0.97) / 0.98
    rate = pricing.swap_fixed_rate([0.99, 0.97], [0.5, 0.5])
    assert rate == pytest.approx((1 - 0.97) / 0.98)
    assert rate == pytest.approx(0.030612244897959183)


@pytest.mark.parametrize(
    "factors,accruals",
    [
        ([], []),
        ([0.99], [0.5, 0.5]),
        ([0.99, 0.0], [0.5, 0.5]),
        ([0.99, 0.97], [0.5, -0.5]),
        ([0.99, float("nan")], [0.5, 0.5]),
        ("0.99", [0.5]),
    ],
)
def test_swap_fixed_rate_rejects_invalid_schedules(factors, accruals):
    with pytest.raises(ValueError):
        pricing.swap_fixed_rate(factors, accruals)


def test_black_scholes_matches_textbook_benchmark():
    # Standard benchmark: S=K=100, r=5%, sigma=20%, T=1.
    call = pricing.black_scholes(100, 100, 0.05, 0.2, 1, "call")
    put = pricing.black_scholes(100, 100, 0.05, 0.2, 1, "put")
    assert call["price"] == pytest.approx(10.450583572185565, rel=1e-9)
    assert put["price"] == pytest.approx(5.573526022256971, rel=1e-9)
    assert call["delta"] == pytest.approx(0.6368306511756191, rel=1e-9)
    assert put["delta"] == pytest.approx(-0.3631693488243809, rel=1e-9)
    assert call["gamma"] == pytest.approx(0.018762017345846895, rel=1e-9)
    assert call["vega_per_1vol_point"] == pytest.approx(0.3752403469169379, rel=1e-9)
    assert call["theta_per_day"] == pytest.approx(-0.01757267820941972, rel=1e-9)
    assert call["rho_per_1rate_point"] == pytest.approx(0.5323248154537634, rel=1e-9)
    assert call["model"] == "BLACK_SCHOLES"
    assert call["assumptions"] == [
        "European exercise",
        "constant volatility",
        "continuous rates and dividend yield",
    ]


def test_black_scholes_satisfies_put_call_parity():
    call = pricing.black_scholes(100, 100, 0.05, 0.2, 1, "call")["price"]
    put = pricing.black_scholes(100, 100, 0.05, 0.2, 1, "put")["price"]
    expected = 100 - 100 * math.exp(-0.05)
    assert call - put == pytest.approx(expected, abs=1e-10)


@pytest.mark.parametrize(
    "args",
    [
        (100, 100, 0.03, 0.2, 0),          # zero maturity
        (100, 100, 0.03, 0.0, 1),          # zero volatility
        (100, 100, 0.03, -0.2, 1),         # negative volatility
        (0, 100, 0.03, 0.2, 1),            # zero spot
        (100, 0, 0.03, 0.2, 1),            # zero strike
        (100, 100, float("nan"), 0.2, 1),  # NaN rate
        (100, 100, 0.03, 0.2, float("inf")),  # infinite maturity
        (100, 100, 0.03, 0.2, 1, "warrant"),  # unknown option style
        (True, 100, 0.03, 0.2, 1),
    ],
)
def test_black_scholes_rejects_invalid_inputs(args):
    with pytest.raises(ValueError):
        pricing.black_scholes(*args)


def test_implied_volatility_round_trip():
    price = pricing.black_scholes(100, 105, 0.02, 0.31, 0.7, "call")["price"]
    assert pricing.implied_volatility(price, 100, 105, 0.02, 0.7, "call") == pytest.approx(
        0.31, abs=1e-6
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"market_price": -1.0},
        {"market_price": float("nan")},
        {"market_price": True},
        {"market_price": 1.0, "max_iterations": 0},
        {"market_price": 1.0, "tolerance": 0.0},
    ],
)
def test_implied_volatility_rejects_invalid_controls(kwargs):
    controls = {"market_price": 5.0}
    controls.update(kwargs)
    with pytest.raises(ValueError):
        pricing.implied_volatility(
            controls["market_price"], 100, 100, 0.03, 1, "call",
            tolerance=controls.get("tolerance", 1e-8),
            max_iterations=controls.get("max_iterations", 200),
        )


def test_implied_volatility_reports_non_convergence():
    # A deep in-the-money quote below intrinsic value has no model solution.
    with pytest.raises(ValueError):
        pricing.implied_volatility(0.5, 100, 50, 0.03, 1, "call")


def test_validate_option_quote_contract():
    valid = pricing.validate_option_quote(100, 100, 1, 2, 3)
    assert valid == {"valid": True, "issues": [], "mid": 2.5}
    assert pricing.validate_option_quote(100, 100, 1, 3, 2)["issues"] == ["INVALID_BID_ASK"]
    assert pricing.validate_option_quote(-1, 100, 1, 2, 3)["issues"] == [
        "NON_POSITIVE_UNDERLYING_OR_STRIKE"
    ]
    assert pricing.validate_option_quote(100, 100, 0, 2, 3)["issues"] == ["NON_POSITIVE_MATURITY"]
    assert pricing.validate_option_quote(100, 100, 1, 2, 3, -1)["issues"] == [
        "NEGATIVE_LAST_PRICE"
    ]
    invalid = pricing.validate_option_quote(100, 100, 1, float("nan"), 3)
    assert invalid["valid"] is False
    assert invalid["issues"] == ["NON_FINITE_OR_NON_NUMERIC_INPUT"]
    assert invalid["mid"] is None


# ---------------------------------------------------------------------------
# market_data.py
# ---------------------------------------------------------------------------

def _contract(**overrides):
    record = {
        "contract_code": "C1",
        "underlying_code": "X",
        "expiry_date": "2027-01-01",
        "strike": 100,
        "option_type": "CALL",
        "multiplier": 100,
        "source_id": "EXCHANGE",
        "observed_at": "2026-12-14T10:00:00Z",
    }
    record.update(overrides)
    return record


def test_validate_contract_accepts_complete_record():
    assert market_data.validate_contract(_contract()) == {"valid": True, "issues": []}


def test_validate_contract_reports_missing_fields():
    result = market_data.validate_contract(_contract(source_id="", strike=None))
    assert result["valid"] is False
    assert result["issues"] == ["MISSING:strike,source_id"]


def test_validate_contract_rejects_bad_values():
    assert market_data.validate_contract(_contract(option_type="WARRANT"))["issues"] == [
        "INVALID_OPTION_TYPE"
    ]
    assert market_data.validate_contract(_contract(multiplier=0))["issues"] == [
        "INVALID_STRIKE_OR_MULTIPLIER"
    ]
    # Regression: NaN strike used to pass because NaN comparisons are False.
    assert market_data.validate_contract(_contract(strike=float("nan")))["issues"] == [
        "INVALID_STRIKE_OR_MULTIPLIER"
    ]
    assert market_data.validate_contract(_contract(strike="abc"))["issues"] == [
        "INVALID_STRIKE_OR_MULTIPLIER"
    ]
    assert market_data.validate_contract(None)["issues"] == ["INVALID_RECORD"]


def test_validate_vol_surface_accepts_clean_points():
    points = [
        {"expiry": "2027-01-01", "strike": 100, "implied_volatility": 0.2, "source_id": "x"},
        {"expiry": "2027-01-01", "strike": 110, "implied_volatility": 0.24, "source_id": "x"},
    ]
    result = market_data.validate_vol_surface(points)
    assert result == {"valid": True, "issues": [], "point_count": 2}


def test_validate_vol_surface_reports_issue_codes():
    duplicate = [
        {"expiry": "2027-01-01", "strike": 100, "implied_volatility": 0.2, "source_id": "x"},
        {"expiry": "2027-01-01", "strike": 100, "implied_volatility": 0.22, "source_id": "x"},
    ]
    assert market_data.validate_vol_surface(duplicate)["issues"] == ["DUPLICATE_EXPIRY_STRIKE"]
    assert market_data.validate_vol_surface(
        [{"expiry": "e", "strike": 1, "implied_volatility": 0.0, "source_id": "x"}]
    )["issues"] == ["INVALID_IV"]
    # Regression: NaN implied volatility used to pass the <= 0 comparison.
    assert market_data.validate_vol_surface(
        [{"expiry": "e", "strike": 1, "implied_volatility": float("nan"), "source_id": "x"}]
    )["issues"] == ["INVALID_IV"]
    assert market_data.validate_vol_surface(
        [{"expiry": "e", "strike": 1, "implied_volatility": 0.2, "source_id": ""}]
    )["issues"] == ["MISSING_SOURCE_ID"]
    assert market_data.validate_vol_surface([None])["issues"] == ["INVALID_POINT"]
    assert market_data.validate_vol_surface([])["issues"] == ["EMPTY_SURFACE"]


def test_term_structure_median_by_expiry():
    surface = [
        {"expiry": "2027-01-01", "implied_volatility": 0.2},
        {"expiry": "2027-01-01", "implied_volatility": 0.24},
        {"expiry": "2027-01-01", "implied_volatility": 0.22},
        {"expiry": "2027-06-01", "implied_volatility": 0.3},
        {"expiry": "2027-06-01", "implied_volatility": 0.4},
    ]
    result = market_data.term_structure(surface)
    assert result == [
        {"expiry": "2027-01-01", "median_iv": pytest.approx(0.22), "quotes": 3},
        {"expiry": "2027-06-01", "median_iv": pytest.approx(0.35), "quotes": 2},
    ]


def test_term_structure_skips_unusable_points():
    surface = [
        {"expiry": "e", "implied_volatility": float("nan")},
        {"expiry": "e", "implied_volatility": 0.2},
        {"expiry": "e", "implied_volatility": None},
        {"expiry": "e", "implied_volatility": "0.3"},
        None,
    ]
    assert market_data.term_structure(surface) == [
        {"expiry": "e", "median_iv": pytest.approx(0.2), "quotes": 1}
    ]
    assert market_data.term_structure([]) == []


# ---------------------------------------------------------------------------
# engine.py
# ---------------------------------------------------------------------------

def test_engine_matches_pricing_black_scholes():
    price = engine.black_scholes_price(100, 100, 1, 0.05, 0.2, "call")
    assert price == pytest.approx(pricing.black_scholes(100, 100, 0.05, 0.2, 1, "call")["price"])
    put = engine.black_scholes_price(100, 100, 1, 0.05, 0.2, "put")
    assert put == pytest.approx(pricing.black_scholes(100, 100, 0.05, 0.2, 1, "put")["price"])
    # Uppercase option types are normalised.
    assert engine.black_scholes_price(100, 100, 1, 0.05, 0.2, "CALL") == pytest.approx(price)


def test_engine_expiry_and_zero_volatility_limits():
    assert engine.black_scholes_price(110, 100, 0, 0.05, 0.2, "call") == pytest.approx(10.0)
    assert engine.black_scholes_price(90, 100, 0, 0.05, 0.2, "call") == pytest.approx(0.0)
    assert engine.black_scholes_price(90, 100, 0, 0.05, 0.2, "put") == pytest.approx(10.0)
    # Zero volatility -> discounted intrinsic value.
    assert engine.black_scholes_price(110, 100, 1, 0.05, 0.0, "call") == pytest.approx(
        110 - 100 * math.exp(-0.05)
    )
    assert engine.black_scholes_price(90, 100, 1, 0.05, 0.0, "put") == pytest.approx(
        100 * math.exp(-0.05) - 90
    )


@pytest.mark.parametrize(
    "args",
    [
        (0, 100, 1, 0.05, 0.2),
        (100, 0, 1, 0.05, 0.2),
        (100, 100, -1, 0.05, 0.2),
        (100, 100, 1, 0.05, -0.2),
        (100, 100, 1, float("nan"), 0.2),
        ("abc", 100, 1, 0.05, 0.2),
        (100, 100, 1, 0.05, 0.2, "warrant"),
    ],
)
def test_engine_price_rejects_invalid_inputs(args):
    with pytest.raises(ValueError):
        engine.black_scholes_price(*args)


def test_put_call_parity_residual_is_zero_for_model_prices():
    call = engine.black_scholes_price(100, 95, 0.5, 0.03, 0.25, "call")
    put = engine.black_scholes_price(100, 95, 0.5, 0.03, 0.25, "put")
    result = engine.put_call_parity(call, put, 100, 95, 0.03, 0.5)
    assert result["call_minus_put"] == pytest.approx(call - put)
    assert result["theoretical_difference"] == pytest.approx(100 - 95 * math.exp(-0.015))
    assert result["parity_residual"] == pytest.approx(0.0, abs=1e-10)
    with pytest.raises(ValueError):
        engine.put_call_parity(-1, put, 100, 95, 0.03, 0.5)
    with pytest.raises(ValueError):
        engine.put_call_parity(call, put, 0, 95, 0.03, 0.5)


def test_engine_greeks_match_pricing_greeks():
    greeks = engine.option_greeks(100, 100, 1, 0.05, 0.2, "call")
    reference = pricing.black_scholes(100, 100, 0.05, 0.2, 1, "call")
    assert greeks["delta"] == pytest.approx(reference["delta"])
    assert greeks["gamma"] == pytest.approx(reference["gamma"])
    assert greeks["vega_per_1pct"] == pytest.approx(reference["vega_per_1vol_point"])
    assert greeks["theta_per_day"] == pytest.approx(reference["theta_per_day"])
    assert greeks["rho_per_1pct"] == pytest.approx(reference["rho_per_1rate_point"])
    put = engine.option_greeks(100, 100, 1, 0.05, 0.2, "put")
    assert put["delta"] == pytest.approx(reference["delta"] - 1)
    assert put["gamma"] == pytest.approx(reference["gamma"])
    with pytest.raises(ValueError):
        engine.option_greeks(100, 100, 1, 0.05, 0.0, "call")


def test_engine_implied_volatility_round_trip_and_bounds():
    price = engine.black_scholes_price(100, 105, 0.7, 0.02, 0.31)
    assert engine.implied_volatility(price, 100, 105, 0.7, 0.02) == pytest.approx(0.31, abs=1e-6)
    with pytest.raises(ValueError):
        engine.implied_volatility(-1.0, 100, 105, 0.7, 0.02)
    with pytest.raises(ValueError):
        engine.implied_volatility(1.0, 100, 100, 0.03, 1, "call")  # below model lower bound


def test_futures_basis_and_curve_classification():
    assert engine.futures_basis(105, 100) == {
        "absolute_basis": pytest.approx(5.0),
        "percentage_basis": pytest.approx(0.05),
    }
    with pytest.raises(ValueError):
        engine.futures_basis(105, 0)
    assert engine.futures_curve_classification([100, 102, 105])["classification"] == "contango"
    assert engine.futures_curve_classification([100, 98, 95])["classification"] == "backwardation"
    assert engine.futures_curve_classification([100, 102, 99])["classification"] == "mixed"
    assert engine.futures_curve_classification([100, 0])["classification"] == "invalid_nonpositive_prices"
    with pytest.raises(ValueError):
        engine.futures_curve_classification([100])
    with pytest.raises(ValueError):
        engine.futures_curve_classification([100, float("nan")])


def test_volatility_skew_sorts_by_strike():
    assert engine.volatility_skew([110, 100, 90], [0.24, 0.2, 0.22]) == [
        {"strike": 90.0, "implied_volatility": 0.22},
        {"strike": 100.0, "implied_volatility": 0.2},
        {"strike": 110.0, "implied_volatility": 0.24},
    ]
    with pytest.raises(ValueError):
        engine.volatility_skew([100, 110], [0.2])
    with pytest.raises(ValueError):
        engine.volatility_skew([100, 0], [0.2, 0.24])


def test_hedging_units_formula():
    # -500 / (0.5 * 100) = -10 contracts
    assert engine.hedging_units(500, 0.5, 100) == pytest.approx(-10.0)
    assert engine.hedging_units(-500, 0.5, 100) == pytest.approx(10.0)
    with pytest.raises(ValueError):
        engine.hedging_units(500, 0.0, 100)
    with pytest.raises(ValueError):
        engine.hedging_units(500, 0.5, 0)
