CREATE TABLE IF NOT EXISTS market_sentiment_llm_runs (
    run_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_hash TEXT NOT NULL,
    sentiment_label TEXT NOT NULL CHECK (sentiment_label IN ('positive','negative','neutral','mixed')),
    confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    data_processing_approved INTEGER NOT NULL CHECK (data_processing_approved = 1)
);
CREATE INDEX IF NOT EXISTS idx_market_sentiment_llm_runs_created
ON market_sentiment_llm_runs(created_at);
