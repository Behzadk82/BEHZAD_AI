CREATE TABLE IF NOT EXISTS backtest_runs (
 run_id TEXT PRIMARY KEY, strategy_id TEXT NOT NULL, data_source_id TEXT NOT NULL,
 data_start TEXT NOT NULL, data_end TEXT NOT NULL, frequency TEXT NOT NULL,
 adjustment_policy TEXT NOT NULL, fee_bps REAL NOT NULL, slippage_bps REAL NOT NULL,
 metrics_json TEXT NOT NULL, validation_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_trading_fills (
 fill_id TEXT PRIMARY KEY, strategy_id TEXT NOT NULL, instrument_id TEXT NOT NULL,
 side TEXT NOT NULL CHECK(side IN ('BUY','SELL')), quantity REAL NOT NULL CHECK(quantity>0),
 price REAL NOT NULL CHECK(price>0), fee REAL NOT NULL DEFAULT 0 CHECK(fee>=0),
 source_id TEXT NOT NULL, executed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_backtest_runs_strategy ON backtest_runs(strategy_id,created_at);
