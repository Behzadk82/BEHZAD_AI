CREATE TABLE IF NOT EXISTS analytical_reports (
 report_id TEXT PRIMARY KEY, reference_id TEXT NOT NULL, title TEXT NOT NULL,
 report_version INTEGER NOT NULL CHECK(report_version>=1), report_json TEXT NOT NULL,
 provenance_json TEXT NOT NULL, validation_status TEXT NOT NULL,
 created_at TEXT NOT NULL, UNIQUE(reference_id,title,report_version)
);
CREATE TABLE IF NOT EXISTS report_schedules (
 schedule_id TEXT PRIMARY KEY, reference_id TEXT NOT NULL, cadence TEXT NOT NULL CHECK(cadence IN ('DAILY','WEEKLY','MONTHLY','QUARTERLY','YEARLY')),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)), timezone TEXT NOT NULL,
 next_run_at TEXT, last_run_at TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_report_schedule_due ON report_schedules(enabled,next_run_at);
