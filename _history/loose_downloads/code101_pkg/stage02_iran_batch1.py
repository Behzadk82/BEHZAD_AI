"""Stage 02 Iran-market indicators, batch 1. Pure calculations; no fabricated data."""
from __future__ import annotations
import math

class IranIndicatorInputError(ValueError):
    pass

def _series(values, name, *, nonnegative=False, integer=False):
    try:
        out = []
        for value in values:
            if value is None:
                out.append(None)
                continue
            number = float(value)
            if not math.isfinite(number):
                raise IranIndicatorInputError(f"{name} contains non-finite value")
            if nonnegative and number < 0:
                raise IranIndicatorInputError(f"{name} cannot be negative")
            if integer and not number.is_integer():
                raise IranIndicatorInputError(f"{name} must contain whole counts")
            out.append(number)
        return out
    except TypeError as exc:
        raise IranIndicatorInputError(f"{name} must be an iterable series") from exc
    except (ValueError, OverflowError) as exc:
        if isinstance(exc, IranIndicatorInputError):
            raise
        raise IranIndicatorInputError(f"{name} must be numeric or null") from exc

def _aligned(*series):
    if len({len(values) for values in series}) != 1:
        raise IranIndicatorInputError("input series lengths must match")

def _ratio_series(numerator, denominator):
    return [None if a is None or b is None or b == 0 else a / b
            for a, b in zip(numerator, denominator)]

def retail_vs_institutional_buying_power(retail_buy_value, retail_buyers,
                                         institutional_buy_value, institutional_buyers):
    """Average retail buy value per buyer / average institutional buy value per buyer."""
    rv = _series(retail_buy_value, "retail_buy_value", nonnegative=True)
    rc = _series(retail_buyers, "retail_buyers", nonnegative=True, integer=True)
    iv = _series(institutional_buy_value, "institutional_buy_value", nonnegative=True)
    ic = _series(institutional_buyers, "institutional_buyers", nonnegative=True, integer=True)
    _aligned(rv, rc, iv, ic)
    retail_avg = _ratio_series(rv, rc)
    inst_avg = _ratio_series(iv, ic)
    return _ratio_series(retail_avg, inst_avg)

def retail_vs_institutional_selling_power(retail_sell_value, retail_sellers,
                                          institutional_sell_value, institutional_sellers):
    """Average retail sell value per seller / average institutional sell value per seller."""
    rv = _series(retail_sell_value, "retail_sell_value", nonnegative=True)
    rc = _series(retail_sellers, "retail_sellers", nonnegative=True, integer=True)
    iv = _series(institutional_sell_value, "institutional_sell_value", nonnegative=True)
    ic = _series(institutional_sellers, "institutional_sellers", nonnegative=True, integer=True)
    _aligned(rv, rc, iv, ic)
    retail_avg = _ratio_series(rv, rc)
    inst_avg = _ratio_series(iv, ic)
    return _ratio_series(retail_avg, inst_avg)

def retail_average_buy_value(retail_buy_value, retail_buyers):
    """Average buy transaction value per retail buyer/counterparty count."""
    value = _series(retail_buy_value, "retail_buy_value", nonnegative=True)
    count = _series(retail_buyers, "retail_buyers", nonnegative=True, integer=True)
    _aligned(value, count)
    return _ratio_series(value, count)

def retail_average_sell_value(retail_sell_value, retail_sellers):
    """Average sell transaction value per retail seller/counterparty count."""
    value = _series(retail_sell_value, "retail_sell_value", nonnegative=True)
    count = _series(retail_sellers, "retail_sellers", nonnegative=True, integer=True)
    _aligned(value, count)
    return _ratio_series(value, count)

def buyer_seller_count_ratio(buyer_count, seller_count):
    """Number of buyers divided by number of sellers."""
    buyers = _series(buyer_count, "buyer_count", nonnegative=True, integer=True)
    sellers = _series(seller_count, "seller_count", nonnegative=True, integer=True)
    _aligned(buyers, sellers)
    return _ratio_series(buyers, sellers)

INDICATORS = {
    "IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER": ("iran_market", "retail_buy_value,retail_buyers,institutional_buy_value,institutional_buyers", "none", "Average retail purchase value per buyer divided by institutional average"),
    "IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER": ("iran_market", "retail_sell_value,retail_sellers,institutional_sell_value,institutional_sellers", "none", "Average retail sale value per seller divided by institutional average"),
    "IRAN_RETAIL_AVERAGE_BUY_VALUE": ("iran_market", "retail_buy_value,retail_buyers", "none", "Retail buy value per buyer"),
    "IRAN_RETAIL_AVERAGE_SELL_VALUE": ("iran_market", "retail_sell_value,retail_sellers", "none", "Retail sell value per seller"),
    "IRAN_BUYER_SELLER_COUNT_RATIO": ("iran_market", "buyer_count,seller_count", "none", "Buyer count divided by seller count"),
}
FUNCTIONS = {
    "IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER": retail_vs_institutional_buying_power,
    "IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER": retail_vs_institutional_selling_power,
    "IRAN_RETAIL_AVERAGE_BUY_VALUE": retail_average_buy_value,
    "IRAN_RETAIL_AVERAGE_SELL_VALUE": retail_average_sell_value,
    "IRAN_BUYER_SELLER_COUNT_RATIO": buyer_seller_count_ratio,
}
