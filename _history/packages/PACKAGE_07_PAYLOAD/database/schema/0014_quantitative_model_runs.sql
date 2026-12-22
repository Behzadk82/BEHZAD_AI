-- Stage 07: provenance-aware quantitative model execution records.
CREATE TABLE IF NOT EXISTS quantitative_model_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    input_reference TEXT,
    result_json TEXT NOT NULL CHECK(json_valid(result_json)),
    status TEXT NOT NULL CHECK(status IN ('completed','partial','failed','awaiting_source')),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quant_model_runs_model_created
ON quantitative_model_runs(model_id, created_at);
