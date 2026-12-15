CREATE TABLE IF NOT EXISTS analyst_competency_evidence (
 evidence_id TEXT PRIMARY KEY, competency_ref TEXT NOT NULL, competency_name TEXT NOT NULL,
 assessment_type TEXT NOT NULL CHECK(assessment_type IN ('KNOWLEDGE','VERIFIED_COMPETENCY')),
 score REAL NOT NULL CHECK(score>=0 AND score<=1), confidence REAL CHECK(confidence IS NULL OR (confidence>=0 AND confidence<=1)),
 evidence_text TEXT NOT NULL, source_id TEXT NOT NULL, assessed_at TEXT NOT NULL,
 assessor TEXT NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_competency_ref_date ON analyst_competency_evidence(competency_ref,assessed_at);
