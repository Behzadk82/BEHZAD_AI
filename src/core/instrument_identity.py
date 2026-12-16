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
                    instrument_type=CASE WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.instrument_type ELSE COALESCE(excluded.instrument_type, instrument_identity_registry.instrument_type) END,
                    canonical_symbol=CASE WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.canonical_symbol ELSE COALESCE(excluded.canonical_symbol, instrument_identity_registry.canonical_symbol) END,
                    canonical_name=CASE WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.canonical_name ELSE COALESCE(excluded.canonical_name, instrument_identity_registry.canonical_name) END,
                    exchange_code=CASE WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.exchange_code ELSE COALESCE(excluded.exchange_code, instrument_identity_registry.exchange_code) END,
                    country_code=CASE WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.country_code ELSE COALESCE(excluded.country_code, instrument_identity_registry.country_code) END,
                    currency_code=CASE WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.currency_code ELSE COALESCE(excluded.currency_code, instrument_identity_registry.currency_code) END,
                    identity_status=CASE
                        WHEN instrument_identity_registry.identity_status='verified'
                             AND excluded.identity_status='provisional'
                        THEN instrument_identity_registry.identity_status
                        ELSE excluded.identity_status
                    END,
                    evidence_json=CASE
                        WHEN instrument_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN instrument_identity_registry.evidence_json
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
                    canonical_name=CASE WHEN company_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN company_identity_registry.canonical_name ELSE COALESCE(excluded.canonical_name, company_identity_registry.canonical_name) END,
                    national_id=CASE WHEN company_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN company_identity_registry.national_id ELSE COALESCE(excluded.national_id, company_identity_registry.national_id) END,
                    registration_id=CASE WHEN company_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN company_identity_registry.registration_id ELSE COALESCE(excluded.registration_id, company_identity_registry.registration_id) END,
                    country_code=CASE WHEN company_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN company_identity_registry.country_code ELSE COALESCE(excluded.country_code, company_identity_registry.country_code) END,
                    identity_status=CASE
                        WHEN company_identity_registry.identity_status='verified'
                             AND excluded.identity_status='provisional'
                        THEN company_identity_registry.identity_status
                        ELSE excluded.identity_status
                    END,
                    evidence_json=CASE
                        WHEN company_identity_registry.identity_status='verified' AND excluded.identity_status='provisional' THEN company_identity_registry.evidence_json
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
            source_symbol_candidates = []
            if namespace == "tsetmc_symbol":
                table_exists = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='instruments'"
                ).fetchone()
                if table_exists:
                    source_symbol_candidates = sorted({
                        row["instrument_id"] for row in conn.execute(
                            """SELECT instrument_id FROM instruments
                               WHERE source_id='tsetmc_cdn_unofficial' AND symbol=?""",
                            (alias_value,),
                        )
                    })
            source_ambiguity = len(source_symbol_candidates) > 1
            if source_ambiguity:
                ids = source_symbol_candidates
                result = None
                status = "ambiguous"
                resolved_id = None
            elif len(ids) == 1:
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
                _json(ids), _json({
                    "candidate_count": len(ids),
                    "source_registry_ambiguity": source_ambiguity,
                }), _now()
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

    def reconcile_from_instruments(
        self, *, apply=False, backup_dir=None,
        tsetmc_source_ids=("tsetmc_cdn_unofficial",),
    ):
        """Reconcile the identity registry from existing instrument rows only.

        No issuer links, exchange/country/currency codes, or instrument types
        are inferred. TSETMC symbol aliases are created only when unique.
        Applying changes requires a pre-change SQLite backup.
        """
        if not isinstance(apply, bool):
            raise IdentityError("apply must be boolean")
        if apply and not backup_dir:
            raise IdentityError("backup_dir is required when apply=True")

        backup_path = None
        if apply:
            from src.core.database import Database
            backup_path = str(Database(self.database_path).backup(backup_dir))

        with self._connect() as conn:
            tables = {
                row["name"] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            if "instruments" not in tables:
                raise IdentityError("Central instruments table is missing")
            rows = conn.execute("""
                SELECT instrument_id, symbol, name, instrument_type, source_id
                FROM instruments
                ORDER BY instrument_id
            """).fetchall()

            existing_ids = {
                row["instrument_id"] for row in conn.execute(
                    "SELECT instrument_id FROM instrument_identity_registry"
                )
            }
            existing_aliases = {
                (row["namespace"], row["alias_value"]): row["instrument_id"]
                for row in conn.execute("""
                    SELECT namespace, alias_value, instrument_id
                    FROM instrument_identity_aliases
                """)
            }

            tsetmc_ids = set(tsetmc_source_ids)
            symbol_owners = {}
            for row in rows:
                if row["source_id"] in tsetmc_ids and row["symbol"]:
                    symbol_owners.setdefault(row["symbol"].strip(), []).append(
                        row["instrument_id"]
                    )

            planned_aliases = []
            ambiguous_symbols = []
            ambiguous_existing_symbol_aliases = []
            alias_conflicts = []
            for symbol, owners in symbol_owners.items():
                if len(owners) > 1:
                    existing_owner = existing_aliases.get(("tsetmc_symbol", symbol))
                    if existing_owner:
                        ambiguous_existing_symbol_aliases.append({
                            "symbol": symbol,
                            "existing_instrument_id": existing_owner,
                            "candidate_instrument_ids": sorted(owners),
                            "resolution": "manual_review_required",
                        })
            for row in rows:
                instrument_id = str(row["instrument_id"])
                if row["source_id"] not in tsetmc_ids:
                    continue

                candidates = [
                    ("tsetmc_ins_code", instrument_id, "instrument_id"),
                ]
                symbol = (row["symbol"] or "").strip()
                if symbol and len(symbol_owners.get(symbol, [])) == 1:
                    candidates.append(("tsetmc_symbol", symbol, "symbol"))
                elif symbol and len(symbol_owners.get(symbol, [])) > 1:
                    ambiguous_symbols.append({
                        "symbol": symbol,
                        "instrument_ids": sorted(symbol_owners[symbol]),
                    })

                for namespace, value, alias_kind in candidates:
                    owner = existing_aliases.get((namespace, value))
                    if owner and owner != instrument_id:
                        alias_conflicts.append({
                            "namespace": namespace,
                            "alias_value": value,
                            "existing_instrument_id": owner,
                            "candidate_instrument_id": instrument_id,
                        })
                    elif not owner:
                        planned_aliases.append({
                            "instrument_id": instrument_id,
                            "namespace": namespace,
                            "alias_value": value,
                            "alias_kind": alias_kind,
                            "source_id": row["source_id"],
                        })

            eligible_rows = [
                row for row in rows if row["source_id"] in tsetmc_ids
            ]
            new_registry_rows = sum(
                1 for row in eligible_rows
                if row["instrument_id"] not in existing_ids
            )
            applied_registry_rows = 0
            applied_aliases = 0

            if apply:
                now = _now()
                for row in eligible_rows:
                    instrument_id = str(row["instrument_id"])
                    evidence = _json({
                        "source_table": "instruments",
                        "source_id": row["source_id"],
                        "reconciliation": "source-backed provisional identity",
                    })
                    cursor = conn.execute("""
                        INSERT INTO instrument_identity_registry(
                            instrument_id, instrument_type, canonical_symbol,
                            canonical_name, exchange_code, country_code,
                            currency_code, identity_status, evidence_json,
                            created_at, updated_at
                        ) VALUES(?,?,?,?,NULL,NULL,NULL,'provisional',?,?,?)
                        ON CONFLICT(instrument_id) DO UPDATE SET
                            instrument_type=CASE WHEN instrument_identity_registry.identity_status='verified' THEN instrument_identity_registry.instrument_type ELSE COALESCE(excluded.instrument_type, instrument_identity_registry.instrument_type) END,
                            canonical_symbol=CASE WHEN instrument_identity_registry.identity_status='verified' THEN instrument_identity_registry.canonical_symbol ELSE COALESCE(excluded.canonical_symbol, instrument_identity_registry.canonical_symbol) END,
                            canonical_name=CASE WHEN instrument_identity_registry.identity_status='verified' THEN instrument_identity_registry.canonical_name ELSE COALESCE(excluded.canonical_name, instrument_identity_registry.canonical_name) END,
                            identity_status=CASE
                                WHEN instrument_identity_registry.identity_status='verified'
                                THEN 'verified'
                                ELSE instrument_identity_registry.identity_status
                            END,
                            updated_at=excluded.updated_at
                    """, (
                        instrument_id, row["instrument_type"], row["symbol"],
                        row["name"], evidence, now, now
                    ))
                    if cursor.rowcount:
                        applied_registry_rows += 1

                for alias in planned_aliases:
                    cursor = conn.execute("""
                        INSERT OR IGNORE INTO instrument_identity_aliases(
                            instrument_id, namespace, alias_value,
                            evidence_json, created_at
                        ) VALUES(?,?,?,?,?)
                    """, (
                        alias["instrument_id"], alias["namespace"],
                        alias["alias_value"],
                        _json({
                            "source_id": alias["source_id"],
                            "source_table": "instruments",
                            "alias_kind": alias["alias_kind"],
                        }),
                        now,
                    ))
                    if cursor.rowcount:
                        applied_aliases += 1

        return {
            "status": "APPLIED" if apply else "DRY_RUN",
            "records_scanned": len(rows),
            "eligible_tsetmc_records": len(eligible_rows),
            "skipped_other_source_records": len(rows) - len(eligible_rows),
            "new_registry_rows": new_registry_rows,
            "registry_rows_after": len(existing_ids) + (
                new_registry_rows if apply else 0
            ),
            "planned_tsetmc_aliases": len(planned_aliases),
            "applied_tsetmc_aliases": applied_aliases,
            "ambiguous_symbol_values": len({
                item["symbol"] for item in ambiguous_symbols
            }),
            "ambiguous_symbols": ambiguous_symbols,
            "ambiguous_existing_symbol_aliases": ambiguous_existing_symbol_aliases,
            "alias_conflicts": alias_conflicts,
            "company_links_created": 0,
            "instrument_type_inferred": False,
            "exchange_country_currency_inferred": False,
            "synthetic_data_used": False,
            "backup_path": backup_path,
        }
