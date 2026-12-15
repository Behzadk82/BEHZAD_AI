CREATE TABLE IF NOT EXISTS market_intelligence_artifacts (
    artifact_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL CHECK (
        domain IN ('microstructure','industry','event')
    ),
    subject_key TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(domain,subject_key,artifact_type,data_hash)
);

CREATE INDEX IF NOT EXISTS idx_mi_domain_subject
ON market_intelligence_artifacts(domain,subject_key);

CREATE INDEX IF NOT EXISTS idx_mi_created
ON market_intelligence_artifacts(created_at);
