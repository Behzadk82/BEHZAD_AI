"""Central SQLite persistence with mandatory input and output lineage."""
from __future__ import annotations
import hashlib
import json
import uuid
from datetime import datetime, timezone
from contextlib import closing
from src.core.database import Database
from src.core.config import load_settings
from .engine import analyze_price_action, validate_ohlcv
from .provenance import validate_provenance, input_data_hash, attach_output_lineage


def _now():
    return datetime.now(timezone.utc).isoformat()


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class TechnicalAnalysisService:
    def __init__(self, db=None):
        settings = load_settings()
        self.db = db or Database(settings.database_path, settings.busy_timeout_ms)

    def initialize(self):
        settings = load_settings()
        return self.db.initialize(settings.project_root / "database" / "schema")

    def analyze(
        self, instrument_id, timeframe, open_, high, low, close, volume=None,
        left=2, right=2, persist=True, timeframes=None, benchmark_close=None,
        short_window=20, medium_window=50, long_window=200,
        comparison_series=None, provenance=None,
    ):
        if not instrument_id:
            raise ValueError("instrument_id is required")
        if not isinstance(timeframe, str) or not timeframe.strip():
            raise ValueError("timeframe is required")
        metadata = validate_provenance(provenance)
        o, h, l, c, v = validate_ohlcv(open_, high, low, close, volume)
        raw_hash = input_data_hash(o, h, l, c, v)
        result = analyze_price_action(
            o, h, l, c, v, left, right,
            timeframes=timeframes, benchmark_close=benchmark_close,
            short_window=short_window, medium_window=medium_window,
            long_window=long_window, comparison_series=comparison_series,
        )
        result = attach_output_lineage(result, metadata, timeframe, raw_hash)
        result_json = _json(result)
        result_digest = hashlib.sha256(result_json.encode("utf-8")).hexdigest()
        analysis_id = None
        if persist:
            with closing(self.db.connect()) as conn, conn:
                found = conn.execute(
                    "SELECT 1 FROM instruments WHERE instrument_id=?",
                    (str(instrument_id),),
                ).fetchone()
                if not found:
                    raise ValueError("instrument_id does not exist in central instruments table")
                conn.execute(
                    """INSERT INTO technical_analysis_runs
                    (analysis_id,instrument_id,timeframe,analysis_type,data_hash,result_json,created_at)
                    VALUES(?,?,?,?,?,?,?)
                    ON CONFLICT(instrument_id,timeframe,analysis_type,data_hash)
                    DO UPDATE SET result_json=excluded.result_json,created_at=excluded.created_at""",
                    (str(uuid.uuid4()), str(instrument_id), timeframe, "price_action_v2_lineage", result_digest, result_json, _now()),
                )
                row = conn.execute(
                    "SELECT analysis_id FROM technical_analysis_runs WHERE instrument_id=? AND timeframe=? AND analysis_type=? AND data_hash=?",
                    (str(instrument_id), timeframe, "price_action_v2_lineage", result_digest),
                ).fetchone()
                analysis_id = row[0]
        return {
            "analysis_id": analysis_id,
            "instrument_id": str(instrument_id),
            "timeframe": timeframe,
            "analysis_type": "price_action_v2_lineage",
            "data_hash": result_digest,
            "input_hash": raw_hash,
            "provenance": metadata,
            "result": result,
            "persisted": bool(persist),
        }

    def history(self, instrument_id, timeframe=None, limit=20):
        if not isinstance(limit, int) or limit < 1 or limit > 500:
            raise ValueError("limit must be between 1 and 500")
        sql = """SELECT r.analysis_id,r.instrument_id,r.timeframe,r.analysis_type,r.data_hash,
                 r.result_json,r.created_at
                 FROM technical_analysis_runs r WHERE r.instrument_id=?"""
        params = [str(instrument_id)]
        if timeframe:
            sql += " AND r.timeframe=?"
            params.append(timeframe)
        sql += " ORDER BY r.created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.db.execute(sql, tuple(params))
        for row in rows:
            row["result"] = json.loads(row.pop("result_json"))
            row["provenance"] = row["result"].get("lineage")
        return rows
