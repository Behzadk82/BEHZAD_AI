"""Fundamental ratios, historical trends, earnings quality and peer comparability."""
from __future__ import annotations
import math

class FundamentalAnalysisError(ValueError): pass

def _n(d,k):
    v=d.get(k)
    if v is None or v=="": return None
    if isinstance(v, bool): raise FundamentalAnalysisError(f"{k} must be numeric, not boolean")
    try: x=float(v)
    except (TypeError,ValueError,OverflowError) as e: raise FundamentalAnalysisError(f"{k} must be numeric") from e
    if not math.isfinite(x): raise FundamentalAnalysisError(f"{k} must be finite")
    return x

def _r(a,b):
    if a is None or b in (None,0): return None
    try: result=a/b
    except (ArithmeticError, OverflowError) as exc: raise FundamentalAnalysisError("ratio calculation overflowed") from exc
    if not math.isfinite(result): raise FundamentalAnalysisError("ratio calculation produced a non-finite result")
    return result

def calculate_ratios(data):
    if not isinstance(data,dict): raise FundamentalAnalysisError("data must be a dictionary")
    d=data
    rev=_n(d,"revenue"); cogs=_n(d,"cost_of_goods_sold"); gp=_n(d,"gross_profit")
    if gp is None and rev is not None and cogs is not None: gp=rev-cogs
    op=_n(d,"operating_income"); ebit=_n(d,"ebit")
    if ebit is None: ebit=op
    net=_n(d,"net_income"); assets=_n(d,"total_assets"); equity=_n(d,"total_equity")
    liabilities=_n(d,"total_liabilities"); ca=_n(d,"current_assets"); cl=_n(d,"current_liabilities")
    inv=_n(d,"inventory"); ar=_n(d,"accounts_receivable"); cash=_n(d,"cash_and_equivalents")
    debt=_n(d,"interest_bearing_debt"); interest=_n(d,"interest_expense")
    ocf=_n(d,"operating_cash_flow"); capex=_n(d,"capital_expenditure")
    fcf=ocf-capex if ocf is not None and capex is not None else None
    quick=(ca-inv) if ca is not None and inv is not None else (cash+ar if cash is not None and ar is not None else None)
    ratios={
      "gross_margin":_r(gp,rev),"operating_margin":_r(op,rev),"ebit_margin":_r(ebit,rev),"net_margin":_r(net,rev),
      "return_on_assets":_r(net,assets),"return_on_equity":_r(net,equity),"debt_to_equity":_r(liabilities,equity),
      "debt_to_assets":_r(debt,assets),"current_ratio":_r(ca,cl),"quick_ratio":_r(quick,cl),
      "cash_ratio":_r(cash,cl),"interest_coverage":_r(ebit,interest),"asset_turnover":_r(rev,assets),
      "inventory_turnover":_r(cogs,inv),"receivables_turnover":_r(rev,ar),"free_cash_flow":fcf,
      "operating_cash_flow_margin":_r(ocf,rev),"eps":_r(net,_n(d,"shares_outstanding")),
      "dps":_r(_n(d,"dividends_paid"),_n(d,"shares_outstanding")),
      "working_capital":(ca-cl) if ca is not None and cl is not None else None,
    }
    return {"ratios":ratios,"available_inputs":sorted(k for k,v in d.items() if v is not None),
            "missing_metrics":[k for k,v in ratios.items() if v is None],
            "data_completeness":"complete" if all(v is not None for v in ratios.values()) else "partial"}

def analyze_earnings_quality(current, historical=None):
    base=calculate_ratios(current); r=base["ratios"]
    net=_n(current,"net_income"); ocf=_n(current,"operating_cash_flow"); assets=_n(current,"total_assets")
    accrual=(net-ocf)/assets if None not in (net,ocf,assets) and assets!=0 else None
    cfo_ni=_r(ocf,net)
    periods=[]
    if historical is not None:
        if not isinstance(historical,(list,tuple)): raise FundamentalAnalysisError("historical must be a list of period records")
        for i,row in enumerate(historical):
            if not isinstance(row,dict): raise FundamentalAnalysisError(f"historical[{i}] must be a dictionary")
            periods.append({"period":row.get("period"),"net_income":_n(row,"net_income"),"operating_cash_flow":_n(row,"operating_cash_flow"),"free_cash_flow":_n(row,"free_cash_flow")})
    quality={"cash_flow_to_net_income":cfo_ni,"accruals_to_average_assets_proxy":accrual,
      "negative_free_cash_flow":(r["free_cash_flow"]<0 if r["free_cash_flow"] is not None else None),
      "operating_cash_flow_below_net_income":(ocf<net if None not in (ocf,net) else None),
      "historical_periods":periods,"multi_period_assessment":"available" if len(periods)>=2 else "awaiting_historical_periods",
      "limitations":["Accrual ratio uses total assets as a single-period proxy unless average assets are supplied.",
                     "No audit opinion or fraud conclusion is inferred."]}
    return {"earnings_quality":quality,"ratios":r,"data_completeness":base["data_completeness"]}

def compare_peers(target, peers, *, required_fields=("currency","period_end","frequency")):
    if not isinstance(target,dict) or not isinstance(peers,(list,tuple)): raise FundamentalAnalysisError("target and peers have invalid types")
    out=[]
    for i,p in enumerate(peers):
        if not isinstance(p,dict): raise FundamentalAnalysisError(f"peers[{i}] must be a dictionary")
        comparable_fields = list(required_fields)
        for field in ("unit", "scale", "adjustment_status"):
            if field in target or field in p:
                comparable_fields.append(field)
        mismatches=[k for k in comparable_fields if target.get(k)!=p.get(k)]
        ratios=calculate_ratios(p)["ratios"]
        out.append({"peer_id":p.get("company_id",p.get("name",str(i))),"comparability":"comparable" if not mismatches else "not_comparable",
                    "mismatch_fields":mismatches,"ratios":ratios})
    return {"peers":out,"comparable_count":sum(x["comparability"]=="comparable" for x in out),
            "excluded_count":sum(x["comparability"]!="comparable" for x in out),
            "peer_data_status":"provided_inputs_only"}

def analyze_company_context(*, ownership=None, management=None, competitive=None, industry=None):
    sections={"ownership":ownership,"management":management,"competitive_position":competitive,"industry":industry}
    required={"ownership":["shareholders","free_float"],"management":["executives","governance"],
              "competitive_position":["business_model","competitive_advantages","market_share"],
              "industry":["industry_code","value_chain","demand_drivers","supply_drivers"]}
    result={}; missing=[]
    for name,data in sections.items():
        data=data if isinstance(data,dict) else {}
        absent=[k for k in required[name] if data.get(k) is None]
        result[name]={"data":data,"status":"available" if not absent else "partial","missing_fields":absent}
        missing.extend(f"{name}.{k}" for k in absent)
    return {"sections":result,"missing_items":missing,"status":"complete" if not missing else "partial",
            "source_policy":"Only supplied, source-linked facts are accepted; no company or peer facts are generated."}
