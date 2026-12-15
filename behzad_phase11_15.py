from pathlib import Path
from datetime import datetime
import shutil, math, textwrap

ROOT = Path.cwd()
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP = ROOT / "database/backups" / f"pre_phase11_15_{STAMP}"
BACKUP.mkdir(parents=True, exist_ok=True)

def write(rel, source):
    path = ROOT / rel
    if path.exists():
        target = BACKUP / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(source).lstrip(), encoding="utf-8")
    print("UPDATED:", rel)

write("src/risk/__init__.py", """
from .engine import *
""")

write("src/risk/engine.py", """
import math

def _values(values, name, minimum=1):
    if values is None:
        raise ValueError(f"{name} is required")
    result = [float(x) for x in values]
    if len(result) < minimum or any(not math.isfinite(x) for x in result):
        raise ValueError(f"invalid {name}")
    return result

def volatility(returns, periods_per_year=1):
    x = _values(returns, "returns", 2)
    p = float(periods_per_year)
    if not math.isfinite(p) or p <= 0:
        raise ValueError("periods_per_year must be positive")
    mean = sum(x)/len(x)
    variance = sum((v-mean)**2 for v in x)/(len(x)-1)
    return math.sqrt(variance), math.sqrt(variance*p)

def drawdown_series(equity):
    x = _values(equity, "equity")
    peak, result = x[0], []
    for value in x:
        peak = max(peak, value)
        result.append(value/peak-1 if peak > 0 else None)
    return result

def maximum_drawdown(equity):
    values = [x for x in drawdown_series(equity) if x is not None]
    return abs(min(values)) if values else None

def historical_var(returns, confidence=0.95):
    x = sorted(_values(returns, "returns"))
    c = float(confidence)
    if not 0 < c < 1:
        raise ValueError("confidence must be between 0 and 1")
    pos = (1-c)*(len(x)-1)
    lo, hi = math.floor(pos), math.ceil(pos)
    q = x[lo] + (x[hi]-x[lo])*(pos-lo)
    return max(0.0, -q)

def historical_expected_shortfall(returns, confidence=0.95):
    x = sorted(_values(returns, "returns"))
    c = float(confidence)
    if not 0 < c < 1:
        raise ValueError("confidence must be between 0 and 1")
    remaining = (1-c)*len(x)
    total, mass = 0.0, remaining
    for value in x:
        weight = min(1.0, remaining)
        total += value*weight
        remaining -= weight
        if remaining <= 1e-12:
            break
    return max(0.0, -total/mass)

def stress_test(portfolio_value, shocks):
    value = float(portfolio_value)
    if not math.isfinite(value) or value < 0 or not isinstance(shocks, dict) or not shocks:
        raise ValueError("invalid stress inputs")
    result = {}
    for name, shock in shocks.items():
        shock = float(shock)
        if not math.isfinite(shock) or shock < -1:
            raise ValueError(f"invalid shock: {name}")
        result[str(name)] = {"shock": shock, "pnl": value*shock,
                             "stressed_value": value*(1+shock)}
    return result

def concentration(weights):
    x = _values(weights, "weights")
    if any(v < 0 for v in x) or sum(x) <= 0:
        raise ValueError("invalid weights")
    total = sum(x)
    w = [v/total for v in x]
    hhi = sum(v*v for v in w)
    return {"weights": w, "hhi": hhi,
            "effective_positions": 1/hhi, "largest_weight": max(w)}

def risk_report(returns, equity=None, confidence=0.95, periods_per_year=1):
    x = _values(returns, "returns", 2)
    period_vol, annual_vol = volatility(x, periods_per_year)
    result = {"observations": len(x), "volatility_period": period_vol,
              "volatility_annualized": annual_vol,
              "historical_var": historical_var(x, confidence),
              "historical_expected_shortfall": historical_expected_shortfall(x, confidence)}
    if equity is not None:
        result["maximum_drawdown"] = maximum_drawdown(equity)
    return result
""")

write("src/portfolio/__init__.py", """
from .engine import *
""")

write("src/portfolio/engine.py", """
import math

def _vector(values, name, minimum=1):
    if values is None:
        raise ValueError(f"{name} is required")
    x = [float(v) for v in values]
    if len(x) < minimum or any(not math.isfinite(v) for v in x):
        raise ValueError(f"invalid {name}")
    return x

def normalize_weights(weights):
    w = _vector(weights, "weights")
    if any(v < 0 for v in w) or sum(w) <= 0:
        raise ValueError("invalid weights")
    total = sum(w)
    return [v/total for v in w]

def weighted_return(weights, asset_returns):
    w, r = normalize_weights(weights), _vector(asset_returns, "asset_returns")
    if len(w) != len(r):
        raise ValueError("length mismatch")
    return sum(a*b for a,b in zip(w,r))

def portfolio_return_series(weights, asset_return_series):
    w = normalize_weights(weights)
    if len(w) != len(asset_return_series):
        raise ValueError("asset count mismatch")
    series = [_vector(x, "asset series") for x in asset_return_series]
    if len({len(x) for x in series}) != 1:
        raise ValueError("series length mismatch")
    return [sum(w[i]*series[i][t] for i in range(len(w)))
            for t in range(len(series[0]))]

def portfolio_variance(weights, covariance_matrix):
    w = normalize_weights(weights)
    n = len(w)
    if len(covariance_matrix) != n or any(len(row) != n for row in covariance_matrix):
        raise ValueError("covariance matrix dimensions mismatch")
    m = [[float(v) for v in row] for row in covariance_matrix]
    if any(not math.isfinite(v) for row in m for v in row):
        raise ValueError("non-finite covariance")
    for i in range(n):
        for j in range(n):
            if abs(m[i][j]-m[j][i]) > 1e-8:
                raise ValueError("covariance matrix must be symmetric")
    result = sum(w[i]*m[i][j]*w[j] for i in range(n) for j in range(n))
    if result < -1e-10:
        raise ValueError("negative portfolio variance")
    return max(0.0, result)

def portfolio_volatility(weights, covariance_matrix):
    return math.sqrt(portfolio_variance(weights, covariance_matrix))

def diversification_report(weights, asset_names=None):
    w = normalize_weights(weights)
    names = asset_names or [f"asset_{i}" for i in range(len(w))]
    if len(names) != len(w):
        raise ValueError("asset_names length mismatch")
    hhi = sum(x*x for x in w)
    return {"positions": [{"asset": str(names[i]), "weight": w[i]} for i in range(len(w))],
            "hhi": hhi, "effective_positions": 1/hhi,
            "largest_weight": max(w), "active_share": None,
            "active_share_note": "Requires benchmark constituent weights."}

def rebalance_trades(current_weights, target_weights, portfolio_value):
    a, b = normalize_weights(current_weights), normalize_weights(target_weights)
    value = float(portfolio_value)
    if len(a) != len(b) or not math.isfinite(value) or value < 0:
        raise ValueError("invalid rebalance inputs")
    return [{"asset_index": i, "current_weight": a[i], "target_weight": b[i],
             "trade_value": (b[i]-a[i])*value} for i in range(len(a))]

def performance_attribution(weights, asset_returns, benchmark_return=None):
    w, r = normalize_weights(weights), _vector(asset_returns, "asset_returns")
    if len(w) != len(r):
        raise ValueError("length mismatch")
    contributions = [w[i]*r[i] for i in range(len(w))]
    total = sum(contributions)
    result = {"contributions": contributions, "portfolio_return": total}
    if benchmark_return is not None:
        b = float(benchmark_return)
        if not math.isfinite(b):
            raise ValueError("invalid benchmark")
        result.update(benchmark_return=b, active_return=total-b)
    return result

def tracking_error(portfolio_returns, benchmark_returns, periods_per_year=1):
    p, b = _vector(portfolio_returns, "portfolio_returns", 2), _vector(benchmark_returns, "benchmark_returns", 2)
    factor = float(periods_per_year)
    if len(p) != len(b) or not math.isfinite(factor) or factor <= 0:
        raise ValueError("invalid tracking error inputs")
    d = [x-y for x,y in zip(p,b)]
    mean = sum(d)/len(d)
    return math.sqrt(sum((x-mean)**2 for x in d)/(len(d)-1)*factor)

def portfolio_stress_test(weights, asset_shocks, portfolio_value):
    w, s = normalize_weights(weights), _vector(asset_shocks, "asset_shocks")
    value = float(portfolio_value)
    if len(w) != len(s) or not math.isfinite(value) or value < 0 or any(x < -1 for x in s):
        raise ValueError("invalid portfolio stress inputs")
    shock = sum(a*b for a,b in zip(w,s))
    return {"portfolio_shock": shock, "pnl": value*shock,
            "stressed_value": value*(1+shock)}
""")

write("src/derivatives/__init__.py", """
from .engine import *
""")

write("src/derivatives/engine.py", """
import math

def _f(value, name):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite")
    return x

def _cdf(x):
    return 0.5*(1+math.erf(x/math.sqrt(2)))

def black_scholes_price(spot, strike, time_to_expiry, risk_free_rate,
                        volatility, option_type="call", dividend_yield=0.0):
    s,k,t,r,v,q = [_f(x,n) for x,n in [
        (spot,"spot"),(strike,"strike"),(time_to_expiry,"time"),
        (risk_free_rate,"rate"),(volatility,"volatility"),(dividend_yield,"dividend")]]
    kind = str(option_type).lower()
    if s <= 0 or k <= 0 or t < 0 or v < 0 or kind not in ("call","put"):
        raise ValueError("invalid option inputs")
    if t == 0:
        return max(0,s-k) if kind == "call" else max(0,k-s)
    if v == 0:
        a,b = s*math.exp(-q*t),k*math.exp(-r*t)
        return max(0,a-b) if kind == "call" else max(0,b-a)
    root = math.sqrt(t)
    d1 = (math.log(s/k)+(r-q+v*v/2)*t)/(v*root)
    d2 = d1-v*root
    if kind == "call":
        return s*math.exp(-q*t)*_cdf(d1)-k*math.exp(-r*t)*_cdf(d2)
    return k*math.exp(-r*t)*_cdf(-d2)-s*math.exp(-q*t)*_cdf(-d1)

def put_call_parity(call_price, put_price, spot, strike, risk_free_rate,
                    time_to_expiry, dividend_yield=0.0):
    c,p,s,k,r,t,q = [_f(x,n) for x,n in [
        (call_price,"call"),(put_price,"put"),(spot,"spot"),(strike,"strike"),
        (risk_free_rate,"rate"),(time_to_expiry,"time"),(dividend_yield,"dividend")]]
    if min(c,p,s,k) < 0 or s == 0 or k == 0 or t < 0:
        raise ValueError("invalid parity inputs")
    theoretical = s*math.exp(-q*t)-k*math.exp(-r*t)
    return {"call_minus_put": c-p, "theoretical_difference": theoretical,
            "parity_residual": c-p-theoretical}

def option_greeks(spot, strike, time_to_expiry, risk_free_rate,
                  volatility, option_type="call", dividend_yield=0.0):
    s,k,t,r,v,q = [_f(x,n) for x,n in [
        (spot,"spot"),(strike,"strike"),(time_to_expiry,"time"),
        (risk_free_rate,"rate"),(volatility,"volatility"),(dividend_yield,"dividend")]]
    kind = str(option_type).lower()
    if s <= 0 or k <= 0 or t <= 0 or v <= 0 or kind not in ("call","put"):
        raise ValueError("Greeks require positive spot, strike, time and volatility")
    root = math.sqrt(t)
    d1 = (math.log(s/k)+(r-q+v*v/2)*t)/(v*root)
    d2 = d1-v*root
    pdf = math.exp(-d1*d1/2)/math.sqrt(2*math.pi)
    delta = math.exp(-q*t)*_cdf(d1)
    if kind == "put":
        delta -= math.exp(-q*t)
    gamma = math.exp(-q*t)*pdf/(s*v*root)
    vega = s*math.exp(-q*t)*pdf*root/100
    if kind == "call":
        theta = (-s*math.exp(-q*t)*pdf*v/(2*root)-r*k*math.exp(-r*t)*_cdf(d2)+q*s*math.exp(-q*t)*_cdf(d1))/365
        rho = k*t*math.exp(-r*t)*_cdf(d2)/100
    else:
        theta = (-s*math.exp(-q*t)*pdf*v/(2*root)+r*k*math.exp(-r*t)*_cdf(-d2)-q*s*math.exp(-q*t)*_cdf(-d1))/365
        rho = -k*t*math.exp(-r*t)*_cdf(-d2)/100
    return {"delta":delta,"gamma":gamma,"theta_per_day":theta,"vega_per_1pct":vega,"rho_per_1pct":rho}

def implied_volatility(market_price, spot, strike, time_to_expiry,
                       risk_free_rate, option_type="call", dividend_yield=0.0,
                       tolerance=1e-8, max_iterations=200):
    target = _f(market_price,"market_price")
    if target < 0:
        raise ValueError("market price cannot be negative")
    low, high = 1e-8, 5.0
    pl = black_scholes_price(spot,strike,time_to_expiry,risk_free_rate,low,option_type,dividend_yield)
    ph = black_scholes_price(spot,strike,time_to_expiry,risk_free_rate,high,option_type,dividend_yield)
    if target < pl-tolerance or target > ph+tolerance:
        raise ValueError("market price outside model bounds")
    for _ in range(int(max_iterations)):
        mid = (low+high)/2
        price = black_scholes_price(spot,strike,time_to_expiry,risk_free_rate,mid,option_type,dividend_yield)
        if abs(price-target) <= tolerance:
            return mid
        if price < target:
            low = mid
        else:
            high = mid
    return (low+high)/2

def futures_basis(futures_price, spot_price):
    f,s = _f(futures_price,"futures"),_f(spot_price,"spot")
    if s <= 0:
        raise ValueError("spot must be positive")
    return {"absolute_basis":f-s,"percentage_basis":(f-s)/s}

def futures_curve_classification(prices):
    x = [_f(v,"price") for v in prices]
    if len(x) < 2:
        raise ValueError("at least two prices required")
    if any(v <= 0 for v in x):
        state = "invalid_nonpositive_prices"
    elif all(x[i] <= x[i+1] for i in range(len(x)-1)):
        state = "contango"
    elif all(x[i] >= x[i+1] for i in range(len(x)-1)):
        state = "backwardation"
    else:
        state = "mixed"
    return {"classification":state,"prices":x}

def volatility_skew(strikes, implied_vols):
    k,v = [_f(x,"strike") for x in strikes],[_f(x,"volatility") for x in implied_vols]
    if len(k) != len(v) or len(k) < 2 or any(x <= 0 for x in k+v):
        raise ValueError("invalid volatility surface points")
    return [{"strike":a,"implied_volatility":b} for a,b in sorted(zip(k,v))]

def hedging_units(portfolio_delta, contract_delta, contract_multiplier=1):
    p,d,m = _f(portfolio_delta,"portfolio delta"),_f(contract_delta,"contract delta"),_f(contract_multiplier,"multiplier")
    if d == 0 or m <= 0:
        raise ValueError("invalid hedge contract")
    return -p/(d*m)
""")

write("tests/test_phase11_15.py", """
import math
import pytest
from src.risk.engine import volatility, maximum_drawdown, historical_var, historical_expected_shortfall, stress_test, concentration
from src.portfolio.engine import normalize_weights, weighted_return, portfolio_return_series, portfolio_variance, portfolio_volatility, diversification_report, rebalance_trades, performance_attribution, tracking_error, portfolio_stress_test
from src.derivatives.engine import put_call_parity, black_scholes_price, option_greeks, implied_volatility, futures_basis, futures_curve_classification, volatility_skew, hedging_units

def test_risk():
    assert volatility([.01,-.01,.02],252)[1] > 0
    assert maximum_drawdown([100,110,99,120]) == pytest.approx(.1)
    assert historical_var([-.1,-.05,.01,.02,.03],.8) >= 0
    assert historical_expected_shortfall([-.1,-.05,.01,.02,.03],.8) >= 0
    assert stress_test(1000,{"down":-.2})["down"]["stressed_value"] == 800
    assert concentration([50,30,20])["hhi"] == pytest.approx(.38)

def test_portfolio():
    assert normalize_weights([2,2]) == [.5,.5]
    assert weighted_return([.5,.5],[.1,.2]) == pytest.approx(.15)
    assert portfolio_return_series([.5,.5],[[.1,.2],[.2,0]]) == pytest.approx([.15,.1])
    cov = [[.04,.01],[.01,.09]]
    assert portfolio_variance([.5,.5],cov) == pytest.approx(.0375)
    assert portfolio_volatility([.5,.5],cov) == pytest.approx(math.sqrt(.0375))
    assert diversification_report([60,40])["largest_weight"] == pytest.approx(.6)
    assert rebalance_trades([.8,.2],[.5,.5],1000)[0]["trade_value"] == pytest.approx(-300)
    assert performance_attribution([.5,.5],[.1,.2],.12)["active_return"] == pytest.approx(.03)
    assert tracking_error([.1,.2],[.1,.2],252) == pytest.approx(0)
    assert portfolio_stress_test([.5,.5],[-.2,-.1],1000)["stressed_value"] == pytest.approx(850)

def test_derivatives():
    assert put_call_parity(10,5,100,100,0,0)["parity_residual"] == pytest.approx(0)
    price = black_scholes_price(100,100,1,.05,.2,"call")
    assert price > 0
    assert option_greeks(100,100,1,.05,.2)["gamma"] > 0
    assert implied_volatility(price,100,100,1,.05) == pytest.approx(.2,abs=1e-5)
    assert futures_basis(105,100)["percentage_basis"] == pytest.approx(.05)
    assert futures_curve_classification([100,102,105])["classification"] == "contango"
    assert len(volatility_skew([90,100,110],[.3,.2,.25])) == 3
    assert hedging_units(100,.5,100) == pytest.approx(-2)

def test_invalid_inputs():
    with pytest.raises(ValueError):
        volatility([.1,float("nan")])
    with pytest.raises(ValueError):
        black_scholes_price(-1,100,1,.05,.2)
""")

catalog = {
"11": ["چرخه عمر صنعت","ساختار رقابت","پنج نیروی پورتر","زنجیره ارزش","SWOT","PESTEL","مزیت رقابتی","سهم بازار","قدرت قیمت‌گذاری","ظرفیت تولید","نرخ بهره‌برداری","فروش داخلی","صادرات","مواد اولیه","بهای تمام‌شده","ریسک تأمین","مشتریان","تأمین‌کنندگان","رقبا","سرمایه‌گذاری توسعه‌ای","پروژه‌های در دست اجرا","طرح‌های توسعه"],
"12": ["گزارش مالی فصلی","گزارش ماهانه","مجامع عمومی","افزایش سرمایه","تقسیم سود","تغییر مدیران","قراردادهای جدید","مناقصات","مزایدات","افشای اطلاعات بااهمیت","توقف و بازگشایی نماد","عرضه اولیه","تغییر قوانین","سیاست‌های دولت","اخبار صنعت","رویدادهای جهانی","واکنش قیمت به خبر","تفاوت انتظار و نتیجه واقعی"],
"13": ["ریسک بازار","ریسک اعتباری","ریسک نقدشوندگی","ریسک عملیاتی","ریسک سیستماتیک","ریسک غیرسیستماتیک","ریسک تمرکز","ریسک مدل","ریسک طرف مقابل","ریسک سرایت","VaR","Conditional VaR","Expected Shortfall","آزمون تنش","تحلیل سناریو","تحلیل حساسیت","شناسایی ریسک","اندازه‌گیری نوسان","اندازه‌گیری افت سرمایه","همبستگی دارایی‌ها","تمرکز پرتفوی","ریسک صنعت","ریسک ارز","ریسک نرخ بهره","محدودیت‌های ریسک","هشدارهای ریسک","پایش مستمر ریسک"],
"14": ["تخصیص دارایی","بهینه‌سازی پرتفوی","Mean-Variance","Markowitz","Risk Parity","Minimum Variance","Maximum Sharpe","Black-Litterman","CAPM","Fama-French","سرمایه‌گذاری عاملی","مومنتوم","ارزشی","رشدی","کیفیت","نوسان پایین","سود تقسیمی","تنوع‌بخشی","بازمتوازن‌سازی","انتساب عملکرد","مقایسه با معیار","Tracking Error","Active Share","آزمون تنش پرتفوی"],
"15": ["تحلیل اختیار معامله","تحلیل قرارداد آتی","تحلیل قرارداد سلف","تحلیل سوآپ","برابری اختیار خرید و فروش","نوسان ضمنی","نوسان تاریخی","یونانی‌های اختیار","Delta","Gamma","Theta","Vega","Rho","سطح نوسان","چولگی نوسان","ساختار زمانی","موقعیت‌های باز","مبنا","Contango","Backwardation","پوشش ریسک"]
}
lines = ["# فهرست مرجع اجرایی ۱۱ تا ۱۵",""]
for stage, items in catalog.items():
    lines += [f"## مرحله {stage}"]
    lines += [f"- {stage}.{i}: {item} — ثبت مرجع؛ نیازمند تطبیق با سند مادر و آزمون پذیرش" for i,item in enumerate(items,1)]
    lines += [""]
write("PROJECT_CONTROL/MASTER_TASK_LIST_11_15.md", "\\n".join(lines))
write("PROJECT_CONTROL/PHASE_STATUS_11_15.md", f"""
# وضعیت بسته ۱۱ تا ۱۵
تاریخ: {STAMP}
۱۱ و ۱۲: ماژول‌های موجود حفظ شده‌اند؛ بازنویسی نشده‌اند.
۱۳: موتور محاسبات پایه ریسک ایجاد شد.
۱۴: محاسبات پایه پرتفوی ایجاد شد.
۱۵: مدل پایه قیمت‌گذاری اختیار و مشتقات ایجاد شد.
آزمون‌های جدید: tests/test_phase11_15.py
وضعیت پذیرش: منوط به اجرای آزمون در Termux.
موارد پیشرفته مانند بهینه‌سازی کامل Markowitz، Risk Parity، Black-Litterman، CAPM و Fama-French صرفاً ثبت شده‌اند و پیاده‌سازی کامل آن‌ها ادعا نمی‌شود.
هیچ داده بازار یا قیمت واقعی ساخته نشده است.
""")

print("BACKUP:", BACKUP)
print("PACKAGE FILES CREATED")
