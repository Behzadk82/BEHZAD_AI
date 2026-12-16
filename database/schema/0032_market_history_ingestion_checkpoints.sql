-- Durable per-instrument checkpoint for complete daily-history ingestion.
-- Existing partial history is not treated as proof of full-history completion.
CREATE TABLE IF NOT EXISTS market_history_ingestion_state (
 instrument_id TEXT NOT NULL,
 source_id TEXT NOT NULL,
 fetch_profile TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('in_progress','completed','partial','empty','failed')),
 attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
 records_received INTEGER NOT NULL DEFAULT 0 CHECK(records_received >= 0),
 records_inserted INTEGER NOT NULL DEFAULT 0 CHECK(records_inserted >= 0),
 records_duplicates INTEGER NOT NULL DEFAULT 0 CHECK(records_duplicates >= 0),
 records_rejected INTEGER NOT NULL DEFAULT 0 CHECK(records_rejected >= 0),
 source_date_min TEXT,
 source_date_max TEXT,
 started_at TEXT,
 last_attempt_at TEXT,
 completed_at TEXT,
 last_error TEXT,
 updated_at TEXT NOT NULL,
 PRIMARY KEY (instrument_id, source_id, fetch_profile),
 FOREIGN KEY (instrument_id) REFERENCES instruments(instrument_id),
 FOREIGN KEY (source_id) REFERENCES data_sources(source_id)
);
CREATE INDEX IF NOT EXISTS idx_market_history_ingestion_status
 ON market_history_ingestion_state(source_id, fetch_profile, status);
