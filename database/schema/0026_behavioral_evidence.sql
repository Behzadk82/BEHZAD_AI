CREATE TABLE IF NOT EXISTS behavioral_evidence (
 evidence_id TEXT PRIMARY KEY, reference_id TEXT NOT NULL, bias_key TEXT NOT NULL,
 score REAL CHECK(score IS NULL OR (score>=0 AND score<=1)), evidence_text TEXT NOT NULL,
 source_id TEXT NOT NULL, observed_at TEXT NOT NULL, confidence REAL CHECK(confidence IS NULL OR (confidence>=0 AND confidence<=1)),
 metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL,
 CHECK(length(trim(evidence_text))>0), CHECK(length(trim(source_id))>0)
);
CREATE INDEX IF NOT EXISTS idx_behavioral_evidence_ref_time ON behavioral_evidence(reference_id,observed_at);
