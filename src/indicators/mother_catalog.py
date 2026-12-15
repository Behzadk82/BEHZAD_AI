from __future__ import annotations

from datetime import datetime, timezone
import json
import re

MOTHER_GROUPS = {'2.1': ['SMA', 'EMA', 'WMA', 'VWMA', 'SMMA', 'DEMA', 'TEMA', 'HMA', 'ZLEMA', 'KAMA', 'ALMA', 'McGinley Dynamic', 'Supertrend', 'Ichimoku Cloud', 'Parabolic SAR', 'ADX', 'Aroon', 'Vortex Indicator', 'DMI', 'MACD', 'TRIX', 'Linear Regression', 'Moving Average Ribbon', 'Alligator', 'Fractal Adaptive Moving Average', 'Chande Kroll Stop', 'Coppock Curve', 'Schaff Trend Cycle', 'SSL Channel', 'Trend Magic'], '2.2': ['RSI', 'Stochastic RSI', 'Stochastic Oscillator', 'Williams %R', 'CCI', 'ROC', 'Momentum', 'MACD Histogram', 'TSI', 'Ultimate Oscillator', 'Fisher Transform', 'Relative Vigor Index (RVI)', 'Chande Momentum Oscillator (CMO)', 'Awesome Oscillator', 'Accelerator Oscillator', 'KST', 'DPO', 'PPO', 'Balance of Power', 'Elder Ray Index', 'Connors RSI', 'Relative Momentum Index', 'Qstick', 'SMI Ergodic', 'Price Oscillator'], '2.3': ['Bollinger Bands', 'Bollinger Bandwidth', 'ATR', 'NATR', 'Keltner Channels', 'Donchian Channels', 'Chaikin Volatility', 'Historical Volatility', 'Parkinson Volatility', 'Garman-Klass Volatility', 'Rogers-Satchell Volatility', 'Yang-Zhang Volatility', 'Standard Deviation', 'Ulcer Index', 'VIX', 'Choppiness Index', 'Squeeze Momentum', 'Average Range', 'Volatility Stop', 'Mass Index'], '2.4': ['Volume', 'Volume SMA', 'OBV', 'MFI', 'CMF', 'Chaikin Oscillator', 'Accumulation/Distribution', 'Volume Profile', 'Fixed Range Volume Profile', 'Visible Range Volume Profile', 'VWAP', 'Anchored VWAP', 'VWMA', 'PVT', 'Force Index', 'Ease of Movement', 'Klinger Volume Oscillator', 'Negative Volume Index', 'Positive Volume Index', 'Volume Rate of Change', 'Relative Volume', 'Volume Delta', 'Cumulative Volume Delta', 'Buy/Sell Volume', 'Market Facilitation Index'], '2.5': ['Pivot Points', 'Fibonacci Pivot Points', 'Camarilla Pivot Points', 'Woodie Pivot Points', 'DeMark Pivot Points', 'Fibonacci Retracement', 'Fibonacci Extension', 'Fibonacci Projection', 'Fibonacci Time Zones', 'ZigZag', 'Fractals', 'Donchian Breakout', 'Support and Resistance Zones', 'Automatic Trendlines', 'Price Channels', 'Gann Fan', 'Gann Square', 'Andrews Pitchfork', 'Median Lines', 'Market Structure High/Low'], '2.6': ['Order Flow', 'Footprint Chart', 'Volume Delta', 'Cumulative Delta', 'Bid/Ask Imbalance', 'Market Depth', 'DOM', 'Time and Sales', 'Liquidity Heatmap', 'Order Book Imbalance', 'Open Interest', 'Liquidation Data', 'Absorption', 'Iceberg Order Detection', 'Large Trade Detection', 'Volume Clusters', 'VWAP Deviation', 'Market Profile', 'TPO Profile', 'Point of Control (POC)'], '2.7': ['Z-Score', 'Standard Score', 'Linear Regression Slope', 'R-Squared', 'Correlation Coefficient', 'Covariance', 'Beta', 'Alpha', 'Sharpe Ratio', 'Sortino Ratio', 'Information Ratio', 'Treynor Ratio', 'Maximum Drawdown', 'Calmar Ratio', 'Hurst Exponent', 'Entropy', 'Fractal Dimension', 'Autocorrelation', 'Rolling Correlation', 'Rolling Volatility', 'Skewness', 'Kurtosis', 'Percentile Rank', 'Quantile Regression', 'Monte Carlo Simulation'], '2.8': ['Ehlers MESA', 'Hilbert Transform', 'Dominant Cycle Period', 'Sinewave Indicator', 'Fisher Cycle', 'Spectral Analysis', 'Fourier Transform', 'Wavelet Analysis', 'Seasonal Cycle', 'Time Series Decomposition', 'Cycle Oscillator', 'Calendar Seasonality'], '2.9': ['TTM Squeeze', 'Squeeze Pro', 'QQE', 'SSL Hybrid', 'WaveTrend', 'VFI', 'Vortex Trend', 'Elder Impulse System', 'Impulse MACD', 'Trend Trigger Factor', 'VPCI', 'Relative Volume at Time', 'AlphaTrend', 'HalfTrend', 'UT Bot', 'Chandelier Exit', 'ATR Trailing Stop', 'Range Filter', 'Adaptive Trend Indicator', 'Machine Learning Trend Classifier'], '2.10': ['قدرت خرید حقیقی به حقوقی', 'قدرت فروش حقیقی به حقوقی', 'سرانه خرید حقیقی', 'سرانه فروش حقیقی', 'نسبت تعداد خریداران به فروشندگان', 'نسبت حجم خرید حقیقی به فروش حقیقی', 'ورود پول حقیقی', 'خروج پول حقیقی', 'جریان نقدینگی حقیقی', 'ارزش معاملات خرد', 'نسبت ارزش معاملات به ارزش بازار', 'حجم مشکوک', 'نسبت حجم امروز به میانگین حجم ماه', 'تعداد کدهای فعال خریدار', 'تعداد کدهای فعال فروشنده', 'صف خرید و صف فروش', 'نسبت سفارش خرید به فروش', 'تغییر مالکیت حقیقی و حقوقی', 'قدرت سفارش\u200cها', 'ارزش معاملات بلوکی', 'تغییرات شناوری', 'نسبت حجم معاملات به سهام شناور', 'بازده تعدیل\u200cشده با سود نقدی', 'بازده شاخص هم\u200cوزن', 'همبستگی نماد با شاخص کل']}

def normalize_name(value):
    value = str(value).strip().lower()
    value = value.replace("–", "-").replace("—", "-")
    value = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "_", value)
    return re.sub(r"_+", "_", value).strip("_")

def mother_catalog():
    result = []
    for subgroup, names in MOTHER_GROUPS.items():
        for ordinal, exact_name in enumerate(names, 1):
            result.append({
                "reference_id": f"01.{subgroup}.{ordinal:03d}",
                "subgroup": subgroup,
                "ordinal": ordinal,
                "exact_name": exact_name,
                "normalized_name": normalize_name(exact_name),
            })
    return result

def _implementation_key(name, implemented):
    normalized = normalize_name(name).upper()
    aliases = {
        "BOLLINGER_BANDS": "BOLLINGER",
        "BOLLINGER_BANDWIDTH": "BOLLINGER_BANDWIDTH",
        "WILLIAMS_R": "WILLIAMS_R",
        "ICHIMOKU_CLOUD": "ICHIMOKU",
        "ACCUMULATION_DISTRIBUTION": "ADL",
        "POINT_OF_CONTROL_POC": "POINT_OF_CONTROL",
        "DOMINANT_CYCLE_PERIOD": "DOMINANT_CYCLE",
        "FRACTAL_ADAPTIVE_MOVING_AVERAGE": "FRAMA",
    # BEHZAD_CODE99_STAGE02_BATCH2_ALIASES_V1
        "ELDER_RAY_INDEX": "ELDER_RAY",
        "RELATIVE_MOMENTUM_INDEX": "RMI",
        "KELTNER_CHANNELS": "KELTNER",
        "DONCHIAN_CHANNELS": "DONCHIAN",
        "STANDARD_DEVIATION": "ROLLING_STD",
        "CHande_Kroll_Stop": "CHANDE_KROLL_STOP",
    # BEHZAD_CODE100_STAGE02_BATCH3_ALIASES_V1
        "NEGATIVE_VOLUME_INDEX": "NVI",
        "POSITIVE_VOLUME_INDEX": "PVI",
        "VOLUME_RATE_OF_CHANGE": "VOLUME_ROC",
        "SUPPORT_AND_RESISTANCE_ZONES": "SUPPORT_RESISTANCE_ZONES",
        "MARKET_STRUCTURE_HIGH_LOW": "MARKET_STRUCTURE",
    }
    # BEHZAD_CODE97_MOTHER_REFERENCE_ALIAS_MAP_V1
    aliases.update({
        "VORTEX_INDICATOR": "VORTEX",
        "LINEAR_REGRESSION": "LINEAR_REGRESSION_INDICATOR",
        "STOCHASTIC_OSCILLATOR": "STOCHASTIC",
        "RELATIVE_VIGOR_INDEX_RVI": "RVI",
        "CHANDE_MOMENTUM_OSCILLATOR_CMO": "CMO",
    })
    # BEHZAD_CODE101_STAGE02_IRAN_BATCH1_ALIASES_V1
    aliases.update({
        "قدرت_خرید_حقیقی_به_حقوقی": "IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER",
        "قدرت_فروش_حقیقی_به_حقوقی": "IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER",
        "سرانه_خرید_حقیقی": "IRAN_RETAIL_AVERAGE_BUY_VALUE",
        "سرانه_فروش_حقیقی": "IRAN_RETAIL_AVERAGE_SELL_VALUE",
        "نسبت_تعداد_خریداران_به_فروشندگان": "IRAN_BUYER_SELLER_COUNT_RATIO",
    })
    # BEHZAD_CODE102_STAGE02_IRAN_BATCH2_ALIASES_V1
    aliases.update({
        "نسبت_حجم_خرید_حقیقی_به_فروش_حقیقی": "IRAN_RETAIL_BUY_SELL_VOLUME_RATIO",
        "ورود_پول_حقیقی": "IRAN_RETAIL_MONEY_INFLOW",
        "خروج_پول_حقیقی": "IRAN_RETAIL_MONEY_OUTFLOW",
        "جریان_نقدینگی_حقیقی": "IRAN_RETAIL_NET_CASH_FLOW",
        "ارزش_معاملات_خرد": "IRAN_SMALL_TRADE_TURNOVER_VALUE",
    })
    # BEHZAD_CODE103_STAGE02_IRAN_BATCH3_ALIASES_V1
    aliases.update({
        "نسبت_ارزش_معاملات_به_ارزش_بازار": "IRAN_TURNOVER_TO_MARKET_CAP_RATIO",
        "حجم_مشکوک": "IRAN_SUSPICIOUS_VOLUME_FLAG",
        "نسبت_حجم_امروز_به_میانگین_حجم_ماه": "IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO",
        "تعداد_کدهای_فعال_خریدار": "IRAN_ACTIVE_BUYER_CODE_COUNT",
        "تعداد_کدهای_فعال_فروشنده": "IRAN_ACTIVE_SELLER_CODE_COUNT",
    })
    # BEHZAD_CODE105_STAGE02_IRAN_BATCH5_ALIASES_V1
    aliases.update({
        "تغییرات_شناوری": "IRAN_FREE_FLOAT_CHANGE",
        "نسبت_حجم_معاملات_به_سهام_شناور": "IRAN_VOLUME_TO_FREE_FLOAT_RATIO",
        "بازده_تعدیل_شده_با_سود_نقدی": "IRAN_DIVIDEND_ADJUSTED_RETURN",
        "بازده_شاخص_هم_وزن": "IRAN_EQUAL_WEIGHT_INDEX_RETURN",
        "همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_CORRELATION",
    })
    # BEHZAD_CODE104_STAGE02_IRAN_BATCH4_ALIASES_V1
    aliases.update({
        "صف_خرید_و_صف_فروش": "IRAN_BUY_SELL_QUEUE_STATE",
        "نسبت_سفارش_خرید_به_فروش": "IRAN_BUY_SELL_ORDER_VOLUME_RATIO",
        "تغییر_مالکیت_حقیقی_و_حقوقی": "IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE",
        "قدرت_سفارش_ها": "IRAN_ORDER_POWER_RATIO",
        "ارزش_معاملات_بلوکی": "IRAN_BLOCK_TRADE_VALUE",
    })
    # BEHZAD_CODE105_FIX1_STAGE02_IRAN_BATCH5_ALIASES_V1
    aliases.update({
        "تغییرات_شناوری": "IRAN_FREE_FLOAT_CHANGE",
        "نسبت_حجم_معاملات_به_سهام_شناور": "IRAN_VOLUME_TO_FREE_FLOAT_RATIO",
        "بازده_تعدیل_شده_با_سود_نقدی": "IRAN_DIVIDEND_ADJUSTED_RETURN",
        "بازده_شاخص_هم_وزن": "IRAN_EQUAL_WEIGHT_INDEX_RETURN",
        "همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_ROLLING_CORRELATION",
    })
    candidate = aliases.get(normalized, normalized)
    if candidate in implemented:
        return candidate
    if candidate.replace("_", "") in {
        key.replace("_", "") for key in implemented
    }:
        for key in implemented:
            if key.replace("_", "") == candidate.replace("_", ""):
                return key
    return None

def build_mapped_catalog(registry_catalog):
    implemented = {
        str(item["name"]).upper(): item
        for item in registry_catalog
    }
    result = []
    for item in mother_catalog():
        key = _implementation_key(item["exact_name"], implemented)
        implementation = implemented.get(key) if key else None
        result.append({
            **item,
            "implementation_key": key,
            "implementation_status": (
                "implemented" if implementation else "not_implemented"
            ),
            "implementation_indicator_id": (
                implementation.get("indicator_id")
                if implementation else None
            ),
            "inputs": (
                implementation.get("inputs")
                if implementation else None
            ),
            "parameters": (
                implementation.get("parameters")
                if implementation else None
            ),
            "output_type": (
                implementation.get("output_type")
                if implementation else None
            ),
            "trading_signal": False,
            "limitations": (
                ["Requires appropriate real order-level data"]
                if item["subgroup"] == "2.6"
                else []
            ),
        })
    return result

def register_mother_catalog(connection, registry_catalog):
    catalog = build_mapped_catalog(registry_catalog)
    stamp = datetime.now(timezone.utc).isoformat()
    rows = []
    for item in catalog:
        rows.append((
            item["reference_id"],
            item["subgroup"],
            item["ordinal"],
            item["exact_name"],
            item["normalized_name"],
            item["implementation_key"],
            item["implementation_status"],
            json.dumps(item["inputs"], ensure_ascii=False),
            json.dumps(item["parameters"], ensure_ascii=False),
            json.dumps(item["limitations"], ensure_ascii=False),
            stamp,
        ))
    connection.executemany(
        """
        INSERT INTO mother_indicator_references(
            reference_id, subgroup, ordinal, exact_name,
            normalized_name, implementation_key,
            implementation_status, inputs_json,
            parameters_json, limitations_json, updated_at
        )
        VALUES(?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(reference_id) DO UPDATE SET
            subgroup=excluded.subgroup,
            ordinal=excluded.ordinal,
            exact_name=excluded.exact_name,
            normalized_name=excluded.normalized_name,
            implementation_key=excluded.implementation_key,
            implementation_status=excluded.implementation_status,
            inputs_json=excluded.inputs_json,
            parameters_json=excluded.parameters_json,
            limitations_json=excluded.limitations_json,
            updated_at=excluded.updated_at
        """,
        rows,
    )
    return catalog
