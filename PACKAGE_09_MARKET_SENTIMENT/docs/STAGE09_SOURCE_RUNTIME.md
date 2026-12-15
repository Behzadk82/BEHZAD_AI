# Stage 09 — source runtime and monitoring

This increment adds bounded checks for explicitly registered HTTPS sources. It does not discover providers, bypass authentication, scrape platforms, or establish reuse rights.

## Runtime contract
- Only HTTPS endpoints are accepted; response bodies are size-limited.
- News/social collection is attempted only for registered, enabled sources.
- News requires an explicit `terms_verified=True` assertion by the deployment operator.
- Social checks fail closed unless platform-specific rights checks pass. Telegram remains blocked without the scoped consent exception; Reddit/X require a rights review.
- Each attempt persists status, HTTP code, latency, byte count, record counts, response hash, and error code in `market_sentiment_source_checks`.
- JSON feeds must expose a top-level array or `items`, `data`, or `results` array. RSS/Atom uses the existing parser.
- This runtime does not automatically ingest surveys, fund flows, positioning or transcripts; those require typed source-specific adapters and validated methodology.

## Example
```python
from src.market_sentiment.service import MarketSentimentService
from src.market_sentiment.source_runtime import SourceRuntime

service = MarketSentimentService()
service.initialize()
runtime = SourceRuntime(service)
# Only after legal/terms review and source registration:
result = runtime.check(source_id, terms_verified=True)
print(result)
print(runtime.summary())
```

A successful HTTP check is technical connectivity evidence only. It is not source-rights approval, completeness, accuracy, or Stage 09 acceptance.


## R4 rights gate

A source cannot make a network request until a human-reviewed rights record exists in the central source row: HTTPS terms URL, substantive access basis, review timestamp and retention policy. The per-run `terms_verified=True` flag is an operator attestation in addition to that record, not a substitute for it. Social sources also pass the platform-specific rights gate. Coverage reports distinguish `AWAITING_RIGHTS_REVIEW` from `NOT_CHECKED` and technical failures.
