-- Stage 09 additive operational metadata and auditable LLM execution ledger.
ALTER TABLE market_sentiment_sources ADD COLUMN terms_url TEXT;
ALTER TABLE market_sentiment_sources ADD COLUMN access_basis TEXT;
ALTER TABLE market_sentiment_sources ADD COLUMN credential_env TEXT;
ALTER TABLE market_sentiment_sources ADD COLUMN retention_policy TEXT;
ALTER TABLE market_sentiment_sources ADD COLUMN last_rights_reviewed_at TEXT;
CREATE TABLE IF NOT EXISTS market_sentiment_llm_execution_runs (
 run_id TEXT PRIMARY KEY,
 provider TEXT NOT NULL,
 model TEXT NOT NULL,
 task TEXT NOT NULL,
 input_hash TEXT NOT NULL,
 output_hash TEXT,
 status TEXT NOT NULL CHECK(status IN ('SUCCEEDED','FAILED')),
 metadata_json TEXT NOT NULL DEFAULT '{}',
 error_code TEXT,
 started_at TEXT NOT NULL,
 finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_ms_llm_task_time ON market_sentiment_llm_execution_runs(task,started_at DESC);
CREATE INDEX IF NOT EXISTS idx_ms_llm_provider_model ON market_sentiment_llm_execution_runs(provider,model);
