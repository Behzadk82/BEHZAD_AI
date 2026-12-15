-- Additive combined Phase 04-06 artifact store in the existing central database.
CREATE TABLE IF NOT EXISTS financial_research_artifacts (
 artifact_id TEXT PRIMARY KEY,
 domain TEXT NOT NULL CHECK(domain IN ('fundamental','valuation','macro','industry')),
 subject_key TEXT NOT NULL,
 period TEXT NOT NULL DEFAULT '',
 data_hash TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 created_at TEXT NOT NULL,
 UNIQUE(domain,subject_key,period,data_hash)
);
CREATE INDEX IF NOT EXISTS idx_financial_artifacts_lookup ON financial_research_artifacts(domain,subject_key,created_at);
