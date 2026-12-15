ALTER TABLE codal_extracted_statement_rows ADD COLUMN source_label_normalized TEXT;
ALTER TABLE codal_extracted_statement_rows ADD COLUMN canonical_concept_id TEXT;
ALTER TABLE codal_extracted_statement_rows ADD COLUMN canonical_mapping_status TEXT NOT NULL DEFAULT 'unmapped';
ALTER TABLE codal_extracted_statement_rows ADD COLUMN canonical_mapping_id INTEGER;

CREATE TABLE IF NOT EXISTS canonical_financial_concepts (
    concept_id TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    statement_type TEXT NOT NULL,
    definition TEXT NOT NULL,
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS codal_financial_concept_map (
    map_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_label_raw TEXT NOT NULL,
    source_label_normalized TEXT NOT NULL UNIQUE,
    concept_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    mapping_status TEXT NOT NULL CHECK(mapping_status IN ('candidate','verified','rejected')),
    evidence_reference TEXT NOT NULL,
    reviewed_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(concept_id) REFERENCES canonical_financial_concepts(concept_id)
);

CREATE INDEX IF NOT EXISTS idx_codal_concept_map_concept
ON codal_financial_concept_map(concept_id);
CREATE INDEX IF NOT EXISTS idx_codal_rows_canonical_concept
ON codal_extracted_statement_rows(canonical_concept_id);
