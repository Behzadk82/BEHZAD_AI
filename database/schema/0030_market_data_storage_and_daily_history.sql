-- DB-05: managed raw market-data storage and source-native daily bars.
-- Existing databases that already contain these ingestion tables are preserved.
CREATE TABLE IF NOT EXISTS market_data_source_status (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
    last_attempt_at TEXT,
    last_success_at TEXT,
    last_status TEXT,
    last_error TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS market_data_batches (
    batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    dataset_type TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    record_count INTEGER NOT NULL DEFAULT 0,
    inserted_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    rejected_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS market_data_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id TEXT,
    symbol TEXT NOT NULL,
    dataset_type TEXT NOT NULL,
    observation_time TEXT,
    received_at TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_record_id TEXT,
    raw_json TEXT NOT NULL,
    normalized_json TEXT NOT NULL,
    content_hash TEXT NOT NULL UNIQUE,
    quality_status TEXT NOT NULL,
    adjustment_status TEXT,
    unit_metadata_json TEXT NOT NULL DEFAULT '{}',
    batch_id INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS market_data_quality_issues (
    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER,
    batch_id INTEGER NOT NULL,
    instrument_id TEXT,
    issue_code TEXT NOT NULL,
    severity TEXT NOT NULL,
    field_name TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    detected_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_market_data_records_instrument_time
ON market_data_records(instrument_id, observation_time);
CREATE INDEX IF NOT EXISTS idx_market_data_records_dataset_source
ON market_data_records(dataset_type, source_id);
CREATE INDEX IF NOT EXISTS idx_market_data_batches_source_started
ON market_data_batches(source_id, started_at);
CREATE INDEX IF NOT EXISTS idx_market_data_quality_open
ON market_data_quality_issues(resolved_at, severity);

-- TSETMC daily dates are preserved in source-native form. No calendar or timezone
-- conversion is assumed until the source calendar is independently verified.
CREATE TABLE IF NOT EXISTS market_history_records (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_record_id TEXT,
    source_date_raw TEXT,
    source_calendar TEXT,
    open_price REAL,
    high_price REAL,
    low_price REAL,
    close_price REAL,
    previous_close REAL,
    volume REAL,
    value REAL,
    trade_count REAL,
    price_unit TEXT,
    volume_unit TEXT,
    currency TEXT,
    adjustment_status TEXT NOT NULL DEFAULT 'unknown',
    raw_json TEXT NOT NULL,
    normalized_json TEXT NOT NULL,
    content_hash TEXT NOT NULL UNIQUE,
    quality_status TEXT NOT NULL,
    batch_id INTEGER NOT NULL,
    fetched_at TEXT NOT NULL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    FOREIGN KEY(batch_id) REFERENCES market_data_batches(batch_id)
);

CREATE INDEX IF NOT EXISTS idx_market_history_instrument_date
ON market_history_records(instrument_id, source_date_raw);
CREATE INDEX IF NOT EXISTS idx_market_history_symbol_date
ON market_history_records(symbol, source_date_raw);
CREATE INDEX IF NOT EXISTS idx_market_history_source_date
ON market_history_records(source_id, source_date_raw);
