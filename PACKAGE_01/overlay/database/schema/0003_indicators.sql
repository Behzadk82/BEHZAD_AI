-- Additive migration. Uses the existing central SQLite database only.
CREATE TABLE IF NOT EXISTS indicator_definitions (
 indicator_id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
 inputs_json TEXT NOT NULL, parameters_json TEXT NOT NULL, description TEXT NOT NULL,
 version TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS indicator_values (
 value_id TEXT PRIMARY KEY, indicator_id TEXT NOT NULL, instrument_id TEXT NOT NULL,
 timeframe TEXT NOT NULL, point_index INTEGER NOT NULL, value REAL NOT NULL,
 parameters_json TEXT NOT NULL, calculated_at TEXT NOT NULL,
 FOREIGN KEY(indicator_id) REFERENCES indicator_definitions(indicator_id),
 FOREIGN KEY(instrument_id) REFERENCES instruments(instrument_id),
 UNIQUE(indicator_id,instrument_id,timeframe,point_index,parameters_json)
);
CREATE INDEX IF NOT EXISTS idx_indicator_values_lookup
 ON indicator_values(instrument_id,indicator_id,timeframe,point_index);
