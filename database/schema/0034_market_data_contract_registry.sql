-- Additive source-neutral market-data contract storage.
-- Applied only through the numbered migration runner after backup and approval.
CREATE TABLE IF NOT EXISTS market_data_source_registry (
    source_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_type TEXT,
    endpoint TEXT,
    declared_timezone TEXT,
    declared_price_unit TEXT,
    declared_volume_unit TEXT,
    is_active INTEGER CHECK(is_active IN (0,1) OR is_active IS NULL),
    metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS market_data_contract_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_hash TEXT NOT NULL UNIQUE,
    source_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    interval_code TEXT,
    open_value REAL,
    high_value REAL,
    low_value REAL,
    close_value REAL,
    volume_value REAL,
    value_value REAL,
    price_unit TEXT,
    volume_unit TEXT,
    adjustment_status TEXT,
    currency TEXT,
    raw_payload TEXT NOT NULL,
    normalized_payload TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    quality_issues TEXT NOT NULL,
    received_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_md_contract_instrument_time
ON market_data_contract_records(instrument_id, observed_at);
CREATE INDEX IF NOT EXISTS idx_md_contract_source_time
ON market_data_contract_records(source_id, observed_at);

CREATE TABLE IF NOT EXISTS market_data_contract_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    source_id TEXT,
    instrument_id TEXT,
    record_hash TEXT,
    status TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
