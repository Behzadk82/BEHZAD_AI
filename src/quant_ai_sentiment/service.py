"""Persistence adapter using the existing BEHZAD_AI central SQLite gateway."""
import hashlib
import json
import uuid
from datetime import datetime, timezone
from contextlib import closing
from src.core.database import Database
from src.core.config import load_settings


class QuantAISentimentService:
    def __init__(self, db=None):
        settings = load_settings()
        self.db = db or Database(settings.database_path, settings.busy_timeout_ms)

    def initialize(self):
        settings = load_settings()
        return self.db.initialize(settings.project_root/"database"/"schema")

    def save(self, domain, subject_key, artifact_type, payload):
        if domain not in {"quant", "ai", "sentiment"}:
            raise ValueError("invalid domain")
        if not subject_key or not artifact_type:
            raise ValueError("subject_key and artifact_type required")
        raw = json.dumps(
            payload, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False
        )
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        with closing(self.db.connect()) as conn, conn:
            conn.execute(
                """INSERT INTO quant_ai_sentiment_artifacts
                (artifact_id,domain,subject_key,artifact_type,data_hash,payload_json,created_at)
                VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(domain,subject_key,artifact_type,data_hash) DO NOTHING""",
                (
                    str(uuid.uuid4()), domain, str(subject_key),
                    str(artifact_type), digest, raw,
                    datetime.now(timezone.utc).isoformat()
                )
            )
        return {
            "domain": domain,
            "subject_key": str(subject_key),
            "artifact_type": str(artifact_type),
            "data_hash": digest
        }

    def history(self, domain, subject_key, limit=50):
        if domain not in {"quant", "ai", "sentiment"}:
            raise ValueError("invalid domain")
        if not 1 <= int(limit) <= 500:
            raise ValueError("limit must be 1..500")
        rows = self.db.execute(
            """SELECT artifact_id,domain,subject_key,artifact_type,
            data_hash,payload_json,created_at
            FROM quant_ai_sentiment_artifacts
            WHERE domain=? AND subject_key=?
            ORDER BY created_at DESC LIMIT ?""",
            (domain, str(subject_key), int(limit))
        )
        for row in rows:
            row["payload"] = json.loads(row.pop("payload_json"))
        return rows
