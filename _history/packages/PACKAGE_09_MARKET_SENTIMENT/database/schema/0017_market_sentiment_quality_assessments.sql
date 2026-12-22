CREATE TABLE IF NOT EXISTS market_sentiment_quality_assessments (
    assessment_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES market_sentiment_sources(source_id),
    observation_type TEXT NOT NULL CHECK(observation_type IN ('survey','fund_flow','positioning','earnings_call')),
    assessed_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('READY_FOR_SOURCE_VALIDATION','AWAITING_METHODOLOGY','REJECTED','UNSUPPORTED_TYPE')),
    accepted INTEGER NOT NULL CHECK(accepted IN (0,1)),
    missing_fields_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    payload_hash TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ms_quality_source_time
ON market_sentiment_quality_assessments(source_id, assessed_at DESC);
CREATE INDEX IF NOT EXISTS idx_ms_quality_status_time
ON market_sentiment_quality_assessments(status, assessed_at DESC);
