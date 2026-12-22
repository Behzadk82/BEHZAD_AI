CREATE TABLE IF NOT EXISTS codal_extracted_statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    company_id TEXT,
    instrument_id TEXT,
    statement_type TEXT NOT NULL,
    table_index INTEGER NOT NULL,
    table_title TEXT,
    period_label TEXT,
    reporting_date TEXT,
    unit_label TEXT,
    extraction_status TEXT NOT NULL,
    raw_table_json TEXT NOT NULL,
    extracted_at TEXT NOT NULL,
    UNIQUE(document_id, source_hash, table_index)
);

CREATE TABLE IF NOT EXISTS codal_extracted_statement_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    statement_id INTEGER NOT NULL,
    row_index INTEGER NOT NULL,
    item_label TEXT,
    item_code TEXT,
    values_json TEXT NOT NULL,
    FOREIGN KEY(statement_id) REFERENCES codal_extracted_statements(id)
);

CREATE INDEX IF NOT EXISTS idx_codal_statement_document
ON codal_extracted_statements(document_id);

CREATE INDEX IF NOT EXISTS idx_codal_statement_company
ON codal_extracted_statements(company_id);

CREATE INDEX IF NOT EXISTS idx_codal_statement_instrument
ON codal_extracted_statements(instrument_id);

CREATE INDEX IF NOT EXISTS idx_codal_statement_type
ON codal_extracted_statements(statement_type);

CREATE INDEX IF NOT EXISTS idx_codal_statement_rows_parent
ON codal_extracted_statement_rows(statement_id);
