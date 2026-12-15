CREATE TABLE IF NOT EXISTS portfolio_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_code TEXT NOT NULL,
    method TEXT NOT NULL,
    benchmark_code TEXT,
    input_snapshot_id TEXT,
    source_status TEXT NOT NULL DEFAULT 'AWAITING_SOURCE',
    parameters_json TEXT NOT NULL DEFAULT '{}',
    weights_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_portfolio_runs_code_created ON portfolio_runs(portfolio_code, created_at);
CREATE TABLE IF NOT EXISTS portfolio_asset_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_code TEXT NOT NULL,
    asset_code TEXT NOT NULL,
    observation_date TEXT NOT NULL,
    total_return REAL NOT NULL,
    source_id TEXT,
    adjusted INTEGER NOT NULL DEFAULT 0,
    UNIQUE(portfolio_code, asset_code, observation_date)
);
