CREATE TABLE IF NOT EXISTS industry_company_observations (
    observation_id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL,
    entity_type TEXT NOT NULL CHECK(entity_type IN ('company','industry','peer')),
    period TEXT NOT NULL,
    source_id TEXT NOT NULL,
    unit TEXT NOT NULL,
    currency TEXT,
    frequency TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(entity_id, entity_type, period, source_id, payload_hash)
);
CREATE INDEX IF NOT EXISTS idx_industry_observations_entity_period
ON industry_company_observations(entity_id, period);
CREATE INDEX IF NOT EXISTS idx_industry_observations_source
ON industry_company_observations(source_id, created_at);

CREATE TABLE IF NOT EXISTS industry_analysis_runs (
    analysis_id TEXT PRIMARY KEY,
    subject_entity_id TEXT NOT NULL,
    analysis_type TEXT NOT NULL,
    as_of TEXT NOT NULL,
    input_observation_ids_json TEXT NOT NULL,
    parameters_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    result_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_industry_runs_subject_time
ON industry_analysis_runs(subject_entity_id, as_of);
