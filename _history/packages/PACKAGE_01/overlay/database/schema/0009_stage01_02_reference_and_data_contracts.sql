CREATE TABLE IF NOT EXISTS mother_indicator_references (
    reference_id TEXT PRIMARY KEY,
    subgroup TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    exact_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    implementation_key TEXT,
    implementation_status TEXT NOT NULL,
    inputs_json TEXT,
    parameters_json TEXT,
    limitations_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL,
    UNIQUE(subgroup, ordinal)
);

CREATE INDEX IF NOT EXISTS idx_mother_indicator_name
ON mother_indicator_references(normalized_name);

CREATE INDEX IF NOT EXISTS idx_mother_indicator_status
ON mother_indicator_references(implementation_status);

CREATE TABLE IF NOT EXISTS data_contract_audits (
    audit_id TEXT PRIMARY KEY,
    source_id TEXT,
    instrument_id TEXT,
    observation_type TEXT NOT NULL,
    payload_hash TEXT,
    valid INTEGER NOT NULL CHECK(valid IN (0,1)),
    issues_json TEXT NOT NULL,
    audited_at TEXT NOT NULL,
    FOREIGN KEY(source_id) REFERENCES data_sources(source_id),
    FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id)
);

CREATE INDEX IF NOT EXISTS idx_data_contract_audits_source
ON data_contract_audits(source_id, audited_at);

CREATE INDEX IF NOT EXISTS idx_data_contract_audits_instrument
ON data_contract_audits(instrument_id, audited_at);
