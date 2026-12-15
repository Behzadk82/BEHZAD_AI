-- Phase 03: additive price-action analysis storage; same central database.
CREATE TABLE IF NOT EXISTS technical_analysis_runs (
    analysis_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    analysis_type TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    UNIQUE(instrument_id, timeframe, analysis_type, data_hash)
);
CREATE INDEX IF NOT EXISTS idx_technical_analysis_lookup
ON technical_analysis_runs(instrument_id, timeframe, created_at);
