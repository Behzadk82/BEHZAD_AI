"""Dependency-free quantitative, baseline ML and sentiment primitives."""
from __future__ import annotations
import math
import re
import statistics
from collections import Counter


def _nums(values):
    out = [float(x) for x in values]
    if not out or any(not math.isfinite(x) for x in out):
        raise ValueError("values must be non-empty finite numbers")
    return out


def mean(values):
    return statistics.fmean(_nums(values))


def median(values):
    return statistics.median(_nums(values))


def variance(values, sample=True):
    x = _nums(values)
    if sample and len(x) < 2:
        raise ValueError("sample variance needs at least 2 values")
    return statistics.variance(x) if sample else statistics.pvariance(x)


def stddev(values, sample=True):
    return math.sqrt(variance(values, sample))


def covariance(x, y):
    a, b = _nums(x), _nums(y)
    if len(a) != len(b) or len(a) < 2:
        raise ValueError("equal arrays with >=2 values required")
    ma, mb = mean(a), mean(b)
    return sum((u-ma)*(v-mb) for u, v in zip(a, b))/(len(a)-1)


def correlation(x, y):
    sx, sy = stddev(x), stddev(y)
    if sx == 0 or sy == 0:
        return None
    return covariance(x, y)/(sx*sy)


def z_scores(values):
    x = _nums(values)
    s = stddev(x)
    return [0.0 if s == 0 else (v-mean(x))/s for v in x]


def percentile(values, p):
    x = sorted(_nums(values))
    if not 0 <= p <= 100:
        raise ValueError("p must be 0..100")
    k = (len(x)-1)*p/100
    lo = int(k)
    hi = min(lo+1, len(x)-1)
    return x[lo]+(x[hi]-x[lo])*(k-lo)


def rolling_mean(values, window):
    x = _nums(values)
    if not 1 <= window <= len(x):
        raise ValueError("invalid window")
    return [mean(x[i-window+1:i+1]) for i in range(window-1, len(x))]


def rolling_volatility(values, window):
    x = _nums(values)
    if not 2 <= window <= len(x):
        raise ValueError("window must be >=2")
    return [stddev(x[i-window+1:i+1]) for i in range(window-1, len(x))]


def returns(prices, log=False):
    x = _nums(prices)
    if len(x) < 2 or any(v <= 0 for v in x):
        raise ValueError("positive prices and >=2 points required")
    return [math.log(b/a) if log else b/a-1 for a, b in zip(x, x[1:])]


def cumulative_returns(simple_returns):
    r = _nums(simple_returns)
    wealth = 1.0
    out = []
    for v in r:
        if v < -1:
            raise ValueError("simple return cannot be below -100%")
        wealth *= 1+v
        out.append(wealth-1)
    return out


def max_drawdown(equity_curve):
    x = _nums(equity_curve)
    peak = x[0]
    worst = 0.0
    for v in x:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v/peak-1)
    return worst


def sharpe_ratio(returns_series, risk_free_per_period=0.0):
    r = _nums(returns_series)
    excess = [v-risk_free_per_period for v in r]
    s = stddev(excess)
    return None if s == 0 else mean(excess)/s*math.sqrt(len(r))


def sortino_ratio(returns_series, target=0.0):
    r = _nums(returns_series)
    downside = [min(v-target, 0.0)**2 for v in r]
    dd = math.sqrt(sum(downside)/len(downside))
    return None if dd == 0 else (mean(r)-target)/dd*math.sqrt(len(r))


def beta(asset_returns, benchmark_returns):
    v = covariance(asset_returns, benchmark_returns)
    b = variance(benchmark_returns)
    return None if b == 0 else v/b


def alpha(asset_returns, benchmark_returns, risk_free=0.0):
    b = beta(asset_returns, benchmark_returns)
    return None if b is None else mean(asset_returns)-(risk_free+b*(mean(benchmark_returns)-risk_free))


def linear_regression(x, y):
    a, b = _nums(x), _nums(y)
    if len(a) != len(b) or len(a) < 2:
        raise ValueError("equal arrays with >=2 values required")
    vx = variance(a)
    slope = 0.0 if vx == 0 else covariance(a, b)/vx
    intercept = mean(b)-slope*mean(a)
    fitted = [intercept+slope*t for t in a]
    ss_res = sum((u-v)**2 for u, v in zip(b, fitted))
    ss_tot = sum((v-mean(b))**2 for v in b)
    return {
        "slope": slope,
        "intercept": intercept,
        "r_squared": None if ss_tot == 0 else 1-ss_res/ss_tot,
        "fitted": fitted
    }


def moving_average_forecast(values, window):
    return rolling_mean(values, window)[-1]


def exponential_smoothing(values, alpha_value):
    x = _nums(values)
    if not 0 < alpha_value <= 1:
        raise ValueError("alpha must be in (0,1]")
    level = x[0]
    for v in x[1:]:
        level = alpha_value*v+(1-alpha_value)*level
    return level


def time_split(data, test_fraction=0.2):
    if not 0 < test_fraction < 1 or len(data) < 3:
        raise ValueError("need >=3 rows and fraction in (0,1)")
    cut = max(1, min(len(data)-1, int(len(data)*(1-test_fraction))))
    return data[:cut], data[cut:]


def mae(actual, predicted):
    a, b = _nums(actual), _nums(predicted)
    if len(a) != len(b):
        raise ValueError("length mismatch")
    return mean([abs(x-y) for x, y in zip(a, b)])


def rmse(actual, predicted):
    a, b = _nums(actual), _nums(predicted)
    if len(a) != len(b):
        raise ValueError("length mismatch")
    return math.sqrt(mean([(x-y)**2 for x, y in zip(a, b)]))


def confusion_matrix(actual, predicted, labels=None):
    if len(actual) != len(predicted) or not actual:
        raise ValueError("non-empty equal arrays required")
    labs = list(labels) if labels is not None else sorted(set(actual)|set(predicted), key=str)
    return {
        str(a): {
            str(p): sum(1 for x, y in zip(actual, predicted) if x == a and y == p)
            for p in labs
        }
        for a in labs
    }


def classification_metrics(actual, predicted, positive=1):
    if len(actual) != len(predicted) or not actual:
        raise ValueError("non-empty equal arrays required")
    tp = sum(a == positive and p == positive for a, p in zip(actual, predicted))
    fp = sum(a != positive and p == positive for a, p in zip(actual, predicted))
    fn = sum(a == positive and p != positive for a, p in zip(actual, predicted))
    tn = len(actual)-tp-fp-fn
    precision = tp/(tp+fp) if tp+fp else 0.0
    recall = tp/(tp+fn) if tp+fn else 0.0
    return {
        "accuracy": sum(a == p for a, p in zip(actual, predicted))/len(actual),
        "precision": precision,
        "recall": recall,
        "f1": 0.0 if precision+recall == 0 else 2*precision*recall/(precision+recall),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn
    }


def kmeans_1d(values, k=2, iterations=100):
    x = _nums(values)
    if not 1 <= k <= len(x):
        raise ValueError("k must be 1..n")
    centers = [percentile(x, 100*i/(k-1)) if k > 1 else mean(x) for i in range(k)]
    labels = []
    for _ in range(iterations):
        labels = [min(range(k), key=lambda j: abs(v-centers[j])) for v in x]
        new = [
            mean([v for v, l in zip(x, labels) if l == j]) if j in labels else centers[j]
            for j in range(k)
        ]
        if all(abs(a-b) < 1e-12 for a, b in zip(centers, new)):
            break
        centers = new
    return {"centers": centers, "labels": labels}


def detect_outliers_zscore(values, threshold=3.0):
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    return [i for i, z in enumerate(z_scores(values)) if abs(z) >= threshold]


def monte_carlo_terminal_values(initial_value, returns_history, simulations=1000, horizon=20, seed=7):
    import random
    r = _nums(returns_history)
    if initial_value <= 0 or simulations < 1 or horizon < 1:
        raise ValueError("invalid simulation parameters")
    rng = random.Random(seed)
    out = []
    for _ in range(simulations):
        value = float(initial_value)
        for _ in range(horizon):
            value *= 1+rng.choice(r)
        out.append(value)
    return out


def seasonal_average(values, period):
    x = _nums(values)
    if period < 1 or len(x) < period:
        raise ValueError("invalid period")
    groups = [[] for _ in range(period)]
    for i, v in enumerate(x):
        groups[i % period].append(v)
    return [mean(g) for g in groups]


def naive_bayes_text_fit(texts, labels):
    if len(texts) != len(labels) or not texts:
        raise ValueError("texts and labels must be non-empty and equal")
    docs = {}
    totals = Counter()
    vocab = set()
    for text, label in zip(texts, labels):
        words = re.findall(r"[\w\u0600-\u06FF]+", str(text).lower())
        totals[label] += 1
        docs.setdefault(label, Counter()).update(words)
        vocab.update(words)
    return {
        "docs": {str(k): dict(v) for k, v in docs.items()},
        "totals": dict(totals),
        "vocab": sorted(vocab),
        "classes": [str(k) for k in totals]
    }


def naive_bayes_text_predict(model, text):
    words = re.findall(r"[\w\u0600-\u06FF]+", str(text).lower())
    vocab = model["vocab"]
    scores = {}
    for label in model["classes"]:
        counts = model["docs"].get(label, {})
        total = sum(counts.values())
        prior = model["totals"][label]/sum(model["totals"].values())
        score = math.log(prior)
        for word in words:
            score += math.log((counts.get(word, 0)+1)/(total+len(vocab)+1))
        scores[label] = score
    return max(scores, key=scores.get) if scores else None


def sentiment_score(text, positive_words=None, negative_words=None):
    pos = set(positive_words or [
        "good", "positive", "growth", "profit", "strong",
        "بهبود", "مثبت", "رشد", "سود", "قوی"
    ])
    neg = set(negative_words or [
        "bad", "negative", "loss", "risk", "decline",
        "ضعیف", "منفی", "زیان", "ریسک", "کاهش"
    ])
    tokens = re.findall(r"[\w\u0600-\u06FF]+", str(text).lower())
    p = sum(t in pos for t in tokens)
    n = sum(t in neg for t in tokens)
    return {
        "score": 0.0 if p+n == 0 else (p-n)/(p+n),
        "positive_hits": p,
        "negative_hits": n,
        "token_count": len(tokens),
        "method": "transparent_lexicon_baseline"
    }


def sentiment_batch(texts):
    return [sentiment_score(t) for t in texts]


def sentiment_trend(scores):
    x = _nums(scores)
    return {
        "mean": mean(x),
        "latest": x[-1],
        "change": x[-1]-x[0],
        "observations": len(x)
    }


def keyword_counts(texts, keywords):
    joined = " ".join(str(t).lower() for t in texts)
    return {
        str(k): len(re.findall(re.escape(str(k).lower()), joined))
        for k in keywords
    }


def classify_news_rule_based(text):
    t = str(text).lower()
    groups = {
        "financial_report": ["financial statement", "eps", "revenue", "گزارش مالی", "سود هر سهم"],
        "capital_action": ["capital increase", "dividend", "افزایش سرمایه", "تقسیم سود"],
        "management": ["ceo", "board", "مدیرعامل", "هیئت مدیره"],
        "contract": ["contract", "tender", "قرارداد", "مناقصه"]
    }
    hits = [name for name, terms in groups.items() if any(term in t for term in terms)]
    return {"categories": hits or ["unclassified"], "method": "keyword_rules"}


def rolling_correlation(x, y, window):
    a, b = _nums(x), _nums(y)
    if len(a) != len(b) or not 2 <= window <= len(a):
        raise ValueError("invalid arrays/window")
    return [
        correlation(a[i-window+1:i+1], b[i-window+1:i+1])
        for i in range(window-1, len(a))
    ]


def cointegration_spread_proxy(x, y):
    reg = linear_regression(y, x)
    spread = [
        a-(reg["intercept"]+reg["slope"]*b)
        for a, b in zip(_nums(x), _nums(y))
    ]
    return {
        "hedge_ratio": reg["slope"],
        "intercept": reg["intercept"],
        "spread": spread,
        "warning": "OLS spread proxy only; no cointegration test performed"
    }


def regime_by_volatility(values, window=5):
    vols = rolling_volatility(values, window)
    cutoff = median(vols)
    return {
        "volatility": vols,
        "labels": ["high_volatility" if v > cutoff else "low_volatility" for v in vols],
        "threshold": cutoff
    }


def bootstrap_mean(values, resamples=500, seed=11):
    import random
    x = _nums(values)
    if resamples < 1:
        raise ValueError("resamples must be positive")
    rng = random.Random(seed)
    draws = [mean([rng.choice(x) for _ in x]) for _ in range(resamples)]
    return {
        "estimate": mean(x),
        "ci_2_5": percentile(draws, 2.5),
        "ci_97_5": percentile(draws, 97.5),
        "resamples": resamples
    }


def event_study_returns(asset_returns, event_indices, window=1):
    r = _nums(asset_returns)
    if window < 0:
        raise ValueError("window must be non-negative")
    result = []
    for idx in event_indices:
        if not 0 <= idx < len(r):
            raise ValueError("event index out of range")
        lo = max(0, idx-window)
        hi = min(len(r), idx+window+1)
        result.append({
            "event_index": idx,
            "window_return": sum(r[lo:hi]),
            "observations": hi-lo
        })
    return result

# BEHZAD_PHASE_07_08_QUANT_AI_EXTENSIONS

def downside_deviation(values, target=0.0):
    x = _nums(values)
    target = float(target)
    if not math.isfinite(target):
        raise ValueError("target must be finite")
    squares = [min(v - target, 0.0) ** 2 for v in x]
    return math.sqrt(sum(squares) / len(squares))


def historical_var(returns_series, confidence=0.95):
    x = _nums(returns_series)
    confidence = float(confidence)
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    return -percentile(x, (1 - confidence) * 100)


def historical_expected_shortfall(returns_series, confidence=0.95):
    x = _nums(returns_series)
    confidence = float(confidence)
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    cutoff = percentile(x, (1 - confidence) * 100)
    tail = [v for v in x if v <= cutoff]
    return None if not tail else -mean(tail)


def calmar_ratio(returns_series):
    r = _nums(returns_series)
    if any(v < -1 for v in r):
        raise ValueError("returns cannot be below -100%")
    wealth = 1.0
    curve = []
    for value in r:
        wealth *= 1 + value
        curve.append(wealth)
    drawdown = abs(max_drawdown(curve))
    total_return = wealth - 1
    return None if drawdown == 0 else total_return / drawdown


def tracking_error(asset_returns, benchmark_returns, annualization=1):
    a, b = _nums(asset_returns), _nums(benchmark_returns)
    annualization = float(annualization)
    if len(a) != len(b) or len(a) < 2:
        raise ValueError("equal return arrays with >=2 observations required")
    if not math.isfinite(annualization) or annualization <= 0:
        raise ValueError("annualization must be positive")
    active = [x - y for x, y in zip(a, b)]
    return stddev(active) * math.sqrt(annualization)


def information_ratio(asset_returns, benchmark_returns, annualization=1):
    a, b = _nums(asset_returns), _nums(benchmark_returns)
    if len(a) != len(b) or len(a) < 2:
        raise ValueError("equal return arrays with >=2 observations required")
    active = [x - y for x, y in zip(a, b)]
    risk = tracking_error(a, b, annualization)
    return None if risk == 0 else mean(active) * float(annualization) / risk


def rolling_beta(asset_returns, benchmark_returns, window):
    a, b = _nums(asset_returns), _nums(benchmark_returns)
    if len(a) != len(b) or not 2 <= window <= len(a):
        raise ValueError("invalid arrays or window")
    result = []
    for end in range(window, len(a) + 1):
        result.append(beta(a[end-window:end], b[end-window:end]))
    return result


def lag_autocorrelation(values, lag=1):
    x = _nums(values)
    if not isinstance(lag, int) or lag < 1 or lag >= len(x):
        raise ValueError("lag must be between 1 and n-1")
    return correlation(x[lag:], x[:-lag])


def walk_forward_splits(length, initial_train, test_size, step=None):
    if not all(isinstance(v, int) for v in (length, initial_train, test_size)):
        raise ValueError("split sizes must be integers")
    step = test_size if step is None else step
    if not isinstance(step, int) or min(length, initial_train, test_size, step) < 1:
        raise ValueError("split sizes must be positive")
    if initial_train + test_size > length:
        raise ValueError("not enough observations for a test fold")

    folds = []
    train_end = initial_train
    while train_end + test_size <= length:
        folds.append({
            "train_indices": list(range(0, train_end)),
            "test_indices": list(range(train_end, train_end + test_size)),
        })
        train_end += step
    return folds


def standardize_features(rows, means=None, scales=None):
    if not rows or not isinstance(rows, (list, tuple)):
        raise ValueError("non-empty feature matrix required")

    matrix = []
    width = None
    for row in rows:
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError("each feature row must be non-empty")
        values = _nums(row)
        if width is None:
            width = len(values)
        if len(values) != width:
            raise ValueError("feature matrix must be rectangular")
        matrix.append(values)

    fitted_on_supplied_rows = means is None and scales is None
    if (means is None) != (scales is None):
        raise ValueError("means and scales must be supplied together")

    if means is None:
        means = [mean([row[j] for row in matrix]) for j in range(width)]
        scales = [
            stddev([row[j] for row in matrix], sample=False)
            for j in range(width)
        ]
    else:
        means = _nums(means)
        scales = _nums(scales)

    if len(means) != width or len(scales) != width:
        raise ValueError("means/scales width mismatch")
    if any(v < 0 for v in scales):
        raise ValueError("scales cannot be negative")

    transformed = [
        [
            0.0 if scales[j] == 0 else (row[j] - means[j]) / scales[j]
            for j in range(width)
        ]
        for row in matrix
    ]
    return {
        "values": transformed,
        "means": means,
        "scales": scales,
        "feature_count": width,
        "fit_on_supplied_rows": fitted_on_supplied_rows,
    }


def regression_evaluation(actual, predicted):
    a, p = _nums(actual), _nums(predicted)
    if len(a) != len(p):
        raise ValueError("actual/predicted length mismatch")
    return {
        "mae": mae(a, p),
        "rmse": rmse(a, p),
        "observations": len(a),
        "out_of_sample_verified": False,
    }


def model_validation_summary(
    model_name, train_count, test_count, metrics,
    feature_count=None, validation_method="time_ordered_split"
):
    if not model_name:
        raise ValueError("model_name is required")
    if not isinstance(train_count, int) or not isinstance(test_count, int):
        raise ValueError("sample counts must be integers")
    if train_count < 1 or test_count < 1:
        raise ValueError("train and test counts must be positive")
    if not isinstance(metrics, dict):
        raise ValueError("metrics must be a dictionary")

    return {
        "stage": "08",
        "model_name": str(model_name),
        "train_count": train_count,
        "test_count": test_count,
        "feature_count": feature_count,
        "validation_method": str(validation_method),
        "metrics": metrics,
        "trained_model_claimed": False,
        "data_leakage_review_required": True,
    }
