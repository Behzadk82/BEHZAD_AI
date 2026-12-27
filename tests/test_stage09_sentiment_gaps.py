"""Stage 09 sentiment/NLP gaps: text normalization, source adapters, governance
records, payload helpers and the quantitative sentiment statistics layer.

Targets that had no test reference: `normalize_text`, `tokens`, `fetch_url`,
`fetch_rss`, `fetch_json_feed`, `read_structured_file`, `locals_payload`,
`SourceAssessment`, and the statistics helpers `variance`, `stddev`, `z_scores`,
`percentile`, `rolling_mean`, `rolling_volatility`, `cumulative_returns`,
`sortino_ratio`, `exponential_smoothing`, `confusion_matrix`, `sentiment_batch`,
`sentiment_trend`, `keyword_counts`, `regime_by_volatility`,
`downside_deviation`, `calmar_ratio`, `information_ratio`,
`lag_autocorrelation`, `regression_evaluation`, `model_validation_summary`.

All network access is simulated: no test opens a socket or reads a live feed.
"""

from __future__ import annotations

import json
import math
import urllib.error

import pytest

from src.market_sentiment import connectors
from src.market_sentiment.engine import normalize_text, tokens
from src.market_sentiment.service import locals_payload
from src.market_sentiment.source_governance import SOURCE_REGISTER, SourceAssessment
from src.quant_ai_sentiment.engine import (
    calmar_ratio,
    confusion_matrix,
    cumulative_returns,
    downside_deviation,
    exponential_smoothing,
    information_ratio,
    keyword_counts,
    lag_autocorrelation,
    model_validation_summary,
    percentile,
    regime_by_volatility,
    regression_evaluation,
    rolling_mean,
    rolling_volatility,
    sentiment_batch,
    sentiment_trend,
    sortino_ratio,
    stddev,
    variance,
    z_scores,
)


# --- text normalization -------------------------------------------------------


def test_normalize_text_folds_arabic_letters_and_whitespace():
    assert normalize_text("  رشد   سود  ") == "رشد سود"
    assert normalize_text("علي كريمي") == "علی کریمی"
    assert normalize_text(None) == ""
    assert normalize_text("ＡＢＣ") == "abc"


def test_tokens_splits_on_unicode_words():
    assert tokens("سود شرکت 12% رشد کرد") == ["سود", "شرکت", "12", "رشد", "کرد"]
    assert tokens("") == []


# --- source adapters ----------------------------------------------------------


def test_fetch_url_rejects_non_http_schemes():
    for url in ("file:///etc/passwd", "ftp://example.com/x", "example.com"):
        with pytest.raises(ValueError):
            connectors.fetch_url(url)


def test_fetch_url_maps_network_failures_to_source_error(monkeypatch):
    def boom(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(connectors.urllib.request, "urlopen", boom)

    with pytest.raises(connectors.SourceError, match="source fetch failed"):
        connectors.fetch_url("https://example.com/feed")


def test_fetch_url_enforces_the_response_size_limit(monkeypatch):
    class Oversized:
        headers = {"Content-Type": "application/json"}

        def read(self, amount=-1):
            return b"x" * (amount if amount and amount > 0 else 10)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(connectors.urllib.request, "urlopen", lambda *a, **k: Oversized())

    with pytest.raises(connectors.SourceError, match="size limit exceeded"):
        connectors.fetch_url("https://example.com/feed", max_bytes=5)


def test_fetch_url_returns_body_and_content_type(monkeypatch):
    class Small:
        headers = {"Content-Type": "text/csv"}

        def read(self, amount=-1):
            return b"a,b\n1,2\n"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(connectors.urllib.request, "urlopen", lambda *a, **k: Small())

    body, content_type = connectors.fetch_url("https://example.com/data.csv")

    assert body.startswith(b"a,b")
    assert content_type == "text/csv"


RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Company profit grows</title><description>Profit rose 12%</description>
<link>https://example.com/a</link><guid>id-1</guid><pubDate>2026-12-01T00:00:00Z</pubDate></item>
</channel></rss>"""


def test_parse_rss_atom_extracts_items_and_skips_empty_ones():
    rows = connectors.parse_rss_atom(RSS, "sample_feed")

    assert len(rows) == 1
    assert rows[0]["source_id"] == "sample_feed"
    assert rows[0]["source_type"] == "news"
    assert rows[0]["title"] == "Company profit grows"
    assert rows[0]["external_id"] == "id-1"
    assert rows[0]["collected_at"]


def test_parse_rss_atom_rejects_invalid_xml():
    with pytest.raises(connectors.SourceError, match="invalid RSS/Atom XML"):
        connectors.parse_rss_atom(b"<not-xml", "sample_feed")


def test_fetch_rss_delegates_to_the_parser(monkeypatch):
    monkeypatch.setattr(connectors, "fetch_url", lambda url, **kw: (RSS, "application/rss+xml"))

    rows = connectors.fetch_rss("https://example.com/rss", "sample_feed")

    assert rows[0]["url"] == "https://example.com/a"


def test_fetch_json_feed_requires_the_declared_credential(monkeypatch):
    monkeypatch.delenv("STAGE09_TEST_TOKEN", raising=False)

    with pytest.raises(connectors.SourceError, match="credential environment variable missing"):
        connectors.fetch_json_feed("https://example.com/api", "s", token_env="STAGE09_TEST_TOKEN")


def test_fetch_json_feed_normalizes_items_and_rejects_non_lists(monkeypatch):
    payload = {"items": [{"id": "x1", "text": "hello", "published_at": "2026-12-01"}]}
    monkeypatch.setenv("STAGE09_TEST_TOKEN", "secret")
    monkeypatch.setattr(
        connectors, "fetch_url", lambda url, headers, timeout: (json.dumps(payload).encode(), "application/json")
    )

    rows = connectors.fetch_json_feed("https://example.com/api", "s", token_env="STAGE09_TEST_TOKEN")

    assert rows[0]["body"] == "hello"
    assert rows[0]["external_id"] == "x1"
    assert rows[0]["raw"] == payload["items"][0]

    monkeypatch.setattr(connectors, "fetch_url", lambda url, headers, timeout: (b'{"items": 5}', "application/json"))
    with pytest.raises(connectors.SourceError, match="must be a list"):
        connectors.fetch_json_feed("https://example.com/api", "s")


def test_read_structured_file_reads_csv_and_json(tmp_path):
    csv_path = tmp_path / "rows.csv"
    csv_path.write_text("title,body,url\nA," + "B" * 5 + ",https://e/1\n", encoding="utf-8")
    json_path = tmp_path / "rows.json"
    json_path.write_text(json.dumps([{"title": "T", "text": "body", "id": 7}]), encoding="utf-8")
    bad_path = tmp_path / "rows.txt"
    bad_path.write_text("nope", encoding="utf-8")

    csv_rows = connectors.read_structured_file(csv_path, "local_csv", "news")
    json_rows = connectors.read_structured_file(json_path, "local_json", "social")

    assert csv_rows[0]["title"] == "A"
    assert csv_rows[0]["url"] == "https://e/1"
    assert csv_rows[0]["source_type"] == "news"
    assert json_rows[0]["body"] == "body"
    assert json_rows[0]["external_id"] == 7
    with pytest.raises(ValueError, match="CSV/JSON only"):
        connectors.read_structured_file(bad_path, "local", "news")


def test_locals_payload_returns_its_keywords_unchanged():
    assert locals_payload(a=1, b="two") == {"a": 1, "b": "two"}
    assert locals_payload() == {}


def test_source_assessment_is_immutable_and_serializable():
    assessment = SourceAssessment("demo", 96, "CONDITIONAL", "documented_api", None)

    assert assessment.required_credentials == ()
    assert assessment.notes == ""
    with pytest.raises(Exception):
        assessment.status = "READY"
    assert all(entry.capability_id for entry in SOURCE_REGISTER)
    statuses = {entry.status for entry in SOURCE_REGISTER}
    assert statuses
    assert all(status == status.upper() and status for status in statuses)
    assert "READY" not in statuses
    assert "CONDITIONAL" in statuses


# --- statistics used by the sentiment models ----------------------------------


def test_variance_and_stddev_sample_versus_population():
    values = [1.0, 2.0, 3.0, 4.0]

    assert variance(values) == pytest.approx(5 / 3)
    assert variance(values, sample=False) == pytest.approx(1.25)
    assert stddev(values, sample=False) == pytest.approx(math.sqrt(1.25))
    with pytest.raises(ValueError, match="at least 2 values"):
        variance([1.0])


def test_z_scores_are_standardized_and_zero_for_constant_series():
    scores = z_scores([1.0, 2.0, 3.0])

    assert sum(scores) == pytest.approx(0.0)
    assert scores[1] == pytest.approx(0.0)
    assert z_scores([5.0, 5.0, 5.0]) == [0.0, 0.0, 0.0]


def test_percentile_interpolates_and_validates_bounds():
    values = [1.0, 2.0, 3.0, 4.0]

    assert percentile(values, 0) == pytest.approx(1.0)
    assert percentile(values, 50) == pytest.approx(2.5)
    assert percentile(values, 100) == pytest.approx(4.0)
    with pytest.raises(ValueError, match="p must be 0..100"):
        percentile(values, 101)


def test_rolling_mean_and_volatility_respect_the_window():
    values = [1.0, 2.0, 3.0, 4.0]

    assert rolling_mean(values, 2) == [pytest.approx(1.5), pytest.approx(2.5), pytest.approx(3.5)]
    assert rolling_volatility(values, 2) == [
        pytest.approx(stddev([1.0, 2.0])),
        pytest.approx(stddev([2.0, 3.0])),
        pytest.approx(stddev([3.0, 4.0])),
    ]
    with pytest.raises(ValueError, match="invalid window"):
        rolling_mean(values, 0)
    with pytest.raises(ValueError, match="window must be >=2"):
        rolling_volatility(values, 1)


def test_cumulative_returns_compounds_and_rejects_impossible_returns():
    assert cumulative_returns([0.1, -0.1]) == [pytest.approx(0.1), pytest.approx(-0.01)]
    with pytest.raises(ValueError, match="below -100%"):
        cumulative_returns([-1.5])


def test_sortino_ratio_uses_downside_deviation_only():
    assert sortino_ratio([0.01, 0.02, 0.03]) is None
    ratio = sortino_ratio([0.02, -0.01, 0.03])

    assert ratio == pytest.approx(
        (0.04 / 3) / math.sqrt((0.0 ** 2 + 0.01 ** 2 + 0.0 ** 2) / 3) * math.sqrt(3)
    )


def test_exponential_smoothing_matches_the_recursive_definition():
    assert exponential_smoothing([10.0], 0.5) == pytest.approx(10.0)
    assert exponential_smoothing([10.0, 20.0], 0.5) == pytest.approx(15.0)
    assert exponential_smoothing([10.0, 20.0], 1.0) == pytest.approx(20.0)
    with pytest.raises(ValueError, match="alpha must be in"):
        exponential_smoothing([1.0, 2.0], 0.0)


def test_confusion_matrix_counts_every_cell_and_validates_lengths():
    matrix = confusion_matrix(["a", "a", "b"], ["a", "b", "b"])

    assert matrix == {"a": {"a": 1, "b": 1}, "b": {"a": 0, "b": 1}}
    assert confusion_matrix(["x"], ["y"], labels=["x", "y"]) == {
        "x": {"x": 0, "y": 1},
        "y": {"x": 0, "y": 0},
    }
    with pytest.raises(ValueError, match="non-empty equal arrays"):
        confusion_matrix(["a"], [])


def test_sentiment_batch_and_trend_produce_auditable_aggregates():
    batch = sentiment_batch(["profit growth is strong", "loss and crisis"])

    assert len(batch) == 2
    assert batch[0]["score"] > 0
    assert batch[0]["positive_hits"] == 3
    assert batch[1]["score"] < 0
    assert batch[1]["negative_hits"] == 1
    assert batch[0]["method"] == "transparent_lexicon_baseline"

    trend = sentiment_trend([0.1, 0.3, 0.2])
    assert trend["mean"] == pytest.approx(0.2)
    assert trend["latest"] == pytest.approx(0.2)
    assert trend["change"] == pytest.approx(0.1)
    assert trend["observations"] == 3


def test_keyword_counts_are_case_insensitive_and_count_occurrences():
    counts = keyword_counts(["Profit grew", "profit up"], ["profit", "loss"])

    assert counts == {"profit": 2, "loss": 0}


def test_regime_by_volatility_labels_around_the_median():
    regimes = regime_by_volatility([1.0, 2.0, 1.5, 3.0, 1.2, 2.5, 1.1], window=3)

    assert len(regimes["labels"]) == len(regimes["volatility"])
    assert set(regimes["labels"]) <= {"high_volatility", "low_volatility"}
    assert regimes["threshold"] == pytest.approx(sorted(regimes["volatility"])[len(regimes["volatility"]) // 2])


def test_downside_deviation_ignores_upside_and_validates_target():
    assert downside_deviation([0.02, -0.01, 0.03]) == pytest.approx(math.sqrt((0.01 ** 2) / 3))
    assert downside_deviation([0.02, 0.03]) == pytest.approx(0.0)
    with pytest.raises(ValueError, match="finite"):
        downside_deviation([0.1], target=float("inf"))


def test_calmar_ratio_returns_none_without_drawdown():
    assert calmar_ratio([0.01, 0.02]) is None
    ratio = calmar_ratio([0.1, -0.1, 0.2])

    assert ratio is not None and ratio > 0
    with pytest.raises(ValueError, match="below -100%"):
        calmar_ratio([-1.2])


def test_information_ratio_uses_tracking_error():
    assert information_ratio([0.02, 0.03], [0.02, 0.03]) is None
    ratio = information_ratio([0.03, 0.01, 0.02], [0.01, 0.01, 0.01])

    assert ratio is not None
    with pytest.raises(ValueError, match="equal return arrays"):
        information_ratio([0.1], [0.1, 0.2])


def test_lag_autocorrelation_uses_shifted_series():
    series = [1.0, 2.0, 3.0, 4.0, 5.0]

    assert lag_autocorrelation(series, lag=1) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="lag must be between"):
        lag_autocorrelation(series, lag=5)
    with pytest.raises(ValueError, match="lag must be between"):
        lag_autocorrelation(series, lag=0)


def test_regression_evaluation_reports_errors_without_out_of_sample_claim():
    result = regression_evaluation([1.0, 2.0, 3.0], [1.0, 2.0, 5.0])

    assert result["mae"] == pytest.approx(2 / 3)
    assert result["rmse"] == pytest.approx(math.sqrt(4 / 3))
    assert result["observations"] == 3
    assert result["out_of_sample_verified"] is False
    with pytest.raises(ValueError, match="length mismatch"):
        regression_evaluation([1.0], [1.0, 2.0])


def test_model_validation_summary_requires_positive_counts_and_metrics():
    summary = model_validation_summary("baseline", 10, 4, {"mae": 0.5}, feature_count=3)

    assert summary["model_name"] == "baseline"
    assert summary["train_count"] == 10
    assert summary["test_count"] == 4
    with pytest.raises(ValueError, match="model_name is required"):
        model_validation_summary("", 1, 1, {})
    with pytest.raises(ValueError, match="must be integers"):
        model_validation_summary("m", 1.0, 1, {})
    with pytest.raises(ValueError, match="must be positive"):
        model_validation_summary("m", 0, 1, {})
    with pytest.raises(ValueError, match="must be a dictionary"):
        model_validation_summary("m", 1, 1, [])
