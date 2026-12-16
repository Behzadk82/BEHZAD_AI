-- Keep last traded price distinct from the official closing price.
ALTER TABLE market_history_records ADD COLUMN last_price REAL;
