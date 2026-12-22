-- DB-02-A: ستون‌های استخراج‌شده از raw_json
-- توجه: instrument_identity_registry از قبل دارای exchange_code, country_code, currency_code است (NULL) — نیازی به ALTER نیست.

-- === instruments: ستون‌های اصلی ===
ALTER TABLE instruments ADD COLUMN flow INTEGER;
ALTER TABLE instruments ADD COLUMN flow_title TEXT;
ALTER TABLE instruments ADD COLUMN sector_code TEXT;
ALTER TABLE instruments ADD COLUMN sector_name TEXT;
ALTER TABLE instruments ADD COLUMN instrument_type_code TEXT;
ALTER TABLE instruments ADD COLUMN instrument_type_title TEXT;
ALTER TABLE instruments ADD COLUMN y_val TEXT;
ALTER TABLE instruments ADD COLUMN instrument_international_id TEXT;
ALTER TABLE instruments ADD COLUMN contract_size INTEGER;
ALTER TABLE instruments ADD COLUMN base_volume INTEGER;
ALTER TABLE instruments ADD COLUMN shares_outstanding INTEGER;
ALTER TABLE instruments ADD COLUMN eps_value REAL;
ALTER TABLE instruments ADD COLUMN estimated_eps REAL;
ALTER TABLE instruments ADD COLUMN sector_pe REAL;
ALTER TABLE instruments ADD COLUMN fara_desc TEXT;
ALTER TABLE instruments ADD COLUMN under_supervision INTEGER;
ALTER TABLE instruments ADD COLUMN top_instrument INTEGER;

-- === instruments: ستون‌های تکمیلی از raw_json ===
ALTER TABLE instruments ADD COLUMN etf_issued_unit INTEGER;
ALTER TABLE instruments ADD COLUMN nav REAL;
ALTER TABLE instruments ADD COLUMN last_date INTEGER;
ALTER TABLE instruments ADD COLUMN max_week REAL;
ALTER TABLE instruments ADD COLUMN min_week REAL;
ALTER TABLE instruments ADD COLUMN max_year REAL;
ALTER TABLE instruments ADD COLUMN min_year REAL;
ALTER TABLE instruments ADD COLUMN q_tot_tran_5j_avg REAL;

-- === جدول جدید: تاریخچه تغییر هویت (نواقص #7) ===
CREATE TABLE IF NOT EXISTS instrument_identity_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    source_id TEXT,
    changed_at TEXT NOT NULL,
    evidence_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_identity_history_instrument
    ON instrument_identity_history(instrument_id);

-- === جدول جدید: طبقه‌بندی صنعت (نواقص #10) ===
CREATE TABLE IF NOT EXISTS industry_classifications (
    industry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    industry_code TEXT NOT NULL UNIQUE,
    industry_name TEXT NOT NULL,
    parent_code TEXT,
    level INTEGER,
    source_id TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
