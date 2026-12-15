"""SQLite persistence for macroeconomic data, publication timing and provenance."""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from datetime import datetime, date, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.core.database import Database
from .catalog import get_indicator_definition


class MacroRepositoryError(ValueError):
    pass


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _finite(value, field):
    if isinstance(value, bool):
        raise MacroRepositoryError(f"{field} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise MacroRepositoryError(f"{field} must be numeric") from exc
    if not math.isfinite(number):
        raise MacroRepositoryError(f"{field} must be finite")
    return number


def _period(value, field):
    if isinstance(value, datetime):
        raise MacroRepositoryError(f"{field} must be a date/period label, not a timestamp")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise MacroRepositoryError(f"{field} must be ISO YYYY-MM-DD") from exc


def _validate_period_bounds(start, end, frequency):
    first = date.fromisoformat(start)
    last = date.fromisoformat(end)
    if frequency == "daily" and first != last:
        raise MacroRepositoryError("daily observations must have identical period_start and period_end")
    if frequency == "monthly":
        import calendar
        expected_last = calendar.monthrange(last.year, last.month)[1]
        if first.day != 1 or (first.year, first.month) != (last.year, last.month) or last.day != expected_last:
            raise MacroRepositoryError("monthly observations must span the complete calendar month")
    if frequency == "quarterly":
        import calendar
        if first.day != 1 or first.month not in (1, 4, 7, 10):
            raise MacroRepositoryError("quarterly period_start must be the first day of a calendar quarter")
        if (last.year, last.month) != (first.year, first.month + 2):
            raise MacroRepositoryError("quarterly period_end must be the last month of the same quarter")
        if last.day != calendar.monthrange(last.year, last.month)[1]:
            raise MacroRepositoryError("quarterly period_end must be the final calendar day of the quarter")
    if frequency == "annual":
        if first != date(first.year, 1, 1) or last != date(first.year, 12, 31):
            raise MacroRepositoryError("annual observations must span January 1 through December 31")
    if frequency == "weekly" and (last - first).days not in (6,):
        raise MacroRepositoryError("weekly observations must span seven calendar days")
    return True


def _timestamp(value, field, default_now=False):
    if value is None and default_now:
        value = datetime.now(timezone.utc)
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value or "").strip()
        if not text:
            raise MacroRepositoryError(f"{field} is required")
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise MacroRepositoryError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MacroRepositoryError(f"{field} must include a timezone offset")
    return parsed.astimezone(timezone.utc).isoformat()


def _timezone(value):
    name = str(value or "").strip()
    if not name:
        raise MacroRepositoryError("source_timezone is required")
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise MacroRepositoryError(f"unknown IANA timezone: {name}") from exc
    return name


class MacroRepository:
    """Uses the central SQLite gateway; never creates a parallel database."""

    def __init__(self, database: Database):
        if not isinstance(database, Database):
            raise TypeError("database must be src.core.database.Database")
        self.database = database

    def initialize(self, migrations_dir):
        return self.database.initialize(migrations_dir)

    def register_series(
        self, indicator_code, country_code, frequency, unit=None,
        currency_code=None, seasonal_adjustment="not_applicable",
        source_id=None, source_name=None, source_url=None,
        source_status="awaiting_source", source_timezone="UTC",
        publication_lag_days=None,
    ):
        definition = get_indicator_definition(str(indicator_code))
        country = str(country_code or "").strip().upper()
        if not country or len(country) > 3:
            raise MacroRepositoryError("country_code must be a non-empty ISO-style code")
        frequency = str(frequency or "").strip().lower()
        if frequency not in definition["frequencies"]:
            raise MacroRepositoryError(
                f"{indicator_code} does not accept frequency {frequency!r}; "
                f"allowed={definition['frequencies']}"
            )
        unit = str(unit or definition["unit"]).strip()
        if not unit:
            raise MacroRepositoryError("unit is required")
        source_status = str(source_status or "awaiting_source").strip().lower()
        if source_status not in ("awaiting_source", "connected", "verified", "disabled"):
            raise MacroRepositoryError("invalid source_status")
        if source_status in ("connected", "verified") and not (source_id and source_name):
            raise MacroRepositoryError("connected/verified series require source_id and source_name")
        tz = _timezone(source_timezone)
        if publication_lag_days is not None:
            if isinstance(publication_lag_days, bool) or int(publication_lag_days) < 0:
                raise MacroRepositoryError("publication_lag_days must be a non-negative integer")
            publication_lag_days = int(publication_lag_days)

        series_id = f"MACRO:{country}:{indicator_code}:{frequency}"
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as conn:
            existing = conn.execute(
                "SELECT * FROM macro_series WHERE indicator_code=? AND country_code=? AND frequency=?",
                (indicator_code, country, frequency)
            ).fetchone()
            if existing:
                immutable = (existing["country_code"], existing["frequency"], existing["unit"])
                requested = (country, frequency, unit)
                if immutable != requested:
                    raise MacroRepositoryError("series contract conflict; create a distinct indicator code")
                effective_status = existing["source_status"] if (
                    source_status == "awaiting_source" and not source_id and not source_name and not source_url
                ) else source_status
                conn.execute(
                    """UPDATE macro_series SET currency_code=COALESCE(?,currency_code),
                    source_id=COALESCE(?,source_id), source_name=COALESCE(?,source_name),
                    source_url=COALESCE(?,source_url), source_status=?,
                    source_timezone=?, publication_lag_days=COALESCE(?,publication_lag_days),
                    updated_at=? WHERE series_id=?""",
                    (currency_code, source_id, source_name, source_url, effective_status,
                     tz, publication_lag_days, now, series_id),
                )
                return series_id
            conn.execute(
                """INSERT INTO macro_series(
                    series_id,indicator_code,display_name,category,country_code,
                    frequency,unit,currency_code,seasonal_adjustment,source_id,
                    source_name,source_url,source_status,source_timezone,
                    publication_lag_days,created_at,updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (series_id, indicator_code, definition["name"], definition["category"],
                 country, frequency, unit, currency_code, seasonal_adjustment,
                 source_id, source_name, source_url, source_status, tz,
                 publication_lag_days, now, now),
            )
        return series_id

    def record_observation(
        self, indicator_code, period_start, period_end, value, source_reference,
        country_code=None, frequency=None, retrieved_at=None, source_published_at=None, source_timezone=None,
        unit=None, currency_code=None, revision_label=None, raw_payload=None,
    ):
        start = _period(period_start, "period_start")
        end = _period(period_end, "period_end")
        if start > end:
            raise MacroRepositoryError("period_start must not be after period_end")
        number = _finite(value, "value")
        reference = str(source_reference or "").strip()
        if not reference:
            raise MacroRepositoryError("source_reference is required; provenance cannot be omitted")
        retrieved = _timestamp(retrieved_at, "retrieved_at", default_now=True)
        published = _timestamp(source_published_at, "source_published_at") if source_published_at is not None else None
        payload = {} if raw_payload is None else raw_payload
        try:
            raw_json = _canonical(payload)
        except (TypeError, ValueError) as exc:
            raise MacroRepositoryError("raw_payload must be JSON-serializable") from exc
        with self.database.connect() as conn:
            series = conn.execute(
                """SELECT * FROM macro_series WHERE indicator_code=?
                AND (? IS NULL OR country_code=?)
                AND (? IS NULL OR frequency=?) ORDER BY country_code,frequency""",
                (indicator_code, country_code, country_code, frequency, frequency)
            ).fetchall()
            if not series:
                raise MacroRepositoryError(f"series is not registered: {indicator_code}")
            if len(series) != 1:
                raise MacroRepositoryError("indicator_code resolves to multiple series; pass country_code and frequency")
            series = series[0]
            if series["source_status"] == "disabled":
                raise MacroRepositoryError("cannot ingest observations into a disabled series")
            _validate_period_bounds(start, end, series["frequency"])
            tz = _timezone(source_timezone or series["source_timezone"])
            if unit is not None and str(unit).strip() != series["unit"]:
                raise MacroRepositoryError("observation unit conflicts with registered series unit")
            if currency_code is not None and series["currency_code"] and currency_code != series["currency_code"]:
                raise MacroRepositoryError("observation currency conflicts with registered series currency")
            if series["frequency"] not in ("irregular",) and not series["frequency"]:
                raise MacroRepositoryError("registered series frequency is invalid")
            digest_input = {
                "indicator_code": indicator_code, "period_start": start,
                "period_end": end, "value": number, "unit": series["unit"],
                "currency_code": currency_code or series["currency_code"],
                "source_reference": reference, "source_published_at": published,
                "raw_payload": payload,
            }
            data_hash = hashlib.sha256(_canonical(digest_input).encode("utf-8")).hexdigest()
            observation_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc).isoformat()
            cur = conn.execute(
                """INSERT OR IGNORE INTO macro_observations(
                    observation_id,series_id,period_start,period_end,value,frequency,
                    unit,currency_code,source_reference,source_published_at,
                    retrieved_at,source_timezone,revision_label,raw_payload_json,
                    data_hash,created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (observation_id, series["series_id"], start, end, number,
                 series["frequency"], series["unit"],
                 currency_code or series["currency_code"], reference, published,
                 retrieved, tz, revision_label, raw_json, data_hash, now),
            )
            if cur.rowcount == 0:
                row = conn.execute(
                    """SELECT observation_id FROM macro_observations
                    WHERE series_id=? AND period_start=? AND period_end=? AND data_hash=?""",
                    (series["series_id"], start, end, data_hash),
                ).fetchone()
                return {"status": "duplicate", "observation_id": row["observation_id"], "data_hash": data_hash}
        return {"status": "stored", "observation_id": observation_id, "data_hash": data_hash}

    def record_release(
        self, release_code, release_name, scheduled_at, source_reference,
        retrieved_at=None, series_code=None, country_code=None, actual_published_at=None,
        source_timezone="UTC", status="scheduled", raw_payload=None,
    ):
        code = str(release_code or "").strip()
        name = str(release_name or "").strip()
        reference = str(source_reference or "").strip()
        if not code or not name or not reference:
            raise MacroRepositoryError("release_code, release_name and source_reference are required")
        tz = _timezone(source_timezone)
        scheduled = _timestamp(scheduled_at, "scheduled_at")
        actual = _timestamp(actual_published_at, "actual_published_at") if actual_published_at is not None else None
        retrieved = _timestamp(retrieved_at, "retrieved_at", default_now=True)
        status = str(status).lower()
        if status not in ("scheduled", "released", "delayed", "cancelled", "unknown"):
            raise MacroRepositoryError("invalid release status")
        with self.database.connect() as conn:
            series_id = None
            if series_code:
                rows = conn.execute(
                    "SELECT series_id FROM macro_series WHERE indicator_code=? AND (? IS NULL OR country_code=?)",
                    (series_code, country_code, country_code)
                ).fetchall()
                if len(rows) != 1:
                    raise MacroRepositoryError(f"series_code must resolve to exactly one registered series: {series_code}")
                series_id = rows[0]["series_id"]
            release_id = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO macro_release_calendar(
                    release_id,series_id,release_code,release_name,scheduled_at,
                    actual_published_at,retrieved_at,source_timezone,status,
                    source_reference,raw_payload_json,created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (release_id, series_id, code, name, scheduled, actual, retrieved,
                 tz, status, reference, _canonical(raw_payload or {}),
                 datetime.now(timezone.utc).isoformat()),
            )
        return {"status": "stored", "release_id": release_id}

    def observations(self, indicator_code, country_code=None, limit=10000):
        if isinstance(limit, bool) or int(limit) < 1:
            raise MacroRepositoryError("limit must be positive")
        rows = self.database.execute(
            """SELECT o.*,s.indicator_code,s.country_code
            FROM macro_observations o JOIN macro_series s ON s.series_id=o.series_id
            WHERE s.indicator_code=? AND (? IS NULL OR s.country_code=?)
            ORDER BY o.period_end,o.retrieved_at LIMIT ?""",
            (indicator_code, country_code, country_code, int(limit)),
        )
        return rows

    def coverage_report(self):
        return self.database.execute(
            """SELECT s.indicator_code,s.display_name,s.category,s.country_code,
            s.frequency,s.unit,s.source_status,COUNT(o.observation_id) AS observation_count,
            MIN(o.period_start) AS first_period,MAX(o.period_end) AS last_period,
            MAX(o.retrieved_at) AS last_retrieved_at
            FROM macro_series s LEFT JOIN macro_observations o ON o.series_id=s.series_id
            GROUP BY s.series_id ORDER BY s.category,s.indicator_code"""
        )

    def awaiting_sources(self):
        return self.database.execute(
            """SELECT indicator_code,display_name,category,country_code,frequency,
            source_id,source_name,source_url,source_status
            FROM macro_series WHERE source_status='awaiting_source'
            ORDER BY category,indicator_code"""
        )

    def persist_transmission_analysis(self, result, provenance):
        required = ("shock_series_code", "target_series_code", "frequency",
                    "max_lag", "sample_count")
        if not isinstance(result, dict) or any(k not in result for k in required):
            raise MacroRepositoryError("transmission result is missing required fields")
        if int(result["sample_count"]) < 2 or int(result["max_lag"]) < 0:
            raise MacroRepositoryError("invalid transmission sample or lag")
        analysis_id = str(uuid.uuid4())
        with self.database.connect() as conn:
            conn.execute(
                """INSERT INTO macro_transmission_analyses(
                    analysis_id,shock_series_code,target_series_code,
                    capital_flow_series_code,frequency,max_lag,sample_count,
                    method,result_json,provenance_json,causality_claimed,created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,0,?)""",
                (analysis_id, result["shock_series_code"], result["target_series_code"],
                 result.get("capital_flow_series_code"), result["frequency"],
                 int(result["max_lag"]), int(result["sample_count"]),
                 result.get("method", "lagged_pearson_association"),
                 _canonical(result), _canonical(provenance),
                 datetime.now(timezone.utc).isoformat()),
            )
        return analysis_id

    def health_check(self):
        required = ("macro_series", "macro_observations",
                    "macro_release_calendar", "macro_transmission_analyses")
        with self.database.connect() as conn:
            existing = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        missing = [name for name in required if name not in existing]
        return {"ok": not missing, "missing_tables": missing,
                "awaiting_source_count": len(self.awaiting_sources()) if not missing else None}
