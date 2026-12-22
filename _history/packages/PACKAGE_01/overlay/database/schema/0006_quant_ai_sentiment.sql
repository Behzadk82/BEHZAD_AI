CREATE TABLE IF NOT EXISTS quant_ai_sentiment_artifacts (
    artifact_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL CHECK(domain IN ('quant','ai','sentiment')),
    subject_key TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(domain, subject_key, artifact_type, data_hash)
);
CREATE INDEX IF NOT EXISTS idx_qas_subject_created
ON quant_ai_sentiment_artifacts(domain, subject_key, created_at);
