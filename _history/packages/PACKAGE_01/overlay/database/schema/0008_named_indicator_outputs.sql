-- Phase 02: named multi-output indicator series.
-- Existing indicator_values and all earlier migrations remain unchanged.

CREATE TABLE IF NOT EXISTS indicator_value_outputs (
    output_value_id TEXT PRIMARY KEY,
    indicator_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    output_name TEXT NOT NULL,
    point_index INTEGER NOT NULL,
    value REAL NOT NULL,
    parameters_json TEXT NOT NULL,
    calculated_at TEXT NOT NULL,
    FOREIGN KEY(indicator_id)
        REFERENCES indicator_definitions(indicator_id),
    FOREIGN KEY(instrument_id)
        REFERENCES instruments(instrument_id),
    UNIQUE(
        indicator_id,
        instrument_id,
        timeframe,
        output_name,
        point_index,
        parameters_json
    )
);

CREATE INDEX IF NOT EXISTS idx_indicator_outputs_lookup
ON indicator_value_outputs(
    instrument_id,
    indicator_id,
    timeframe,
    output_name,
    point_index
);
