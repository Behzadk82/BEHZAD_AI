from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone


class IdentityError(ValueError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise IdentityError(f"{field} is required")
    return value.strip()


def _json(value):
    return json.dumps(value or {}, ensure_ascii=False, sort_keys=True, default=str)


class InstrumentIdentityService:
    """
    Stable identity registry.
    External identifiers are aliases, never invented instrument identities.
    Ambiguous aliases are rejected instead of silently assigned.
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
            CREATE TABLE IF NOT EXISTS instrument_identity_registry (
                instrument_id TEXT PRIMARY KEY,
                instrument_type TEXT,
                canonical_symbol TEXT,
                canonical_name TEXT,
                exchange_code TEXT,
                country_code TEXT,
                currency_code TEXT,
                identity_status TEXT NOT NULL
                    CHECK(identity_status IN ('verified','provisional','inactive')),
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS instrument_identity_aliases (
                alias_id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_id TEXT NOT NULL,
                namespace TEXT NOT NULL,
                alias_value TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(namespace, alias_value),
                FOREIGN KEY(instrument_id)
                    REFERENCES instrument_identity_registry(instrument_id)
            );

            CREATE INDEX IF NOT EXISTS idx_identity_alias_lookup
            ON instrument_identity_aliases(namespace, alias_value);

            CREATE TABLE IF NOT EXISTS company_identity_registry (
                company_id TEXT PRIMARY KEY,
                canonical_name TEXT,
                national_id TEXT,
                registration_id TEXT,
                country_code TEXT,
                identity_status TEXT NOT NULL
                    CHECK(identity_status IN ('verified','provisional','inactive')),
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS instrument_company_links (
                link_id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_id TEXT NOT NULL,
                company_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                valid_from TEXT,
                valid_to TEXT,
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(instrument_id, company_id, relationship_type, valid_from),
                FOREIGN KEY(instrument_id)
                    REFERENCES instrument_identity_registry(instrument_id),
                FOREIGN KEY(company_id)
                    REFERENCES company_identity_registry(company_id)
            );

            CREATE TABLE IF NOT EXISTS identity_resolution_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                supplied_namespace TEXT,
                supplied_value TEXT,
                resolution_status TEXT NOT NULL,
                resolved_id TEXT,
                candidates_json TEXT NOT NULL,
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """)

    def register_instrument(
        self,
        instrument_id,
        *,
        instrument_type=None,
        canonical_symbol=None,
        canonical_name=None,
        exchange_code=None,
        country_code=None,
        currency_code=None,
        identity_status="provisional",
        evidence=None,
    ):
        instrument_id = _text(instrument_id, "instrument_id")
        if identity_status not in ("verified", "provisional", "inactive"):
            raise IdentityError("Invalid identity_status")
        now = _now()

        with self._connect() as conn:
            conn.execute("""
                INSERT INTO instrument_identity_registry (
                    instrument_id, instrument_type, canonical_symbol,
                    canonical_name, exchange_code, country_code,
                    currency_code, identity_status, evidence_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(instrument_id) DO UPDATE SET
                    instrument_type=COALESCE(excluded.instrument_type, instrument_identity_registry.instrument_type),
                    canonical_symbol=COALESCE(excluded.canonical_symbol, instrument_identity_registry.canonical_symbol),
                    canonical_name=COALESCE(excluded.canonical_name, instrument_identity_registry.canonical_name),
                    exchange_code=COALESCE(excluded.exchange_code, instrument_identity_registry.exchange_code),
                    country_code=COALESCE(excluded.country_code, instrument_identity_registry.country_code),
                    currency_code=COALESCE(excluded.currency_code, instrument_identity_registry.currency_code),
                    identity_status=CASE
                        WHEN instrument_identity_registry.identity_status='verified'
                             AND excluded.identity_status='provisional'
                        THEN instrument_identity_registry.identity_status
                        ELSE excluded.identity_status
                    END,
                    evidence_json=CASE
                        WHEN excluded.evidence_json='{}' THEN instrument_identity_registry.evidence_json
                        ELSE excluded.evidence_json
                    END,
                    updated_at=excluded.updated_at
            """, (
                instrument_id, instrument_type, canonical_symbol,
                canonical_name, exchange_code, country_code,
                currency_code, identity_status, _json(evidence), now, now
            ))
        return instrument_id

    def register_company(
        self,
        company_id,
        *,
        canonical_name=None,
        national_id=None,
        registration_id=None,
        country_code=None,
        identity_status="provisional",
        evidence=None,
    ):
        company_id = _text(company_id, "company_id")
        if identity_status not in ("verified", "provisional", "inactive"):
            raise IdentityError("Invalid identity_status")
        now = _now()

        with self._connect() as conn:
            conn.execute("""
                INSERT INTO company_identity_registry (
                    company_id, canonical_name, national_id, registration_id,
                    country_code, identity_status, evidence_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(company_id) DO UPDATE SET
                    canonical_name=COALESCE(excluded.canonical_name, company_identity_registry.canonical_name),
                    national_id=COALESCE(excluded.national_id, company_identity_registry.national_id),
                    registration_id=COALESCE(excluded.registration_id, company_identity_registry.registration_id),
                    country_code=COALESCE(excluded.country_code, company_identity_registry.country_code),
                    identity_status=CASE
                        WHEN company_identity_registry.identity_status='verified'
                             AND excluded.identity_status='provisional'
                        THEN company_identity_registry.identity_status
                        ELSE excluded.identity_status
                    END,
                    evidence_json=CASE
                        WHEN excluded.evidence_json='{}' THEN company_identity_registry.evidence_json
                        ELSE excluded.evidence_json
                    END,
                    updated_at=excluded.updated_at
            """, (
                company_id, canonical_name, national_id, registration_id,
                country_code, identity_status, _json(evidence), now, now
            ))
        return company_id

    def add_instrument_alias(self, instrument_id, namespace, alias_value, evidence=None):
        instrument_id = _text(instrument_id, "instrument_id")
        namespace = _text(namespace, "namespace")
        alias_value = _text(alias_value, "alias_value")

        with self._connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM instrument_identity_registry WHERE instrument_id=?",
                (instrument_id,)
            ).fetchone():
                raise IdentityError("Instrument identity does not exist")

            existing = conn.execute("""
                SELECT instrument_id FROM instrument_identity_aliases
                WHERE namespace=? AND alias_value=?
            """, (namespace, alias_value)).fetchone()

            if existing and existing["instrument_id"] != instrument_id:
                raise IdentityError("Alias already belongs to another instrument")

            conn.execute("""
                INSERT OR IGNORE INTO instrument_identity_aliases
                (instrument_id, namespace, alias_value, evidence_json, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (instrument_id, namespace, alias_value, _json(evidence), _now()))

        return True

    def link_company(
        self,
        instrument_id,
        company_id,
        *,
        relationship_type="issuer",
        valid_from=None,
        valid_to=None,
        evidence=None,
    ):
        instrument_id = _text(instrument_id, "instrument_id")
        company_id = _text(company_id, "company_id")
        relationship_type = _text(relationship_type, "relationship_type")

        with self._connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM instrument_identity_registry WHERE instrument_id=?",
                (instrument_id,)
            ).fetchone():
                raise IdentityError("Unknown instrument identity")
            if not conn.execute(
                "SELECT 1 FROM company_identity_registry WHERE company_id=?",
                (company_id,)
            ).fetchone():
                raise IdentityError("Unknown company identity")

            conn.execute("""
                INSERT OR IGNORE INTO instrument_company_links (
                    instrument_id, company_id, relationship_type,
                    valid_from, valid_to, evidence_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                instrument_id, company_id, relationship_type,
                valid_from, valid_to, _json(evidence), _now()
            ))
        return True

    def resolve_instrument(self, namespace, alias_value):
        namespace = _text(namespace, "namespace")
        alias_value = _text(alias_value, "alias_value")

        with self._connect() as conn:
            rows = conn.execute("""
                SELECT r.instrument_id, r.identity_status,
                       r.canonical_symbol, r.canonical_name,
                       a.namespace, a.alias_value
                FROM instrument_identity_aliases a
                JOIN instrument_identity_registry r
                  ON r.instrument_id=a.instrument_id
                WHERE a.namespace=? AND a.alias_value=?
            """, (namespace, alias_value)).fetchall()

            ids = sorted({row["instrument_id"] for row in rows})
            if len(ids) == 1:
                result = dict(rows[0])
                status = "resolved"
                resolved_id = ids[0]
            elif len(ids) == 0:
                result = None
                status = "unresolved"
                resolved_id = None
            else:
                result = None
                status = "ambiguous"
                resolved_id = None

            conn.execute("""
                INSERT INTO identity_resolution_audit (
                    entity_type, supplied_namespace, supplied_value,
                    resolution_status, resolved_id, candidates_json,
                    details_json, created_at
                ) VALUES ('instrument', ?, ?, ?, ?, ?, ?, ?)
            """, (
                namespace, alias_value, status, resolved_id,
                _json(ids), _json({"candidate_count": len(ids)}), _now()
            ))

            return {
                "status": status,
                "instrument_id": resolved_id,
                "instrument": result,
                "candidates": ids,
            }

    def get_instrument(self, instrument_id):
        with self._connect() as conn:
            row = conn.execute("""
                SELECT * FROM instrument_identity_registry WHERE instrument_id=?
            """, (instrument_id,)).fetchone()
            return dict(row) if row else None

    def get_company_links(self, instrument_id):
        with self._connect() as conn:
            return [
                dict(row) for row in conn.execute("""
                    SELECT * FROM instrument_company_links
                    WHERE instrument_id=? ORDER BY link_id
                """, (instrument_id,))
            ]
