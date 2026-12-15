CREATE TABLE IF NOT EXISTS microstructure_order_book_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    received_at TEXT NOT NULL,
    bids_json TEXT NOT NULL,
    asks_json TEXT NOT NULL,
    validation_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    UNIQUE(instrument_id, source_id, observed_at, data_hash)
);
CREATE INDEX IF NOT EXISTS idx_micro_book_instrument_time
ON microstructure_order_book_snapshots(instrument_id, observed_at);

CREATE TABLE IF NOT EXISTS microstructure_trade_batches (
    batch_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    window_start TEXT NOT NULL,
    window_end TEXT NOT NULL,
    received_at TEXT NOT NULL,
    trades_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    UNIQUE(instrument_id, source_id, window_start, window_end, data_hash)
);
CREATE INDEX IF NOT EXISTS idx_micro_trades_instrument_window
ON microstructure_trade_batches(instrument_id, window_start, window_end);

CREATE TABLE IF NOT EXISTS microstructure_calculation_runs (
    run_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    calculation_type TEXT NOT NULL,
    input_snapshot_id TEXT,
    input_trade_batch_id TEXT,
    parameters_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    result_hash TEXT NOT NULL,
    FOREIGN KEY(input_snapshot_id) REFERENCES microstructure_order_book_snapshots(snapshot_id),
    FOREIGN KEY(input_trade_batch_id) REFERENCES microstructure_trade_batches(batch_id)
);
CREATE INDEX IF NOT EXISTS idx_micro_runs_instrument_type_time
ON microstructure_calculation_runs(instrument_id, calculation_type, created_at);
