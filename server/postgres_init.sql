CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE TABLE IF NOT EXISTS ml_model_runs (
  model_run_id TEXT PRIMARY KEY,
  model_key TEXT NOT NULL,
  task_type TEXT NOT NULL,
  model_name TEXT NOT NULL,
  dataset_hash TEXT NOT NULL,
  feature_schema JSONB NOT NULL,
  parameters JSONB NOT NULL,
  metrics JSONB NOT NULL,
  environment JSONB NOT NULL,
  record_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS ml_monitoring_timeseries (
  observed_at TIMESTAMPTZ NOT NULL,
  model_key TEXT NOT NULL,
  metric_name TEXT NOT NULL,
  metric_value DOUBLE PRECISION,
  sample_count BIGINT,
  source_hash TEXT
);
SELECT create_hypertable('ml_monitoring_timeseries', 'observed_at', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS idx_ml_monitor_model_time
ON ml_monitoring_timeseries(model_key, observed_at DESC);
