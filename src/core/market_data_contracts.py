from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


class ContractError(ValueError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _number(value: Any, field: str, *, allow_none: bool = True):
    if value is None and allow_none:
        return None
    if isinstance(value, bool):
        raise ContractError(f"{field}: boolean is not a numeric value")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ContractError(f"{field}: invalid numeric value")
    if not math.isfinite(result):
        raise ContractError(f"{field}: non-finite numeric value")
    return result


def _timestamp(value: Any):
    if not isinstance(value, str) or not value.strip():
        raise ContractError("observed_at must be an ISO-8601 timestamp with timezone")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ContractError("observed_at is not valid ISO-8601")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ContractError("observed_at timezone is required; timezone will not be guessed")
    return parsed.astimezone(timezone.utc).isoformat()


def _identifier(value: Any, field: str):
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{field} is required")
    return value.strip()


class MarketDataContractService:
    """
    Source-neutral market data ingestion.
    Raw payloads are preserved. Missing metadata stays NULL.
    No price adjustment, unit conversion, timezone inference, or identity creation.
    """

    def __init__(self, database_path):
        self.database_path = str(database_path)
        self._initialize()

    def _connect(self):
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _initialize(self):
        with self._connect() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS market_data_source_registry (
                source_id TEXT PRIMARY KEY,
                source_name TEXT NOT NULL,
                source_type TEXT,
                endpoint TEXT,
                declared_timezone TEXT,
                declared_price_unit TEXT,
                declared_volume_unit TEXT,
                is_active INTEGER,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS market_data_contract_records (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_hash TEXT NOT NULL UNIQUE,
                source_id TEXT NOT NULL,
                instrument_id TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                interval_code TEXT,
                open_value REAL,
                high_value REAL,
                low_value REAL,
                close_value REAL,
                volume_value REAL,
                value_value REAL,
                price_unit TEXT,
                volume_unit TEXT,
                adjustment_status TEXT,
                currency TEXT,
                raw_payload TEXT NOT NULL,
                normalized_payload TEXT NOT NULL,
                quality_status TEXT NOT NULL,
                quality_issues TEXT NOT NULL,
                received_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_md_contract_instrument_time
            ON market_data_contract_records(instrument_id, observed_at);

            CREATE INDEX IF NOT EXISTS idx_md_contract_source_time
            ON market_data_contract_records(source_id, observed_at);

            CREATE TABLE IF NOT EXISTS market_data_contract_audit_log (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                source_id TEXT,
                instrument_id TEXT,
                record_hash TEXT,
                status TEXT NOT NULL,
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """)

    def register_source(
        self,
        source_id,
        source_name,
        *,
        source_type=None,
        endpoint=None,
        declared_timezone=None,
        declared_price_unit=None,
        declared_volume_unit=None,
        is_active=None,
        metadata=None,
    ):
        source_id = _identifier(source_id, "source_id")
        source_name = _identifier(source_name, "source_name")
        if is_active not in (None, True, False, 0, 1):
            raise ContractError("is_active must be true, false, or unknown")
        now = _utc_now()
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO market_data_source_registry
                (source_id, source_name, source_type, endpoint,
                 declared_timezone, declared_price_unit, declared_volume_unit,
                 is_active, metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_id) DO UPDATE SET
                    source_name=excluded.source_name,
                    source_type=excluded.source_type,
                    endpoint=excluded.endpoint,
                    declared_timezone=excluded.declared_timezone,
                    declared_price_unit=excluded.declared_price_unit,
                    declared_volume_unit=excluded.declared_volume_unit,
                    is_active=excluded.is_active,
                    metadata_json=excluded.metadata_json,
                    updated_at=excluded.updated_at
            """, (
                source_id, source_name, source_type, endpoint,
                declared_timezone, declared_price_unit, declared_volume_unit,
                None if is_active is None else int(bool(is_active)),
                _json(metadata or {}), now, now
            ))
            conn.execute("""
                INSERT INTO market_data_contract_audit_log
                (event_type, source_id, status, details_json, created_at)
                VALUES ('source_registered', ?, 'success', ?, ?)
            """, (source_id, _json({"source_name": source_name}), now))
        return source_id

    def _instrument_exists(self, conn, instrument_id):
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='instruments'"
        ).fetchone()
        if not row:
            return None
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(instruments)")}
        candidates = ("instrument_id", "id", "symbol_id")
        key = next((name for name in candidates if name in columns), None)
        if key is None:
            return None
        found = conn.execute(
            f'SELECT 1 FROM instruments WHERE "{key}"=? LIMIT 1',
            (instrument_id,)
        ).fetchone()
        return bool(found)

    def validate_record(self, record: Mapping[str, Any]):
        if not isinstance(record, Mapping):
            raise ContractError("record must be a mapping")

        source_id = _identifier(record.get("source_id"), "source_id")
        instrument_id = _identifier(record.get("instrument_id"), "instrument_id")
        observed_at = _timestamp(record.get("observed_at"))

        fields = {}
        for field in ("open", "high", "low", "close", "volume", "value"):
            fields[field] = _number(record.get(field), field)

        issues = []
        prices = [fields[x] for x in ("open", "high", "low", "close")]
        if any(x is not None and x < 0 for x in prices):
            issues.append("negative_price")
        if fields["volume"] is not None and fields["volume"] < 0:
            issues.append("negative_volume")
        if fields["value"] is not None and fields["value"] < 0:
            issues.append("negative_value")

        high = fields["high"]
        low = fields["low"]
        if high is not None and low is not None and high < low:
            issues.append("high_below_low")

        for key in ("open", "close"):
            val = fields[key]
            if val is not None and high is not None and val > high:
                issues.append(f"{key}_above_high")
            if val is not None and low is not None and val < low:
                issues.append(f"{key}_below_low")

        price_unit = record.get("price_unit")
        volume_unit = record.get("volume_unit")
        adjustment_status = record.get("adjustment_status")
        currency = record.get("currency")

        allowed_adjustment = {
            None, "unknown", "raw", "adjusted", "partially_adjusted"
        }
        if adjustment_status not in allowed_adjustment:
            raise ContractError("adjustment_status must be explicitly classified or unknown")

        normalized = {
            "source_id": source_id,
            "instrument_id": instrument_id,
            "observed_at": observed_at,
            "interval_code": record.get("interval_code"),
            **fields,
            "price_unit": price_unit,
            "volume_unit": volume_unit,
            "adjustment_status": adjustment_status,
            "currency": currency,
        }

        raw = record.get("raw_payload", record)
        if not isinstance(raw, (dict, list, str, int, float, bool, type(None))):
            raise ContractError("raw_payload must be JSON-compatible")

        canonical = _json(normalized)
        raw_json = _json(raw)
        digest = hashlib.sha256(
            (source_id + "\0" + instrument_id + "\0" + observed_at + "\0" + canonical).encode("utf-8")
        ).hexdigest()

        return {
            "source_id": source_id,
            "instrument_id": instrument_id,
            "observed_at": observed_at,
            "fields": fields,
            "normalized": normalized,
            "raw_json": raw_json,
            "normalized_json": canonical,
            "hash": digest,
            "issues": sorted(set(issues)),
            "quality_status": "warning" if issues else "valid",
        }

    def ingest_record(self, record: Mapping[str, Any]):
        item = self.validate_record(record)
        now = _utc_now()

        with self._connect() as conn:
            source = conn.execute(
                "SELECT source_id FROM market_data_source_registry WHERE source_id=?",
                (item["source_id"],)
            ).fetchone()
            if source is None:
                raise ContractError("source is not registered")

            identity_status = self._instrument_exists(conn, item["instrument_id"])
            if identity_status is False:
                item["issues"].append("instrument_id_not_found")
                item["issues"] = sorted(set(item["issues"]))
                item["quality_status"] = "warning"

            cursor = conn.execute("""
                INSERT OR IGNORE INTO market_data_contract_records (
                    record_hash, source_id, instrument_id, observed_at,
                    interval_code, open_value, high_value, low_value,
                    close_value, volume_value, value_value, price_unit,
                    volume_unit, adjustment_status, currency, raw_payload,
                    normalized_payload, quality_status, quality_issues, received_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item["hash"], item["source_id"], item["instrument_id"],
                item["observed_at"], item["normalized"]["interval_code"],
                item["fields"]["open"], item["fields"]["high"],
                item["fields"]["low"], item["fields"]["close"],
                item["fields"]["volume"], item["fields"]["value"],
                item["normalized"]["price_unit"], item["normalized"]["volume_unit"],
                item["normalized"]["adjustment_status"], item["normalized"]["currency"],
                item["raw_json"], item["normalized_json"],
                item["quality_status"], _json(item["issues"]), now
            ))

            inserted = cursor.rowcount == 1
            status = "inserted" if inserted else "duplicate"
            conn.execute("""
                INSERT INTO market_data_contract_audit_log
                (event_type, source_id, instrument_id, record_hash, status,
                 details_json, created_at)
                VALUES ('record_ingested', ?, ?, ?, ?, ?, ?)
            """, (
                item["source_id"], item["instrument_id"], item["hash"],
                status, _json({"quality_status": item["quality_status"],
                               "quality_issues": item["issues"]}), now
            ))

        return {
            "status": status,
            "record_hash": item["hash"],
            "quality_status": item["quality_status"],
            "quality_issues": item["issues"],
        }

    def get_record(self, record_hash):
        with self._connect() as conn:
            row = conn.execute("""
                SELECT * FROM market_data_contract_records WHERE record_hash=?
            """, (record_hash,)).fetchone()
            return dict(row) if row else None

    def source_status(self, source_id):
        with self._connect() as conn:
            source = conn.execute("""
                SELECT * FROM market_data_source_registry WHERE source_id=?
            """, (source_id,)).fetchone()
            if source is None:
                return None
            counts = conn.execute("""
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN quality_status='valid' THEN 1 ELSE 0 END) AS valid,
                       SUM(CASE WHEN quality_status='warning' THEN 1 ELSE 0 END) AS warning
                FROM market_data_contract_records WHERE source_id=?
            """, (source_id,)).fetchone()
            return {
                "source": dict(source),
                "records_total": counts["total"] or 0,
                "records_valid": counts["valid"] or 0,
                "records_warning": counts["warning"] or 0,
            }


def create_service(database_path):
    return MarketDataContractService(database_path)
