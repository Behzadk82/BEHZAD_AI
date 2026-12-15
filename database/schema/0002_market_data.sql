-- Phase 01 ZIP 02: additive schema; same central database only.
CREATE TABLE IF NOT EXISTS data_sources (
    source_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    base_url TEXT NOT NULL,
    trust_level TEXT NOT NULL DEFAULT 'unverified',
    enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS instruments (
    instrument_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    isin TEXT,
    market TEXT,
    instrument_type TEXT,
    status TEXT NOT NULL DEFAULT 'unknown',
    active INTEGER,
    source_id TEXT NOT NULL,
    source_updated_at TEXT,
    fetched_at TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);
CREATE INDEX IF NOT EXISTS idx_instruments_symbol ON instruments(symbol);
CREATE INDEX IF NOT EXISTS idx_instruments_active ON instruments(active);
CREATE TABLE IF NOT EXISTS market_observations (
    observation_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    observation_type TEXT NOT NULL,
    observed_at TEXT,
    fetched_at TEXT NOT NULL,
    source_id TEXT NOT NULL,
    currency_unit TEXT,
    payload_json TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    UNIQUE(instrument_id, observation_type, source_id, payload_hash)
);
CREATE INDEX IF NOT EXISTS idx_observations_instrument_time ON market_observations(instrument_id, observed_at);
CREATE TABLE IF NOT EXISTS company_documents (
    document_id TEXT PRIMARY KEY,
    instrument_id TEXT,
    symbol TEXT,
    document_type TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    published_at TEXT,
    url TEXT,
    source_id TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    UNIQUE(source_id, content_hash)
);
CREATE INDEX IF NOT EXISTS idx_documents_symbol_date ON company_documents(symbol, published_at);
CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    task TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    records_seen INTEGER NOT NULL DEFAULT 0,
    records_saved INTEGER NOT NULL DEFAULT 0,
    duplicates INTEGER NOT NULL DEFAULT 0,
    errors_json TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);
CREATE TABLE IF NOT EXISTS data_quality_issues (
    issue_id TEXT PRIMARY KEY,
    source_id TEXT,
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    issue_code TEXT NOT NULL,
    severity TEXT NOT NULL,
    details_json TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);
CREATE INDEX IF NOT EXISTS idx_quality_unresolved ON data_quality_issues(resolved_at, severity);
CREATE TABLE IF NOT EXISTS source_checkpoints (
    source_id TEXT NOT NULL,
    task TEXT NOT NULL,
    checkpoint TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(source_id, task),
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id)
);
