"""Optional PostgreSQL/TimescaleDB persistence adapter (server deployment only)."""
from __future__ import annotations
import json
import os

class PostgresMLStore:
    def __init__(self, dsn=None):
        self.dsn = dsn or os.environ.get("BEHZAD_AI_POSTGRES_DSN")
        if not self.dsn:
            raise ValueError("BEHZAD_AI_POSTGRES_DSN is required")
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("Install requirements-server.txt") from exc
        self.psycopg = psycopg

    def save_model_run(self, record, task_type, model_name, status="evaluated"):
        sql = """INSERT INTO ml_model_runs
        (model_run_id,model_key,task_type,model_name,dataset_hash,feature_schema,
         parameters,metrics,environment,record_hash,status,created_at)
        VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,%s)"""
        with self.psycopg.connect(self.dsn) as conn:
            conn.execute(sql, (
                record["run_id"], record["model_key"], task_type, model_name,
                record["dataset_hash"], json.dumps(record["feature_names"]),
                json.dumps(record["parameters"]), json.dumps(record.get("metrics", {})),
                json.dumps(record["environment"]), record["record_hash"], status,
                record["created_at"]))
        return record["run_id"]

    def record_metrics(self, model_key, metrics, observed_at, sample_count=None, source_hash=None):
        rows = [(observed_at, model_key, name, float(value), sample_count, source_hash)
                for name, value in metrics.items() if isinstance(value, (int, float))]
        with self.psycopg.connect(self.dsn) as conn:
            conn.executemany("""INSERT INTO ml_monitoring_timeseries
            (observed_at,model_key,metric_name,metric_value,sample_count,source_hash)
            VALUES (%s,%s,%s,%s,%s,%s)""", rows)
        return len(rows)
