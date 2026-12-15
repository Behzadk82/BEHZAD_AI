CREATE TABLE IF NOT EXISTS derivative_contracts (
    contract_code TEXT PRIMARY KEY,
    underlying_code TEXT NOT NULL,
    instrument_type TEXT NOT NULL,
    option_type TEXT,
    expiry_date TEXT NOT NULL,
    strike REAL,
    multiplier REAL NOT NULL,
    currency TEXT NOT NULL,
    source_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    source_status TEXT NOT NULL DEFAULT 'AWAITING_SOURCE'
);
CREATE TABLE IF NOT EXISTS derivative_quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_code TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    bid REAL, ask REAL, last_price REAL, volume REAL, open_interest REAL,
    source_id TEXT NOT NULL,
    UNIQUE(contract_code, observed_at),
    FOREIGN KEY(contract_code) REFERENCES derivative_contracts(contract_code)
);
CREATE TABLE IF NOT EXISTS volatility_surface_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    underlying_code TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    strike REAL NOT NULL,
    implied_volatility REAL NOT NULL,
    option_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    UNIQUE(underlying_code, expiry_date, strike, option_type, observed_at)
);
CREATE INDEX IF NOT EXISTS idx_derivative_quotes_contract_time ON derivative_quotes(contract_code, observed_at);
CREATE INDEX IF NOT EXISTS idx_vol_surface_underlying_expiry ON volatility_surface_points(underlying_code, expiry_date);
