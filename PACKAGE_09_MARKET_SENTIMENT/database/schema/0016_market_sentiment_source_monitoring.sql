CREATE TABLE IF NOT EXISTS market_sentiment_source_checks (
    check_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES market_sentiment_sources(source_id),
    checked_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('OK','HTTP_ERROR','NETWORK_ERROR','PARSE_ERROR','BLOCKED','NOT_CONFIGURED')),
    http_status INTEGER,
    latency_ms INTEGER,
    bytes_received INTEGER,
    records_seen INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    error_code TEXT,
    error_message TEXT,
    response_content_type TEXT,
    response_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_ms_source_checks_source_time
ON market_sentiment_source_checks(source_id, checked_at DESC);
CREATE INDEX IF NOT EXISTS idx_ms_source_checks_status_time
ON market_sentiment_source_checks(status, checked_at DESC);
