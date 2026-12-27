"""Contract tests for the indicator family modules (Stage 02).

`src/indicators/trend.py`, `momentum.py`, `volume.py`, `volatility.py`,
`statistical.py`, `composite.py`, `cycles.py`, `orderflow.py` and
`price_structure.py` hold the bulk of the indicator library but previously had
no direct test coverage: only the central engine, the advanced layer and the
batch modules were exercised.

These tests assert structural contracts that every family module must satisfy:

* a public indicator with plain series inputs is callable and never raises on
  well-formed data,
* no numeric output is NaN or infinite,
* series outputs keep the input length (with two documented structural
  exceptions),
* invalid input (non-finite values, mismatched lengths, non-positive period)
  is rejected with a ValueError rather than silently producing numbers.

They deliberately do not assert exact indicator values: those belong to the
per-indicator numeric tests and require a reviewed reference implementation.
"""

from __future__ import annotations

import importlib
import inspect
import math

import pytest

FAMILY_MODULES = (
    "trend",
    "momentum",
    "volume",
    "volatility",
    "statistical",
    "composite",
    "cycles",
    "orderflow",
    "price_structure",
)

LENGTH = 80

# Parameter names that accept a plain numeric series in these modules.
SERIES_PARAMS = {
    "close": "close",
    "values": "values",
    "value": "values",
    "x": "x",
    "y": "y",
    "price": "price",
    "high": "high",
    "low": "low",
    "open_": "open_",
    "open": "open",
    "volume": "volume",
    "volume_values": "volume",
}

# Parameters that need structured inputs (orders, snapshots, bins, ...). Those
# functions are covered by their own dedicated tests, not by the generic
# contract below.
UNSUPPORTED_PARAMS = {
    "trades",
    "snapshot",
    "bucket",
    "tick_size",
    "bins",
    "levels",
    "prices",
    "periods",
}

# Two functions intentionally return a different length than their input.
STRUCTURAL_LENGTH_EXCEPTIONS = {
    ("cycles", "spectral_analysis"): "returns the spectrum up to the Nyquist limit",
    ("price_structure", "support_resistance_zones"): "returns discrete zones, not a series",
}


def _fixture_series():
    close = [100.0 + (i % 7) * 0.7 + i * 0.3 for i in range(LENGTH)]
    return {
        "close": close,
        "values": close,
        "x": close,
        "y": [value * 1.01 for value in close],
        "price": close,
        "high": [value + 1.0 for value in close],
        "low": [value - 1.0 for value in close],
        "open_": close,
        "open": close,
        "volume": [1000.0 + i * 5.0 for i in range(LENGTH)],
    }


DATA = _fixture_series()


def _public_functions(module_name: str):
    module = importlib.import_module(f"src.indicators.{module_name}")
    found = []
    for name, obj in vars(module).items():
        if name.startswith("_"):
            continue
        if not inspect.isfunction(obj):
            continue
        if obj.__module__ != module.__name__:
            continue
        found.append((name, obj))
    return sorted(found, key=lambda item: item[0])


def _call_plan(function):
    """Return kwargs for a generic call, or None when the function needs
    structured inputs that this contract test does not model."""
    parameters = list(inspect.signature(function).parameters.values())
    if any(p.kind in (p.VAR_KEYWORD, p.VAR_POSITIONAL) for p in parameters):
        return None
    if any(p.name in UNSUPPORTED_PARAMS for p in parameters):
        return None
    for parameter in parameters:
        if parameter.name in SERIES_PARAMS:
            continue
        if parameter.default is parameter.empty:
            return None
    return {p.name: DATA[SERIES_PARAMS[p.name]] for p in parameters if p.name in SERIES_PARAMS}


CALL_PLANS = []
for _module in FAMILY_MODULES:
    for _name, _function in _public_functions(_module):
        _plan = _call_plan(_function)
        if _plan is not None:
            CALL_PLANS.append((_module, _name, _function, _plan))


def _numeric_leaves(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _numeric_leaves(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _numeric_leaves(item)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield value


def _assert_finite(result, label):
    non_finite = [value for value in _numeric_leaves(result) if not math.isfinite(value)]
    assert not non_finite, f"{label} produced non-finite values: {non_finite[:3]}"


def _series_outputs(result):
    if isinstance(result, (list, tuple)):
        yield result
    elif isinstance(result, dict):
        for value in result.values():
            if isinstance(value, (list, tuple)):
                yield value


def test_every_family_module_exposes_public_indicators():
    for module_name in FAMILY_MODULES:
        functions = _public_functions(module_name)
        assert functions, f"{module_name} exposes no public indicator function"


def test_call_plans_cover_the_majority_of_public_indicators():
    total = sum(len(_public_functions(name)) for name in FAMILY_MODULES)

    assert total >= 150, f"expected a large indicator surface, found {total}"
    assert len(CALL_PLANS) >= 100, f"generic contract covers only {len(CALL_PLANS)} of {total}"


@pytest.mark.parametrize(
    "module_name, function_name, function, kwargs",
    CALL_PLANS,
    ids=[f"{module}.{name}" for module, name, _fn, _kw in CALL_PLANS],
)
def test_indicator_is_callable_and_finite(module_name, function_name, function, kwargs):
    result = function(**kwargs)

    _assert_finite(result, f"{module_name}.{function_name}")

    exception_reason = STRUCTURAL_LENGTH_EXCEPTIONS.get((module_name, function_name))
    for series in _series_outputs(result):
        if exception_reason:
            assert 0 < len(series) <= LENGTH, f"{module_name}.{function_name}: {exception_reason}"
        else:
            assert len(series) == LENGTH, (
                f"{module_name}.{function_name} returned {len(series)} values for "
                f"{LENGTH} inputs"
            )


@pytest.mark.parametrize(
    "module_name, function_name, kwargs",
    [
        ("trend", "smma", {"values": [1.0, 2.0, float("nan")]}),
        ("trend", "vwma", {"close": [1.0, 2.0, 3.0], "volume": [1.0, 2.0]}),
        ("momentum", "momentum", {"close": [1.0, 2.0, float("inf")]}),
        ("volume", "volume_sma", {"values": [1.0, 2.0, 3.0], "period": 0}),
        ("volatility", "bollinger_bandwidth", {"close": [1.0, 2.0, 3.0], "period": True}),
        ("statistical", "standard_score", {"values": [1.0, 2.0, 3.0], "period": -1}),
        ("cycles", "sinewave_indicator", {"values": [1.0, 2.0, 3.0], "period": 0}),
        (
            "price_structure",
            "pivot_points",
            {"high": [1.0, 2.0], "low": [1.0, 2.0, 3.0], "close": [1.0, 2.0, 3.0]},
        ),
    ],
)
def test_invalid_input_is_rejected_with_value_error(module_name, function_name, kwargs):
    module = importlib.import_module(f"src.indicators.{module_name}")
    function = getattr(module, function_name)

    with pytest.raises(ValueError):
        function(**kwargs)


def test_input_error_types_are_value_errors():
    for module_name in FAMILY_MODULES:
        module = importlib.import_module(f"src.indicators.{module_name}")
        error_type = getattr(module, "IndicatorInputError", None)
        if error_type is None:
            candidates = [
                obj
                for obj in vars(module).values()
                if isinstance(obj, type) and issubclass(obj, ValueError) and obj is not ValueError
            ]
            assert candidates, f"{module_name} defines no ValueError subclass for input errors"
            error_type = candidates[0]
        assert issubclass(error_type, ValueError)


def test_composite_family_rejects_non_finite_input_like_other_families():
    """composite previously returned None-filled output for non-finite input
    while every other family rejected it. The families now share one contract."""
    from src.indicators import composite

    with pytest.raises(ValueError):
        composite.qqe([1.0, 2.0, float("nan"), 4.0, 5.0])


@pytest.mark.parametrize("period", [0, -3, True, 2.5, "5"])
def test_composite_family_rejects_invalid_period(period):
    from src.indicators import composite

    with pytest.raises(ValueError):
        composite.ttm_squeeze(DATA["close"], DATA["high"], DATA["low"], period=period)


def test_composite_family_still_accepts_valid_input():
    from src.indicators import composite

    result = composite.ttm_squeeze(DATA["close"], DATA["high"], DATA["low"], period=20)

    assert isinstance(result, dict)
    for series in result.values():
        if isinstance(series, (list, tuple)):
            assert len(series) == LENGTH
