CREATE TABLE IF NOT EXISTS risk_assessments(assessment_id TEXT PRIMARY KEY,subject_id TEXT NOT NULL,risk_type TEXT NOT NULL,as_of TEXT NOT NULL,inputs_json TEXT NOT NULL,result_json TEXT NOT NULL,evidence_refs_json TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_risk_assessments_subject_time ON risk_assessments(subject_id,as_of);
