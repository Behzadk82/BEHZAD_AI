"""BEHZAD_AI Phase 02.6 - Source-dependent order flow and liquidity."""
from __future__ import annotations
import math


class OrderFlowInputError(ValueError):
    pass


def _number(x,name):
    try: z=float(x)
    except (TypeError,ValueError) as exc:
        raise OrderFlowInputError(f"{name} must be numeric") from exc
    if not math.isfinite(z):
        raise OrderFlowInputError(f"{name} must be finite")
    return z


def _trades(trades):
    if not isinstance(trades,(list,tuple)):
        raise OrderFlowInputError("real trade records are required")
    out=[]
    for i,t in enumerate(trades):
        if not isinstance(t,dict):
            raise OrderFlowInputError("each trade must be a dictionary")
        price=_number(t.get("price"),"trade price")
        size=_number(t.get("size"),"trade size")
        side=str(t.get("side","")).lower()
        if price<=0 or size<0 or side not in ("buy","sell"):
            raise OrderFlowInputError("trade requires positive price, nonnegative size and buy/sell side")
        out.append({"timestamp":t.get("timestamp"),"price":price,
                    "size":size,"side":side})
    return out


def _book(snapshot):
    if not isinstance(snapshot,dict):
        raise OrderFlowInputError("real order-book snapshot is required")
    bids=snapshot.get("bids"); asks=snapshot.get("asks")
    if not isinstance(bids,(list,tuple)) or not isinstance(asks,(list,tuple)):
        raise OrderFlowInputError("snapshot requires bids and asks")
    def levels(items):
        result=[]
        for item in items:
            if isinstance(item,dict):
                p=_number(item.get("price"),"book price")
                s=_number(item.get("size"),"book size")
            else:
                p=_number(item[0],"book price")
                s=_number(item[1],"book size")
            if p<=0 or s<0: raise OrderFlowInputError("invalid book level")
            result.append({"price":p,"size":s})
        return result
    return {"bids":levels(bids),"asks":levels(asks),
            "timestamp":snapshot.get("timestamp")}


def order_flow(trades):
    t=_trades(trades)
    buy=sum(x["size"] for x in t if x["side"]=="buy")
    sell=sum(x["size"] for x in t if x["side"]=="sell")
    return {"buy_volume":buy,"sell_volume":sell,
            "delta":buy-sell,"total_volume":buy+sell,
            "trade_count":len(t)}


def footprint_chart(trades, tick_size, bucket=None):
    t=_trades(trades); tick=_number(tick_size,"tick_size")
    if tick<=0: raise OrderFlowInputError("tick_size must be positive")
    levels={}
    for x in t:
        price=round(round(x["price"]/tick)*tick,10)
        z=levels.setdefault(price,{"buy":0.0,"sell":0.0})
        z[x["side"]]+=x["size"]
    return [{"price":p,"buy_volume":v["buy"],
             "sell_volume":v["sell"],"delta":v["buy"]-v["sell"]}
            for p,v in sorted(levels.items())]


def bid_ask_imbalance(snapshot, levels=5):
    b=_book(snapshot)
    if levels<1: raise OrderFlowInputError("levels must be positive")
    bid=sum(x["size"] for x in b["bids"][:levels])
    ask=sum(x["size"] for x in b["asks"][:levels])
    total=bid+ask
    return {"bid_size":bid,"ask_size":ask,
            "imbalance":None if total==0 else (bid-ask)/total}


def market_depth(snapshot):
    return _book(snapshot)


def dom(snapshot):
    return market_depth(snapshot)


def time_and_sales(trades):
    return _trades(trades)


def liquidity_heatmap(snapshots):
    if not isinstance(snapshots,(list,tuple)):
        raise OrderFlowInputError("time series of real book snapshots required")
    return [{"timestamp":s.get("timestamp"),**_book(s)} for s in snapshots]


def open_interest(values):
    if values is None:
        raise OrderFlowInputError("provider-sourced open interest series required")
    out=[_number(x,"open interest") for x in values]
    if any(x<0 for x in out): raise OrderFlowInputError("open interest cannot be negative")
    return out


def liquidation_data(records):
    if not isinstance(records,(list,tuple)):
        raise OrderFlowInputError("provider-sourced liquidation records required")
    out=[]
    for r in records:
        if not isinstance(r,dict):
            raise OrderFlowInputError("liquidation record must be a dictionary")
        side=str(r.get("side","")).lower()
        if side not in ("long","short"):
            raise OrderFlowInputError("liquidation side must be long or short")
        out.append({"timestamp":r.get("timestamp"),"side":side,
                    "price":_number(r.get("price"),"liquidation price"),
                    "size":_number(r.get("size"),"liquidation size")})
    return out


def absorption_detection(trades,snapshot,min_trade_size=0.0):
    t=_trades(trades); b=_book(snapshot)
    threshold=_number(min_trade_size,"min_trade_size")
    if threshold<0: raise OrderFlowInputError("threshold cannot be negative")
    bid=sum(x["size"] for x in b["bids"])
    ask=sum(x["size"] for x in b["asks"])
    buy=sum(x["size"] for x in t if x["side"]=="buy" and x["size"]>=threshold)
    sell=sum(x["size"] for x in t if x["side"]=="sell" and x["size"]>=threshold)
    return {"buy_aggression":buy,"sell_aggression":sell,
            "bid_depth":bid,"ask_depth":ask,
            "possible_buy_absorption":buy>0 and bid>buy,
            "possible_sell_absorption":sell>0 and ask>sell,
            "classification":"heuristic_not_confirmed"}


def iceberg_detection(trades,snapshot,min_replenishments=2):
    t=_trades(trades); b=_book(snapshot)
    if min_replenishments<1:
        raise OrderFlowInputError("min_replenishments must be positive")
    # A single snapshot cannot prove replenishment. Multiple timestamped
    # snapshots are needed for defensible iceberg inference.
    return {"status":"insufficient_temporal_book_data",
            "trade_count":len(t),"book_levels":len(b["bids"])+len(b["asks"]),
            "required_replenishments":min_replenishments,
            "classification":"not_detected"}


def large_trade_detection(trades,min_size):
    t=_trades(trades); threshold=_number(min_size,"min_size")
    if threshold<0: raise OrderFlowInputError("min_size cannot be negative")
    return [x for x in t if x["size"]>=threshold]


def volume_clusters(trades,tick_size):
    return footprint_chart(trades,tick_size)


def vwap_deviation(price,vwap):
    p=_number(price,"price"); w=_number(vwap,"vwap")
    if w==0: raise OrderFlowInputError("VWAP cannot be zero")
    return {"absolute":p-w,"percentage":100*(p-w)/abs(w)}


def market_profile(trades,tick_size):
    return footprint_chart(trades,tick_size)


def tpo_profile(records):
    if not isinstance(records,(list,tuple)):
        raise OrderFlowInputError("timestamped price observations required")
    counts={}
    for r in records:
        if not isinstance(r,dict):
            raise OrderFlowInputError("TPO records must be dictionaries")
        p=_number(r.get("price"),"TPO price")
        counts[p]=counts.get(p,0)+1
    return [{"price":p,"tpo_count":counts[p]} for p in sorted(counts)]


def point_of_control(profile):
    if isinstance(profile,dict):
        levels=profile.get("levels")
    else:
        levels=profile
    if not isinstance(levels,(list,tuple)) or not levels:
        raise OrderFlowInputError("nonempty profile levels required")
    best=max(levels,key=lambda x:x.get("volume",x.get("tpo_count",0)))
    if "price" in best: return best["price"]
    return (best["lower"]+best["upper"])/2


def order_book_imbalance(snapshot,levels=5):
    return bid_ask_imbalance(snapshot,levels)


def cumulative_delta(trades):
    t=_trades(trades)
    out=[]; total=0.0
    for x in t:
        total+=x["size"] if x["side"]=="buy" else -x["size"]
        out.append(total)
    return out


def order_flow_imbalance(trades):
    return order_flow(trades)


def market_depth_imbalance(snapshot,levels=5):
    return bid_ask_imbalance(snapshot,levels)


INDICATORS = {
    "ORDER_FLOW":("orderflow","trades","none","Trade-side classified order flow"),
    "FOOTPRINT_CHART":("orderflow","trades","tick_size","Trade footprint by price level"),
    "BID_ASK_IMBALANCE":("orderflow","order_book_snapshot","levels","Real bid ask depth imbalance"),
    "MARKET_DEPTH":("orderflow","order_book_snapshot","none","Real market depth snapshot"),
    "DOM":("orderflow","order_book_snapshot","none","Depth of market snapshot"),
    "TIME_AND_SALES":("orderflow","trades","none","Timestamped executed trades"),
    "LIQUIDITY_HEATMAP":("orderflow","order_book_snapshots","none","Time series of order book depth"),
    "OPEN_INTEREST":("orderflow","provider_values","none","Provider sourced open interest"),
    "LIQUIDATION_DATA":("orderflow","provider_records","none","Provider sourced liquidation records"),
    "ABSORPTION":("orderflow","trades,order_book_snapshot","min_trade_size","Heuristic absorption signal"),
    "ICEBERG_DETECTION":("orderflow","trades,order_book_snapshot","min_replenishments","Requires temporal replenishment evidence"),
    "LARGE_TRADE_DETECTION":("orderflow","trades","min_size","Large executed trades"),
    "VOLUME_CLUSTERS":("orderflow","trades","tick_size","Trade volume by price cluster"),
    "VWAP_DEVIATION":("orderflow","price,vwap","none","Price deviation from VWAP"),
    "MARKET_PROFILE":("orderflow","trades","tick_size","Trade-based price profile"),
    "TPO_PROFILE":("orderflow","timestamped_prices","none","Time-price opportunity profile"),
    "POINT_OF_CONTROL":("orderflow","profile","none","Profile point of control"),
    "ORDER_BOOK_IMBALANCE":("orderflow","order_book_snapshot","levels","Real order book imbalance"),
    "CUMULATIVE_DELTA":("orderflow","trades","none","Cumulative classified trade delta"),
    "ORDER_FLOW_IMBALANCE":("orderflow","trades","none","Aggregated buy sell order flow"),
}

FUNCTIONS = {
    "ORDER_FLOW":order_flow,
    "FOOTPRINT_CHART":footprint_chart,
    "BID_ASK_IMBALANCE":bid_ask_imbalance,
    "MARKET_DEPTH":market_depth,
    "DOM":dom,
    "TIME_AND_SALES":time_and_sales,
    "LIQUIDITY_HEATMAP":liquidity_heatmap,
    "OPEN_INTEREST":open_interest,
    "LIQUIDATION_DATA":liquidation_data,
    "ABSORPTION":absorption_detection,
    "ICEBERG_DETECTION":iceberg_detection,
    "LARGE_TRADE_DETECTION":large_trade_detection,
    "VOLUME_CLUSTERS":volume_clusters,
    "VWAP_DEVIATION":vwap_deviation,
    "MARKET_PROFILE":market_profile,
    "TPO_PROFILE":tpo_profile,
    "POINT_OF_CONTROL":point_of_control,
    "ORDER_BOOK_IMBALANCE":order_book_imbalance,
    "CUMULATIVE_DELTA":cumulative_delta,
    "ORDER_FLOW_IMBALANCE":order_flow_imbalance,
}
