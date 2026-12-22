-- Stage 06: provenance-first macroeconomic series, observations and release calendar.
CREATE TABLE IF NOT EXISTS macro_series (
    series_id TEXT PRIMARY KEY,
    indicator_code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN (
        'inflation','rates','gdp_growth','liquidity','fx','budget',
        'trade','activity_labor','commodities_bonds'
    )),
    country_code TEXT NOT NULL,
    frequency TEXT NOT NULL CHECK(frequency IN (
        'daily','weekly','monthly','quarterly','annual','irregular'
    )),
    unit TEXT NOT NULL,
    currency_code TEXT,
    seasonal_adjustment TEXT NOT NULL DEFAULT 'not_applicable',
    source_id TEXT,
    source_name TEXT,
    source_url TEXT,
    source_status TEXT NOT NULL DEFAULT 'awaiting_source'
        CHECK(source_status IN ('awaiting_source','connected','verified','disabled')),
    source_timezone TEXT NOT NULL DEFAULT 'UTC',
    publication_lag_days INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(indicator_code, country_code, frequency)
);
CREATE INDEX IF NOT EXISTS idx_macro_series_category ON macro_series(category, country_code);
CREATE INDEX IF NOT EXISTS idx_macro_series_source_status ON macro_series(source_status);

CREATE TABLE IF NOT EXISTS macro_observations (
    observation_id TEXT PRIMARY KEY,
    series_id TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    value REAL NOT NULL,
    frequency TEXT NOT NULL,
    unit TEXT NOT NULL,
    currency_code TEXT,
    source_reference TEXT NOT NULL,
    source_published_at TEXT,
    retrieved_at TEXT NOT NULL,
    source_timezone TEXT NOT NULL,
    revision_label TEXT,
    raw_payload_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(series_id) REFERENCES macro_series(series_id),
    CHECK(period_start <= period_end),
    UNIQUE(series_id, period_start, period_end, data_hash)
);
CREATE INDEX IF NOT EXISTS idx_macro_obs_series_period
ON macro_observations(series_id, period_end);
CREATE INDEX IF NOT EXISTS idx_macro_obs_retrieved
ON macro_observations(retrieved_at);

CREATE TABLE IF NOT EXISTS macro_release_calendar (
    release_id TEXT PRIMARY KEY,
    series_id TEXT,
    release_code TEXT NOT NULL,
    release_name TEXT NOT NULL,
    scheduled_at TEXT NOT NULL,
    actual_published_at TEXT,
    retrieved_at TEXT NOT NULL,
    source_timezone TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN (
        'scheduled','released','delayed','cancelled','unknown'
    )),
    source_reference TEXT NOT NULL,
    raw_payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(series_id) REFERENCES macro_series(series_id)
);
CREATE INDEX IF NOT EXISTS idx_macro_release_schedule
ON macro_release_calendar(scheduled_at, status);
CREATE INDEX IF NOT EXISTS idx_macro_release_series
ON macro_release_calendar(series_id, scheduled_at);

CREATE TABLE IF NOT EXISTS macro_transmission_analyses (
    analysis_id TEXT PRIMARY KEY,
    shock_series_code TEXT NOT NULL,
    target_series_code TEXT NOT NULL,
    capital_flow_series_code TEXT,
    frequency TEXT NOT NULL,
    max_lag INTEGER NOT NULL CHECK(max_lag >= 0),
    sample_count INTEGER NOT NULL CHECK(sample_count >= 2),
    method TEXT NOT NULL,
    result_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    causality_claimed INTEGER NOT NULL DEFAULT 0 CHECK(causality_claimed = 0),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_macro_transmission_pair
ON macro_transmission_analyses(shock_series_code, target_series_code, created_at);
