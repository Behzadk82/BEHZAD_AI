from __future__ import annotations
import math
class ValuationInputError(ValueError): pass
def _f(x,n):
    try: v=float(x)
    except (TypeError,ValueError): raise ValuationInputError(f"{n} must be numeric")
    if not math.isfinite(v): raise ValuationInputError(f"{n} must be finite")
    return v
def dcf_value(cash_flows,discount_rate,terminal_growth=0.0,terminal_multiple=None):
    if not isinstance(cash_flows,(list,tuple)) or not cash_flows: raise ValuationInputError("cash_flows must be non-empty")
    cfs=[_f(x,"cash flow") for x in cash_flows]; r=_f(discount_rate,"discount_rate"); g=_f(terminal_growth,"terminal_growth")
    if r<=-1: raise ValuationInputError("discount_rate must exceed -1")
    if terminal_multiple is not None:
        m=_f(terminal_multiple,"terminal_multiple")
        if m<0: raise ValuationInputError("terminal_multiple cannot be negative")
        tv=cfs[-1]*m; method="terminal_multiple"
    else:
        if r<=g: raise ValuationInputError("discount_rate must exceed terminal_growth")
        tv=cfs[-1]*(1+g)/(r-g); method="gordon_growth"
    pv=sum(cf/(1+r)**(i+1) for i,cf in enumerate(cfs)); pvt=tv/(1+r)**len(cfs)
    return {"present_value_explicit":pv,"terminal_value":tv,"present_value_terminal":pvt,"intrinsic_value":pv+pvt,
    "discount_rate":r,"terminal_growth":g,"method":method}
def ddm_value(next_dividend,cost_of_equity,growth_rate):
    d=_f(next_dividend,"next_dividend"); r=_f(cost_of_equity,"cost_of_equity"); g=_f(growth_rate,"growth_rate")
    if r<=g: raise ValuationInputError("cost_of_equity must exceed growth_rate")
    if d<0: raise ValuationInputError("dividend cannot be negative")
    return d/(r-g)
def relative_valuation(metric_value,peer_multiple,shares_outstanding=None,net_debt=None):
    v=_f(metric_value,"metric_value"); m=_f(peer_multiple,"peer_multiple")
    if m<0: raise ValuationInputError("peer_multiple cannot be negative")
    value=v*m; out={"implied_metric_value":value,"peer_multiple":m}
    if net_debt is not None: out["implied_equity_value"]=value-_f(net_debt,"net_debt")
    if shares_outstanding is not None:
        s=_f(shares_outstanding,"shares_outstanding")
        if s<=0: raise ValuationInputError("shares_outstanding must be positive")
        out["implied_value_per_share"]=out.get("implied_equity_value",value)/s
    return out
def nav_value(asset_values,liabilities,shares_outstanding=None):
    if not isinstance(asset_values,(list,tuple)) or not asset_values: raise ValuationInputError("asset_values must be non-empty")
    assets=sum(_f(x,"asset_value") for x in asset_values); liab=_f(liabilities,"liabilities"); nav=assets-liab
    out={"total_assets":assets,"liabilities":liab,"net_asset_value":nav}
    if shares_outstanding is not None:
        s=_f(shares_outstanding,"shares_outstanding")
        if s<=0: raise ValuationInputError("shares_outstanding must be positive")
        out["nav_per_share"]=nav/s
    return out
def sensitivity_grid(cash_flows,discount_rates,growth_rates):
    return {"growth_rates":[float(g) for g in growth_rates],
    "rows":[{"discount_rate":float(r),"values":[dcf_value(cash_flows,r,g)["intrinsic_value"] for g in growth_rates]} for r in discount_rates]}



# BEHZAD_PHASE_05_1_5_5_VALUATION_EXTENSION
# Stage 05.1-05.5: transparent valuation methods.
# Missing inputs remain unavailable; no market data or forecasts are fabricated.

from math import isfinite
from typing import Any, Mapping, Sequence


class ValuationExtensionInputError(ValueError):
    pass


def _v_number(data, key, required=True, default=None):
    value = data.get(key, default)
    if value is None:
        if required:
            raise ValuationExtensionInputError(f"{key} is required")
        return None
    if isinstance(value, bool):
        raise ValuationExtensionInputError(f"{key} must be numeric")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValuationExtensionInputError(f"{key} must be numeric")
    if not isfinite(value):
        raise ValuationExtensionInputError(f"{key} must be finite")
    return value


def _v_positive_rate(data, key, allow_zero=False):
    value = _v_number(data, key)
    if value < 0 or (not allow_zero and value == 0):
        raise ValuationExtensionInputError(f"{key} is outside the permitted range")
    return value


def _v_result(method, value, unit="currency_per_share", details=None):
    return {
        "method": method,
        "status": "calculated" if value is not None else "unavailable",
        "value": value,
        "unit": unit,
        "details": details or {},
        "limitations": [
            "Result depends on the completeness and accuracy of supplied inputs.",
            "This calculation is not a buy, sell, or hold signal."
        ],
    }


# 5.1-01: Discounted Cash Flow using supplied FCFF forecasts.
def valuation_dcf_fcff(data):
    flows = data.get("fcff_forecast")
    if not isinstance(flows, (list, tuple)) or not flows:
        raise ValuationExtensionInputError("fcff_forecast must be a non-empty list")
    rate = _v_positive_rate(data, "wacc")
    if rate <= 0:
        raise ValuationExtensionInputError("wacc must be greater than zero")
    pv = 0.0
    for i, flow in enumerate(flows, 1):
        if flow is None:
            raise ValuationExtensionInputError(f"fcff_forecast[{i-1}] is missing")
        try:
            flow = float(flow)
        except (TypeError, ValueError):
            raise ValuationExtensionInputError(f"fcff_forecast[{i-1}] must be numeric")
        if not isfinite(flow):
            raise ValuationExtensionInputError("FCFF forecast must be finite")
        pv += flow / ((1 + rate) ** i)

    terminal_value = data.get("terminal_value")
    terminal_growth = data.get("terminal_growth")
    if terminal_value is not None and terminal_growth is not None:
        raise ValuationExtensionInputError(
            "provide terminal_value or terminal_growth, not both"
        )
    if terminal_value is not None:
        terminal_value = float(terminal_value)
        if not isfinite(terminal_value):
            raise ValuationExtensionInputError("terminal_value must be finite")
        pv += terminal_value / ((1 + rate) ** len(flows))
    elif terminal_growth is not None:
        growth = float(terminal_growth)
        if not isfinite(growth) or growth < 0 or growth >= rate:
            raise ValuationExtensionInputError(
                "terminal_growth must be non-negative and lower than wacc"
            )
        last_flow = float(flows[-1])
        terminal = last_flow * (1 + growth) / (rate - growth)
        pv += terminal / ((1 + rate) ** len(flows))

    cash = _v_number(data, "cash", required=False, default=0.0)
    debt = _v_number(data, "debt", required=False, default=0.0)
    equity_value = pv + cash - debt
    shares = _v_number(data, "shares_outstanding", required=False)
    value = equity_value / shares if shares not in (None, 0) else equity_value
    unit = "currency_per_share" if shares not in (None, 0) else "currency"
    return _v_result("DCF_FCFF", value, unit, {
        "enterprise_value": pv,
        "cash": cash,
        "debt": debt,
        "equity_value": equity_value,
        "shares_outstanding": shares,
    })


# 5.1-02: FCFE valuation.
def valuation_dcf_fcfe(data):
    flows = data.get("fcfe_forecast")
    if not isinstance(flows, (list, tuple)) or not flows:
        raise ValuationExtensionInputError("fcfe_forecast must be a non-empty list")
    rate = _v_positive_rate(data, "cost_of_equity")
    if rate <= 0:
        raise ValuationExtensionInputError("cost_of_equity must be greater than zero")
    pv = 0.0
    for i, flow in enumerate(flows, 1):
        try:
            flow = float(flow)
        except (TypeError, ValueError):
            raise ValuationExtensionInputError(f"fcfe_forecast[{i-1}] must be numeric")
        if not isfinite(flow):
            raise ValuationExtensionInputError("FCFE forecast must be finite")
        pv += flow / ((1 + rate) ** i)
    terminal_value = data.get("terminal_value")
    growth = data.get("terminal_growth")
    if terminal_value is not None and growth is not None:
        raise ValuationExtensionInputError("terminal inputs are mutually exclusive")
    if terminal_value is not None:
        terminal_value = float(terminal_value)
        if not isfinite(terminal_value):
            raise ValuationExtensionInputError("terminal_value must be finite")
        pv += terminal_value / ((1 + rate) ** len(flows))
    elif growth is not None:
        growth = float(growth)
        if not isfinite(growth) or growth < 0 or growth >= rate:
            raise ValuationExtensionInputError("terminal_growth must be lower than cost_of_equity")
        terminal = float(flows[-1]) * (1 + growth) / (rate - growth)
        pv += terminal / ((1 + rate) ** len(flows))
    shares = _v_number(data, "shares_outstanding", required=False)
    value = pv / shares if shares not in (None, 0) else pv
    return _v_result(
        "DCF_FCFE", value,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"equity_value": pv, "shares_outstanding": shares}
    )


# 5.1-03: Gordon Growth Model / DDM.
def valuation_gordon_growth(data):
    dividend = _v_number(data, "dividend_next_year")
    cost = _v_positive_rate(data, "cost_of_equity")
    growth = _v_number(data, "growth_rate")
    if growth < 0 or growth >= cost:
        raise ValuationExtensionInputError("growth_rate must be non-negative and below cost_of_equity")
    value = dividend / (cost - growth)
    return _v_result("GORDON_GROWTH_DDM", value, details={
        "dividend_next_year": dividend,
        "cost_of_equity": cost,
        "growth_rate": growth,
    })


# 5.1-04: Residual Income valuation.
def valuation_residual_income(data):
    book = _v_number(data, "book_value_per_share")
    cost = _v_positive_rate(data, "cost_of_equity")
    earnings = data.get("eps_forecast")
    if not isinstance(earnings, (list, tuple)) or not earnings:
        raise ValuationExtensionInputError("eps_forecast must be a non-empty list")
    dividends = data.get("dividend_forecast")
    if dividends is None:
        dividends = [0.0] * len(earnings)
    if not isinstance(dividends, (list, tuple)) or len(dividends) != len(earnings):
        raise ValuationExtensionInputError("dividend_forecast length must match eps_forecast")
    value = book
    residuals = []
    for i, (eps, dividend) in enumerate(zip(earnings, dividends), 1):
        eps, dividend = float(eps), float(dividend)
        if not isfinite(eps) or not isfinite(dividend):
            raise ValuationExtensionInputError("earnings and dividends must be finite")
        residual = eps - cost * book
        residuals.append(residual)
        value += residual / ((1 + cost) ** i)
        book += eps - dividend
    return _v_result("RESIDUAL_INCOME", value, details={
        "residual_income_forecast": residuals,
        "cost_of_equity": cost,
    })


# 5.2-01: Multiples-based valuation.


def phase_051_relative_valuation(data):
    """Multi-multiple peer valuation using explicitly supplied peer multiples.

    Required:
      subject: net_income, book_value, revenue, ebitda, sales, net_debt,
               shares_outstanding
      peers: list of {"multiples": {"PE": ..., "PB": ..., "PS": ...,
                                    "EV_EBITDA": ..., "EV_SALES": ...}}
    No peer multiples or subject metrics are inferred.
    """
    if not isinstance(data, Mapping):
        raise ValuationExtensionInputError("relative valuation input must be a mapping")
    subject = data.get("subject")
    peers = data.get("peers")
    if not isinstance(subject, Mapping):
        raise ValuationExtensionInputError("subject metrics are required")
    if not isinstance(peers, (list, tuple)) or not peers:
        raise ValuationExtensionInputError("at least one peer is required")

    def number(mapping, key, required=True, positive=False):
        if key not in mapping or mapping[key] is None:
            if required:
                raise ValuationExtensionInputError(f"{key} is required")
            return None
        try:
            value = float(mapping[key])
        except (TypeError, ValueError, OverflowError):
            raise ValuationExtensionInputError(f"{key} must be numeric")
        if not isfinite(value):
            raise ValuationExtensionInputError(f"{key} must be finite")
        if positive and value <= 0:
            raise ValuationExtensionInputError(f"{key} must be positive")
        return value

    definitions = {
        "PE": ("net_income", "equity"),
        "PB": ("book_value", "equity"),
        "PS": ("revenue", "equity"),
        "EV_EBITDA": ("ebitda", "enterprise"),
        "EV_SALES": ("sales", "enterprise"),
    }
    peer_values = {key: [] for key in definitions}
    peer_counts = {key: 0 for key in definitions}
    for index, peer in enumerate(peers):
        if not isinstance(peer, Mapping) or not isinstance(peer.get("multiples"), Mapping):
            raise ValuationExtensionInputError(f"peers[{index}].multiples is required")
        for key in definitions:
            raw = peer["multiples"].get(key)
            if raw is None:
                continue
            value = number(peer["multiples"], key, positive=True)
            peer_values[key].append(value)
            peer_counts[key] += 1

    shares = number(subject, "shares_outstanding", positive=True)
    net_debt = number(subject, "net_debt")
    results = {}
    for multiple_name, (metric_name, basis) in definitions.items():
        benchmark_values = peer_values[multiple_name]
        metric = number(subject, metric_name, required=False)
        if not benchmark_values or metric is None:
            results[multiple_name] = {
                "status": "unavailable",
                "reason": "peer_multiple_or_subject_metric_missing",
                "peer_count": peer_counts[multiple_name],
            }
            continue
        ordered = sorted(benchmark_values)
        n = len(ordered)
        median = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0
        implied_basis_value = metric * median
        implied_equity = implied_basis_value - net_debt if basis == "enterprise" else implied_basis_value
        results[multiple_name] = {
            "status": "calculated",
            "peer_median_multiple": median,
            "peer_count": len(benchmark_values),
            "subject_metric": metric,
            "implied_enterprise_or_equity_value": implied_basis_value,
            "implied_equity_value": implied_equity,
            "implied_value_per_share": implied_equity / shares,
            "basis": basis,
        }

    calculated = [v for v in results.values() if v["status"] == "calculated"]
    if not calculated:
        status = "unavailable"
    elif len(calculated) == len(definitions):
        status = "calculated"
    else:
        status = "partial"
    provenance_payload = {
        "subject": dict(subject),
        "peers": list(peers),
        "results": results,
    }
    import hashlib as _hashlib
    import json as _json
    fingerprint = _hashlib.sha256(
        _json.dumps(provenance_payload, sort_keys=True, ensure_ascii=False,
                    separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()
    return {
        "method": "RELATIVE_VALUATION_MULTI_MULTIPLE",
        "status": status,
        "unit": "currency_per_share",
        "results": results,
        "provenance": {"sha256": fingerprint, "peer_count": len(peers)},
        "limitations": [
            "Only explicitly supplied peer multiples and subject metrics are used.",
            "Enterprise multiples are converted to equity value using supplied net debt.",
            "Missing metrics or peer multiples remain unavailable; no values are estimated.",
        ],
    }


def valuation_multiple(data):
    if isinstance(data, Mapping) and ("peer_multiples" in data or "peers" in data):
        normalized = dict(data)
        if "peers" not in normalized and "peer_multiples" in normalized:
            normalized["peers"] = normalized.pop("peer_multiples")
        return phase_051_relative_valuation(normalized)
    metric = _v_number(data, "metric")
    multiple = _v_positive_rate(data, "multiple", allow_zero=True)
    enterprise_basis = bool(data.get("enterprise_value_basis", False))
    implied = metric * multiple
    if enterprise_basis:
        debt = _v_number(data, "debt", required=False, default=0.0)
        cash = _v_number(data, "cash", required=False, default=0.0)
        implied = implied - debt + cash
    shares = _v_number(data, "shares_outstanding", required=False)
    value = implied / shares if shares not in (None, 0) else implied
    return _v_result("RELATIVE_MULTIPLE", value,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"metric": metric, "multiple": multiple, "equity_or_implied_value": implied})


# 5.2-02: Comparable Company Analysis using explicitly supplied peer multiples.
def valuation_comparable_companies(data):
    peers = data.get("comparables")
    if not isinstance(peers, (list, tuple)) or not peers:
        raise ValuationExtensionInputError("comparables must be a non-empty list")
    values = []
    for i, peer in enumerate(peers):
        if not isinstance(peer, Mapping) or "multiple" not in peer:
            raise ValuationExtensionInputError(f"comparables[{i}] requires a multiple")
        m = float(peer["multiple"])
        if not isfinite(m) or m < 0:
            raise ValuationExtensionInputError(f"comparables[{i}] multiple is invalid")
        values.append(m)
    metric = _v_number(data, "target_metric")
    selected = data.get("statistic", "median")
    if selected == "mean":
        benchmark = sum(values) / len(values)
    elif selected == "median":
        ordered = sorted(values)
        n = len(ordered)
        benchmark = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    else:
        raise ValuationExtensionInputError("statistic must be mean or median")
    implied = metric * benchmark
    shares = _v_number(data, "shares_outstanding", required=False)
    result = implied / shares if shares not in (None, 0) else implied
    return _v_result("COMPARABLE_COMPANY_ANALYSIS", result,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"peer_multiples": values, "benchmark_multiple": benchmark, "statistic": selected})


# 5.2-03: Precedent transaction analysis.
def valuation_precedent_transactions(data):
    transactions = data.get("transactions")
    if not isinstance(transactions, (list, tuple)) or not transactions:
        raise ValuationExtensionInputError("transactions must be a non-empty list")
    multiples = []
    for i, transaction in enumerate(transactions):
        if not isinstance(transaction, Mapping) or "multiple" not in transaction:
            raise ValuationExtensionInputError(f"transactions[{i}] requires a multiple")
        multiple = float(transaction["multiple"])
        if not isfinite(multiple) or multiple < 0:
            raise ValuationExtensionInputError(f"transactions[{i}] multiple is invalid")
        multiples.append(multiple)
    benchmark = sum(multiples) / len(multiples)
    metric = _v_number(data, "target_metric")
    implied = metric * benchmark
    shares = _v_number(data, "shares_outstanding", required=False)
    value = implied / shares if shares not in (None, 0) else implied
    return _v_result("PRECEDENT_TRANSACTIONS", value,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"transaction_multiples": multiples, "mean_multiple": benchmark})


# 5.3-01: Sum-of-the-Parts valuation.
def valuation_sotp(data):
    segments = data.get("segments")
    if not isinstance(segments, (list, tuple)) or not segments:
        raise ValuationExtensionInputError("segments must be a non-empty list")
    total = 0.0
    names = []
    for i, segment in enumerate(segments):
        if not isinstance(segment, Mapping) or "value" not in segment:
            raise ValuationExtensionInputError(f"segments[{i}] requires an explicit value")
        value = float(segment["value"])
        if not isfinite(value):
            raise ValuationExtensionInputError(f"segments[{i}] value must be finite")
        total += value
        names.append(segment.get("name", f"segment_{i+1}"))
    debt = _v_number(data, "net_debt", required=False, default=0.0)
    adjustments = _v_number(data, "other_adjustments", required=False, default=0.0)
    equity = total - debt + adjustments
    shares = _v_number(data, "shares_outstanding", required=False)
    result = equity / shares if shares not in (None, 0) else equity
    return _v_result("SUM_OF_THE_PARTS", result,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"segments": names, "segment_total": total, "net_debt": debt,
         "other_adjustments": adjustments, "equity_value": equity})


# 5.3-02: Asset-based valuation.
def valuation_asset_based(data):
    assets = _v_number(data, "total_assets")
    liabilities = _v_number(data, "total_liabilities")
    adjustments = _v_number(data, "asset_adjustments", required=False, default=0.0)
    equity = assets + adjustments - liabilities
    shares = _v_number(data, "shares_outstanding", required=False)
    result = equity / shares if shares not in (None, 0) else equity
    return _v_result("ASSET_BASED", result,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"adjusted_assets": assets + adjustments, "liabilities": liabilities,
         "equity_value": equity})


# 5.3-03: Liquidation value with explicitly supplied recovery assumptions.
def valuation_liquidation(data):
    assets = data.get("assets")
    if not isinstance(assets, (list, tuple)) or not assets:
        raise ValuationExtensionInputError("assets must be a non-empty list")
    recovered = 0.0
    for i, item in enumerate(assets):
        if not isinstance(item, Mapping):
            raise ValuationExtensionInputError(f"assets[{i}] must be an object")
        amount = float(item["amount"])
        recovery = float(item["recovery_rate"])
        if not isfinite(amount) or not isfinite(recovery) or amount < 0 or not 0 <= recovery <= 1:
            raise ValuationExtensionInputError(f"assets[{i}] has invalid amount or recovery_rate")
        recovered += amount * recovery
    liabilities = _v_number(data, "liabilities")
    costs = _v_number(data, "liquidation_costs", required=False, default=0.0)
    equity = recovered - liabilities - costs
    shares = _v_number(data, "shares_outstanding", required=False)
    value = equity / shares if shares not in (None, 0) else equity
    return _v_result("LIQUIDATION_VALUE", value,
        "currency_per_share" if shares not in (None, 0) else "currency",
        {"recovered_assets": recovered, "liabilities": liabilities,
         "liquidation_costs": costs, "equity_value": equity})


# 5.3-04: Enterprise Value.
def valuation_enterprise_value(data):
    market_cap = _v_number(data, "market_cap")
    debt = _v_number(data, "debt", required=False, default=0.0)
    preferred = _v_number(data, "preferred_equity", required=False, default=0.0)
    minority = _v_number(data, "minority_interest", required=False, default=0.0)
    cash = _v_number(data, "cash", required=False, default=0.0)
    value = market_cap + debt + preferred + minority - cash
    return _v_result("ENTERPRISE_VALUE", value, "currency", {
        "market_cap": market_cap, "debt": debt,
        "preferred_equity": preferred, "minority_interest": minority, "cash": cash
    })


# 5.3-05: Economic Value Added.
def valuation_eva(data):
    nopat = _v_number(data, "nopat")
    invested_capital = _v_number(data, "invested_capital")
    wacc = _v_positive_rate(data, "wacc", allow_zero=True)
    value = nopat - invested_capital * wacc
    return _v_result("ECONOMIC_VALUE_ADDED", value, "currency", {
        "nopat": nopat, "invested_capital": invested_capital, "wacc": wacc
    })


# 5.4-01: Transparent sensitivity grid for a supplied base valuation.
def valuation_sensitivity(data):
    base = _v_number(data, "base_value")
    changes = data.get("changes")
    if not isinstance(changes, (list, tuple)) or not changes:
        raise ValuationExtensionInputError("changes must be a non-empty list")
    rows = []
    for change in changes:
        pct = float(change)
        if not isfinite(pct):
            raise ValuationExtensionInputError("sensitivity changes must be finite")
        rows.append({"change_percent": pct, "value": round(base * (1 + pct / 100), 12)})
    return {"method": "SENSITIVITY_ANALYSIS", "status": "calculated",
            "base_value": base, "results": rows,
            "limitations": ["Sensitivity is arithmetic on the supplied base value; it is not a forecast."]}


# 5.4-02: Explicit scenario valuation with user-supplied probabilities.
def valuation_scenarios(data):
    scenarios = data.get("scenarios")
    if not isinstance(scenarios, (list, tuple)) or not scenarios:
        raise ValuationExtensionInputError("scenarios must be a non-empty list")
    total_probability = 0.0
    weighted_value = 0.0
    details = []
    for i, scenario in enumerate(scenarios):
        if not isinstance(scenario, Mapping):
            raise ValuationExtensionInputError(f"scenarios[{i}] must be an object")
        value = float(scenario["value"])
        probability = float(scenario["probability"])
        if not isfinite(value) or not isfinite(probability) or probability < 0:
            raise ValuationExtensionInputError(f"scenarios[{i}] is invalid")
        total_probability += probability
        weighted_value += value * probability
        details.append({"name": scenario.get("name", f"scenario_{i+1}"),
                        "value": value, "probability": probability})
    if abs(total_probability - 1.0) > 1e-8:
        raise ValuationExtensionInputError("scenario probabilities must sum to 1")
    return _v_result("SCENARIO_BASED_VALUATION", weighted_value, details={
        "scenarios": details, "probability_sum": total_probability
    })


# 5.5: Traceable valuation task orchestration.
VALUATION_STAGE_05_TASKS = [
    {"id": "VAL-5.1-01", "name": "DCF / FCFF"},
    {"id": "VAL-5.1-02", "name": "DCF / FCFE"},
    {"id": "VAL-5.1-03", "name": "DDM / Gordon Growth"},
    {"id": "VAL-5.1-04", "name": "Residual Income"},
    {"id": "VAL-5.2-01", "name": "Relative multiples"},
    {"id": "VAL-5.2-02", "name": "Comparable Company Analysis"},
    {"id": "VAL-5.2-03", "name": "Precedent Transactions"},
    {"id": "VAL-5.3-01", "name": "Sum of the Parts"},
    {"id": "VAL-5.3-02", "name": "Asset Based"},
    {"id": "VAL-5.3-03", "name": "Liquidation Value"},
    {"id": "VAL-5.3-04", "name": "Enterprise Value"},
    {"id": "VAL-5.3-05", "name": "Economic Value Added"},
    {"id": "VAL-5.4-01", "name": "Sensitivity Analysis"},
    {"id": "VAL-5.4-02", "name": "Scenario Based Valuation"},
]

def valuation_stage_05_catalog():
    return [dict(item) for item in VALUATION_STAGE_05_TASKS]


def valuation_stage_05_execute(inputs):
    """
    inputs: mapping of task_id -> method input mapping.
    Only explicitly supplied tasks are executed.
    """
    methods = {
        "VAL-5.1-01": valuation_dcf_fcff,
        "VAL-5.1-02": valuation_dcf_fcfe,
        "VAL-5.1-03": valuation_gordon_growth,
        "VAL-5.1-04": valuation_residual_income,
        "VAL-5.2-01": valuation_multiple,
        "VAL-5.2-02": valuation_comparable_companies,
        "VAL-5.2-03": valuation_precedent_transactions,
        "VAL-5.3-01": valuation_sotp,
        "VAL-5.3-02": valuation_asset_based,
        "VAL-5.3-03": valuation_liquidation,
        "VAL-5.3-04": valuation_enterprise_value,
        "VAL-5.3-05": valuation_eva,
        "VAL-5.4-01": valuation_sensitivity,
        "VAL-5.4-02": valuation_scenarios,
    }
    inputs = inputs or {}
    output = []
    for task in VALUATION_STAGE_05_TASKS:
        task_id = task["id"]
        if task_id not in inputs:
            output.append({**task, "status": "unavailable",
                           "reason": "Required input was not supplied"})
            continue
        try:
            result = methods[task_id](inputs[task_id])
            output.append({**task, **result})
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            output.append({**task, "status": "invalid_input", "reason": str(exc)})
    return {"stage": "05", "status": "completed_with_gaps" if any(
        x["status"] != "calculated" for x in output
    ) else "completed", "results": output,
            "limitations": ["No missing financial or market data is estimated.",
                            "No investment signal is generated."]}


# BEHZAD_PHASE_05_MODEL_BASED_SENSITIVITY_V3

_v60_legacy_valuation_sensitivity = valuation_sensitivity


def _v60_number(value, field):
    if isinstance(value, bool):
        raise ValuationExtensionInputError(f"{field} must be numeric")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValuationExtensionInputError(f"{field} must be numeric")
    if not math.isfinite(result):
        raise ValuationExtensionInputError(f"{field} must be finite")
    return result


def _v60_model_sensitivity(data):
    model = data.get("model")
    if model not in ("fcff", "fcfe"):
        raise ValuationExtensionInputError("model must be fcff or fcfe")

    flow_key = "fcff_forecast" if model == "fcff" else "fcfe_forecast"
    raw_flows = data.get(flow_key)

    if not isinstance(raw_flows, (list, tuple)) or not raw_flows:
        raise ValuationExtensionInputError(f"{flow_key} must be a non-empty list")

    flows = [
        _v60_number(value, f"{flow_key}[{i}]")
        for i, value in enumerate(raw_flows)
    ]

    rates = data.get("discount_rates")
    growths = data.get("terminal_growth_rates")

    if not isinstance(rates, (list, tuple)) or not rates:
        raise ValuationExtensionInputError("discount_rates must be a non-empty list")
    if not isinstance(growths, (list, tuple)) or not growths:
        raise ValuationExtensionInputError("terminal_growth_rates must be a non-empty list")

    rates = [_v60_number(v, f"discount_rates[{i}]") for i, v in enumerate(rates)]
    growths = [_v60_number(v, f"terminal_growth_rates[{i}]") for i, v in enumerate(growths)]

    if any(r <= 0 for r in rates):
        raise ValuationExtensionInputError("discount rates must be positive")
    if any(g < 0 for g in growths):
        raise ValuationExtensionInputError("terminal growth rates cannot be negative")

    shares = data.get("shares_outstanding")
    if shares is not None:
        shares = _v60_number(shares, "shares_outstanding")
        if shares <= 0:
            raise ValuationExtensionInputError("shares_outstanding must be greater than zero")

    cash = debt = None
    if model == "fcff":
        if ("cash" in data) != ("debt" in data):
            raise ValuationExtensionInputError("cash and debt must be supplied together")
        if "cash" in data:
            cash = _v60_number(data["cash"], "cash")
            debt = _v60_number(data["debt"], "debt")

    rows = []
    valid_count = 0

    for rate in rates:
        cells = []

        for growth in growths:
            if rate <= growth:
                cells.append({
                    "status": "invalid_assumption",
                    "value": None,
                    "reason": "discount rate must exceed terminal growth"
                })
                continue

            explicit_pv = sum(
                flow / ((1.0 + rate) ** period)
                for period, flow in enumerate(flows, 1)
            )

            terminal_value = flows[-1] * (1.0 + growth) / (rate - growth)
            terminal_pv = terminal_value / ((1.0 + rate) ** len(flows))
            base_value = explicit_pv + terminal_pv

            if model == "fcff":
                value_basis = "enterprise_value"
                if cash is not None and debt is not None:
                    base_value = base_value + cash - debt
                    value_basis = "equity_value"
            else:
                value_basis = "equity_value"

            value = base_value / shares if shares is not None else base_value

            cells.append({
                "status": "calculated",
                "value": value,
                "unit": "currency_per_share" if shares is not None else "currency",
                "value_basis": (
                    "per_share_" + value_basis if shares is not None else value_basis
                ),
                "details": {
                    "explicit_period_present_value": explicit_pv,
                    "terminal_value": terminal_value,
                    "terminal_present_value": terminal_pv,
                    "discount_rate": rate,
                    "terminal_growth": growth,
                    "forecast_periods": len(flows),
                    "cash": cash,
                    "debt": debt
                }
            })
            valid_count += 1

        rows.append({"discount_rate": rate, "values": cells})

    total = len(rates) * len(growths)

    return {
        "method": "MODEL_BASED_DCF_SENSITIVITY",
        "model": model.upper(),
        "status": "calculated" if valid_count else "unavailable",
        "discount_rates": rates,
        "terminal_growth_rates": growths,
        "rows": rows,
        "valid_scenario_count": valid_count,
        "invalid_scenario_count": total - valid_count,
        "forecast_periods": len(flows),
        "limitations": [
            "Each scenario recalculates discounted forecast cash flows and terminal value.",
            "FCFF returns enterprise value unless both cash and debt are supplied.",
            "No missing financial input is estimated.",
            "Results are valuation sensitivities, not investment signals."
        ]
    }


def valuation_sensitivity(data):
    if not isinstance(data, Mapping):
        raise ValuationExtensionInputError("data must be a mapping")

    if data.get("model") is None:
        return _v60_legacy_valuation_sensitivity(data)

    return _v60_model_sensitivity(data)


# BEHZAD_PHASE_05_VALUATION_SCENARIO_RECALCULATION_V1

_v61_previous_scenarios = valuation_scenarios


def _v61_finite(value, field):
    if isinstance(value, bool):
        raise ValuationExtensionInputError(f"{field} must be numeric")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValuationExtensionInputError(f"{field} must be numeric")
    if not math.isfinite(result):
        raise ValuationExtensionInputError(f"{field} must be finite")
    return result


def _v61_recalculate_scenarios(data):
    model = data.get("model")
    if model not in ("fcff", "fcfe"):
        raise ValuationExtensionInputError("model must be fcff or fcfe")

    flow_key = "fcff_forecast" if model == "fcff" else "fcfe_forecast"
    base_flows = data.get(flow_key)

    if not isinstance(base_flows, (list, tuple)) or not base_flows:
        raise ValuationExtensionInputError(f"{flow_key} must be a non-empty list")

    base_flows = [
        _v61_finite(value, f"{flow_key}[{i}]")
        for i, value in enumerate(base_flows)
    ]

    scenarios = data.get("scenarios")
    if not isinstance(scenarios, (list, tuple)) or not scenarios:
        raise ValuationExtensionInputError("scenarios must be a non-empty list")

    base_rate = _v61_finite(data.get("discount_rate"), "discount_rate")
    base_growth = _v61_finite(data.get("terminal_growth_rate"), "terminal_growth_rate")

    if base_rate <= 0 or base_growth < 0:
        raise ValuationExtensionInputError("invalid base discount or growth rate")

    shares = data.get("shares_outstanding")
    if shares is not None:
        shares = _v61_finite(shares, "shares_outstanding")
        if shares <= 0:
            raise ValuationExtensionInputError("shares_outstanding must be positive")

    cash = debt = None
    if model == "fcff":
        if ("cash" in data) != ("debt" in data):
            raise ValuationExtensionInputError("cash and debt must be supplied together")
        if "cash" in data:
            cash = _v61_finite(data["cash"], "cash")
            debt = _v61_finite(data["debt"], "debt")

    output = []
    probability_total = 0.0

    for index, scenario in enumerate(scenarios):
        if not isinstance(scenario, Mapping):
            raise ValuationExtensionInputError(f"scenarios[{index}] must be a mapping")

        name = str(scenario.get("name", f"scenario_{index + 1}"))
        probability = _v61_finite(
            scenario.get("probability"), f"scenarios[{index}].probability"
        )

        if probability < 0 or probability > 1:
            raise ValuationExtensionInputError("scenario probability must be between zero and one")

        probability_total += probability

        multiplier = _v61_finite(
            scenario.get("cash_flow_multiplier", 1.0),
            f"scenarios[{index}].cash_flow_multiplier"
        )
        rate_delta = _v61_finite(
            scenario.get("discount_rate_delta", 0.0),
            f"scenarios[{index}].discount_rate_delta"
        )
        growth_delta = _v61_finite(
            scenario.get("terminal_growth_delta", 0.0),
            f"scenarios[{index}].terminal_growth_delta"
        )

        if multiplier < 0:
            raise ValuationExtensionInputError("cash_flow_multiplier cannot be negative")

        rate = base_rate + rate_delta
        growth = base_growth + growth_delta

        if rate <= 0 or growth < 0:
            raise ValuationExtensionInputError(
                f"scenario {name}: invalid discount or terminal growth rate"
            )

        if rate <= growth:
            output.append({
                "name": name,
                "probability": probability,
                "status": "invalid_assumption",
                "value": None,
                "reason": "discount rate must exceed terminal growth"
            })
            continue

        flows = [flow * multiplier for flow in base_flows]

        explicit_pv = sum(
            flow / ((1.0 + rate) ** period)
            for period, flow in enumerate(flows, 1)
        )
        terminal_value = flows[-1] * (1.0 + growth) / (rate - growth)
        terminal_pv = terminal_value / ((1.0 + rate) ** len(flows))
        total_value = explicit_pv + terminal_pv

        if model == "fcff":
            basis = "enterprise_value"
            if cash is not None and debt is not None:
                total_value += cash - debt
                basis = "equity_value"
        else:
            basis = "equity_value"

        result_value = total_value / shares if shares is not None else total_value

        output.append({
            "name": name,
            "probability": probability,
            "status": "calculated",
            "value": result_value,
            "unit": "currency_per_share" if shares is not None else "currency",
            "value_basis": (
                "per_share_" + basis if shares is not None else basis
            ),
            "assumptions": {
                "cash_flow_multiplier": multiplier,
                "discount_rate": rate,
                "terminal_growth_rate": growth
            },
            "details": {
                "explicit_period_present_value": explicit_pv,
                "terminal_value": terminal_value,
                "terminal_present_value": terminal_pv,
                "forecast_periods": len(flows)
            }
        })

    if not math.isclose(probability_total, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValuationExtensionInputError("scenario probabilities must sum to 1")

    valid = [item for item in output if item["status"] == "calculated"]
    if len(valid) != len(output):
        weighted_value = None
        weighted_status = "unavailable_due_to_invalid_scenario"
    else:
        weighted_value = sum(
            item["value"] * item["probability"] for item in valid
        )
        weighted_status = "calculated"

    return {
        "method": "MODEL_BASED_DCF_SCENARIO_ANALYSIS",
        "model": model.upper(),
        "status": weighted_status,
        "scenarios": output,
        "probability_sum": probability_total,
        "weighted_value": weighted_value,
        "valid_scenario_count": len(valid),
        "invalid_scenario_count": len(output) - len(valid),
        "limitations": [
            "Each scenario recalculates discounted cash flows and terminal value.",
            "Scenario assumptions are supplied explicitly and are not forecasts generated by the system.",
            "FCFF returns enterprise value unless both cash and debt are supplied.",
            "No missing financial inputs are estimated."
        ]
    }


def valuation_scenarios(data):
    if not isinstance(data, Mapping):
        raise ValuationExtensionInputError("data must be a mapping")

    if data.get("model") is None:
        return _v61_previous_scenarios(data)

    return _v61_recalculate_scenarios(data)


# BEHZAD_PHASE_05_VALUATION_INPUT_PROVENANCE_V1

import hashlib as _v62_hashlib
import json as _v62_json
from datetime import datetime as _v62_datetime, timezone as _v62_timezone


_V62_PROVENANCE_FIELDS = (
    "source",
    "source_id",
    "source_url",
    "retrieved_at",
    "available_at",
    "as_of_date",
    "period_start",
    "period_end",
    "fiscal_period",
    "reporting_period",
    "currency",
    "unit",
    "instrument_id",
    "company_id",
)


def _v62_canonical(value):
    return _v62_json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str
    )


def valuation_input_provenance(data):
    if not isinstance(data, Mapping):
        raise ValuationExtensionInputError("data must be a mapping")

    records = data.get("input_records")
    if records is None:
        records = data.get("inputs")

    if not isinstance(records, (list, tuple)) or not records:
        return {
            "status": "unverified",
            "record_count": 0,
            "verified_record_count": 0,
            "unverified_record_count": 0,
            "records": [],
            "limitations": [
                "No explicit input_records collection was supplied.",
                "Source, date, period, currency and unit cannot be inferred."
            ]
        }

    output = []
    verified = 0

    for index, record in enumerate(records):
        if not isinstance(record, Mapping):
            raise ValuationExtensionInputError(
                f"input_records[{index}] must be a mapping"
            )

        value = record.get("value")
        if value is None:
            value_status = "missing_value"
        else:
            if isinstance(value, bool):
                raise ValuationExtensionInputError(
                    f"input_records[{index}].value must be numeric"
                )
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                raise ValuationExtensionInputError(
                    f"input_records[{index}].value must be numeric"
                )
            if not math.isfinite(numeric):
                raise ValuationExtensionInputError(
                    f"input_records[{index}].value must be finite"
                )
            value_status = "present"

        fields = {
            key: record.get(key)
            for key in _V62_PROVENANCE_FIELDS
            if record.get(key) is not None
        }

        missing = [
            key for key in (
                "source",
                "as_of_date",
                "currency",
                "unit"
            )
            if not fields.get(key)
        ]

        if value_status == "missing_value":
            status = "incomplete"
        elif missing:
            status = "incomplete"
        else:
            status = "provenance_supplied"
            verified += 1

        output.append({
            "record_id": record.get("record_id", f"input_{index + 1}"),
            "field": record.get("field"),
            "value_status": value_status,
            "provenance_status": status,
            "missing_provenance_fields": missing,
            "provenance": fields,
            "value_fingerprint": _v62_hashlib.sha256(
                _v62_canonical(value).encode("utf-8")
            ).hexdigest() if value is not None else None
        })

    count = len(output)
    return {
        "status": (
            "verified" if verified == count
            else "partially_verified" if verified
            else "unverified"
        ),
        "record_count": count,
        "verified_record_count": verified,
        "unverified_record_count": count - verified,
        "records": output,
        "audit_timestamp": _v62_datetime.now(
            _v62_timezone.utc
        ).isoformat(),
        "limitations": [
            "Metadata presence does not independently authenticate the source.",
            "The audit does not adjust values, infer units or fill missing data.",
            "A supplied source identifier or URL must be independently verified."
        ]
    }


def valuation_reconcile_model_output(data):
    if not isinstance(data, Mapping):
        raise ValuationExtensionInputError("data must be a mapping")

    model_result = data.get("model_result")
    expected = data.get("expected_value")
    actual = data.get("actual_value")

    if expected is None or actual is None:
        return {
            "status": "unavailable",
            "difference": None,
            "relative_difference": None,
            "reason": "expected_value and actual_value are both required"
        }

    expected = float(expected)
    actual = float(actual)

    if not math.isfinite(expected) or not math.isfinite(actual):
        raise ValuationExtensionInputError(
            "expected_value and actual_value must be finite"
        )

    difference = actual - expected
    relative = (
        difference / abs(expected)
        if expected != 0 else None
    )

    tolerance = data.get("tolerance", 1e-8)
    tolerance = float(tolerance)

    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValuationExtensionInputError(
            "tolerance must be finite and non-negative"
        )

    return {
        "status": (
            "matched" if abs(difference) <= tolerance
            else "mismatch"
        ),
        "model": data.get("model"),
        "model_result": model_result,
        "expected_value": expected,
        "actual_value": actual,
        "difference": difference,
        "relative_difference": relative,
        "tolerance": tolerance,
        "comparison_basis": data.get("comparison_basis"),
        "limitations": [
            "The caller must supply independently established expected and actual values.",
            "This function does not claim that external market data was retrieved."
        ]
    }


def valuation_stage_05_input_audit(data):
    if not isinstance(data, Mapping):
        raise ValuationExtensionInputError("data must be a mapping")

    provenance = valuation_input_provenance(data)
    result = {
        "method": "STAGE_05_INPUT_PROVENANCE_AUDIT",
        "status": provenance["status"],
        "provenance": provenance
    }

    supplied_result = data.get("model_result")
    if isinstance(supplied_result, Mapping):
        result["model_result_fingerprint"] = _v62_hashlib.sha256(
            _v62_canonical(supplied_result).encode("utf-8")
        ).hexdigest()

    return result

def phase_050_multi_stage_ddm(
    instrument_id,
    valuation_date,
    dividends_per_share,
    cost_of_equity,
    terminal_growth_rate,
    shares_outstanding,
    source_metadata=None,
):
    """
    Multi-stage dividend discount valuation.
    Dividends must be explicit per-share cash flows in chronological order.
    Terminal value uses the Gordon growth model after the final forecast year.
    """
    import math
    import hashlib
    import json

    if instrument_id is None or str(instrument_id).strip() == "":
        raise ValueError("instrument_id is required")
    if valuation_date is None or str(valuation_date).strip() == "":
        raise ValueError("valuation_date is required")

    def finite(value, name):
        if isinstance(value, bool):
            raise ValueError(f"{name} cannot be boolean")
        try:
            result = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be numeric")
        if not math.isfinite(result):
            raise ValueError(f"{name} must be finite")
        return result

    if not isinstance(dividends_per_share, (list, tuple)) or not dividends_per_share:
        raise ValueError("dividends_per_share must be a non-empty sequence")

    dividends = [
        finite(value, f"dividends_per_share[{index}]")
        for index, value in enumerate(dividends_per_share)
    ]
    if any(value < 0 for value in dividends):
        raise ValueError("dividends cannot be negative")

    discount_rate = finite(cost_of_equity, "cost_of_equity")
    growth_rate = finite(terminal_growth_rate, "terminal_growth_rate")
    shares = finite(shares_outstanding, "shares_outstanding")

    if discount_rate <= -1:
        raise ValueError("cost_of_equity must be greater than -100%")
    if growth_rate <= -1:
        raise ValueError("terminal_growth_rate must be greater than -100%")
    if shares <= 0:
        raise ValueError("shares_outstanding must be positive")
    if discount_rate <= growth_rate:
        raise ValueError("cost_of_equity must exceed terminal_growth_rate")

    discounted_dividends = []
    present_value_explicit = 0.0

    for index, dividend in enumerate(dividends, start=1):
        discount_factor = (1.0 + discount_rate) ** index
        present_value = dividend / discount_factor
        if not math.isfinite(present_value):
            raise ValueError("non-finite discounted dividend")
        discounted_dividends.append({
            "year": index,
            "dividend_per_share": dividend,
            "discount_factor": discount_factor,
            "present_value_per_share": present_value,
        })
        present_value_explicit += present_value

    final_dividend = dividends[-1]
    terminal_dividend = final_dividend * (1.0 + growth_rate)
    terminal_value = terminal_dividend / (
        discount_rate - growth_rate
    )
    terminal_discount_factor = (1.0 + discount_rate) ** len(dividends)
    terminal_present_value = terminal_value / terminal_discount_factor

    intrinsic_value_per_share = (
        present_value_explicit + terminal_present_value
    )
    equity_value = intrinsic_value_per_share * shares

    if not all(math.isfinite(value) for value in (
        terminal_dividend,
        terminal_value,
        terminal_present_value,
        intrinsic_value_per_share,
        equity_value,
    )):
        raise ValueError("valuation produced non-finite output")

    metadata = source_metadata if isinstance(source_metadata, dict) else {}
    payload = {
        "instrument_id": str(instrument_id),
        "valuation_date": str(valuation_date),
        "dividends_per_share": dividends,
        "cost_of_equity": discount_rate,
        "terminal_growth_rate": growth_rate,
        "shares_outstanding": shares,
        "source_metadata": metadata,
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    terminal_share = (
        None if intrinsic_value_per_share == 0
        else terminal_present_value / intrinsic_value_per_share
    )

    return {
        "model": "MULTI_STAGE_DDM",
        "instrument_id": instrument_id,
        "valuation_date": valuation_date,
        "currency": metadata.get("currency"),
        "unit": metadata.get("unit"),
        "forecast_years": len(dividends),
        "discount_rate": discount_rate,
        "terminal_growth_rate": growth_rate,
        "shares_outstanding": shares,
        "annual_dividends": discounted_dividends,
        "terminal_value_per_share": terminal_value,
        "terminal_present_value_per_share": terminal_present_value,
        "explicit_dividends_present_value_per_share": present_value_explicit,
        "intrinsic_value_per_share": intrinsic_value_per_share,
        "equity_value": equity_value,
        "terminal_value_share_of_total": terminal_share,
        "provenance": {
            "fingerprint": fingerprint,
            "source_metadata": metadata,
            "dividend_forecasts_generated": False,
            "currency_conversion_performed": False,
            "unit_conversion_performed": False,
        },
        "limitations": [
            "Dividend forecasts are supplied inputs, not generated estimates.",
            "Terminal growth is an explicit user-supplied assumption.",
            "The model assumes a constant cost of equity and perpetual terminal growth.",
        ],
    }
