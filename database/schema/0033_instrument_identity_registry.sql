-- DB-02 stable instrument/company identity registry.
-- Tables previously created ad hoc by InstrumentIdentityService are now owned
-- by the central migration chain. IF NOT EXISTS preserves existing user data.
CREATE TABLE IF NOT EXISTS instrument_identity_registry (
    instrument_id TEXT PRIMARY KEY,
    instrument_type TEXT,
    canonical_symbol TEXT,
    canonical_name TEXT,
    exchange_code TEXT,
    country_code TEXT,
    currency_code TEXT,
    identity_status TEXT NOT NULL
        CHECK(identity_status IN ('verified','provisional','inactive')),
    evidence_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS instrument_identity_aliases (
    alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id TEXT NOT NULL,
    namespace TEXT NOT NULL,
    alias_value TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(namespace, alias_value),
    FOREIGN KEY(instrument_id)
        REFERENCES instrument_identity_registry(instrument_id)
);
CREATE INDEX IF NOT EXISTS idx_identity_alias_lookup
ON instrument_identity_aliases(namespace, alias_value);
CREATE TABLE IF NOT EXISTS company_identity_registry (
    company_id TEXT PRIMARY KEY,
    canonical_name TEXT,
    national_id TEXT,
    registration_id TEXT,
    country_code TEXT,
    identity_status TEXT NOT NULL
        CHECK(identity_status IN ('verified','provisional','inactive')),
    evidence_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS instrument_company_links (
    link_id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    relationship_type TEXT NOT NULL,
    valid_from TEXT,
    valid_to TEXT,
    evidence_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(instrument_id, company_id, relationship_type, valid_from),
    FOREIGN KEY(instrument_id)
        REFERENCES instrument_identity_registry(instrument_id),
    FOREIGN KEY(company_id)
        REFERENCES company_identity_registry(company_id)
);
CREATE TABLE IF NOT EXISTS identity_resolution_audit (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    supplied_namespace TEXT,
    supplied_value TEXT,
    resolution_status TEXT NOT NULL,
    resolved_id TEXT,
    candidates_json TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
