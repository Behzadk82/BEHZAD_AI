#!/usr/bin/env python3
"""Enrich existing TSETMC instrument identities from the provider's instrument-info endpoint.

No synthetic values are generated. Unknown fields remain unknown. --apply creates
and verifies a SQLite backup before persisting source payloads through DataService.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import load_settings
from src.core.database import Database
from src.data.providers import TsetmcProvider
from src.data.service import DataService


SOURCE_ID = TsetmcProvider.SOURCE_ID


def _unwrap(payload):
    if isinstance(payload, dict):
        for key in ("instrumentInfo", "instrumentinfo", "data", "result"):
            value = payload.get(key)
            if isinstance(value, dict):
                return value
            if isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict):
                return value[0]
    return payload


def _has_value(row, *keys):
    return any(row.get(key) not in (None, "") for key in keys)


def run(database: Database, service: DataService, provider: TsetmcProvider,
        *, limit: int, delay_seconds: float, apply: bool) -> dict:
    with database.connect() as conn:
        targets = conn.execute(
            """SELECT instrument_id,symbol,name,isin,market,instrument_type,status,active
               FROM instruments
               WHERE source_id=?
                 AND (isin IS NULL OR trim(isin)=''
                      OR instrument_type IS NULL OR trim(instrument_type)=''
                      OR status IS NULL OR lower(trim(status)) IN ('','unknown'))
               ORDER BY instrument_id LIMIT ?""",
            (SOURCE_ID, limit),
        ).fetchall()

    counts = {
        "targeted": len(targets), "fetched": 0, "persisted": 0,
        "not_found": 0, "invalid_payload": 0, "errors": 0,
        "isin_filled": 0, "instrument_type_filled": 0, "status_filled": 0,
    }
    failures = []
    for index, target in enumerate(targets):
        instrument_id = str(target["instrument_id"])
        try:
            payload = _unwrap(provider.instrument_info(instrument_id))
            counts["fetched"] += 1
            if not isinstance(payload, dict) or not payload:
                counts["not_found"] += 1
                continue

            # Preserve the already-registered stable key and known source values.
            merged = dict(payload)
            merged.setdefault("insCode", instrument_id)
            for column, aliases in (
                ("symbol", ("lva", "lVa", "LVA", "lVal18AFC", "symbol", "ticker")),
                ("name", ("lvc", "lVc", "LVC", "lVal30", "name", "companyName")),
                ("isin", ("cIsin", "isin", "ISIN")),
                ("market", ("flowTitle", "market", "marketName", "marketCode")),
                ("instrument_type", ("instrumentType", "type")),
                ("status", ("status", "statusTitle", "instrumentState", "state")),
            ):
                if not _has_value(merged, *aliases) and target[column] not in (None, ""):
                    merged[aliases[0]] = target[column]

            if not _has_value(merged, "lva", "lVa", "LVA", "lVal18AFC", "symbol", "ticker"):
                counts["invalid_payload"] += 1
                failures.append({"instrument_id": instrument_id, "error": "symbol_missing_in_source_and_database"})
                continue

            if apply:
                ok, detail = service._upsert_instrument(merged, SOURCE_ID)
                if not ok:
                    counts["errors"] += 1
                    failures.append({"instrument_id": instrument_id, "error": str(detail)})
                    continue
                counts["persisted"] += 1

            counts["isin_filled"] += int(
                target["isin"] in (None, "") and _has_value(merged, "cIsin", "isin", "ISIN")
            )
            counts["instrument_type_filled"] += int(
                target["instrument_type"] in (None, "") and _has_value(merged, "instrumentType", "type")
            )
            counts["status_filled"] += int(
                target["status"] in (None, "", "unknown") and _has_value(merged, "status", "statusTitle", "instrumentState", "state")
            )
        except Exception as exc:
            counts["errors"] += 1
            failures.append({"instrument_id": instrument_id, "error": str(exc)[:500]})
        if delay_seconds and index + 1 < len(targets):
            time.sleep(delay_seconds)

    return {
        "package": "DB-02_TSETMC_IDENTITY_ENRICHMENT",
        "source_id": SOURCE_ID,
        "mode": "apply" if apply else "dry_run",
        "counts": counts,
        "failures": failures,
        "synthetic_data_used": False,
        "unresolved_fields_remain_null": True,
        "acceptance": "NOT_ACCEPTED_REQUIRES_FULL_SOURCE_COVERAGE" if counts["targeted"] else "NO_TARGETS",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--delay-seconds", type=float, default=0.25)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--database", type=Path)
    args = parser.parse_args()
    if args.limit <= 0 or args.delay_seconds < 0:
        parser.error("--limit must be positive and --delay-seconds cannot be negative")

    settings = load_settings()
    db_path = (args.database or settings.database_path).expanduser().resolve()
    if not db_path.is_file():
        parser.error(f"Existing central SQLite database not found: {db_path}")
    database = Database(db_path, settings.busy_timeout_ms)
    if args.apply:
        backup_dir = (
            settings.project_root / "PROJECT_CONTROL" / "backups"
            / ("DB02_TSETMC_IDENTITY_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        )
        backup = database.backup(backup_dir)
        if not Path(backup).is_file():
            raise RuntimeError("Pre-enrichment SQLite backup was not created")
    service = DataService(db=database)
    result = run(
        database, service, service.tsetmc,
        limit=args.limit, delay_seconds=args.delay_seconds, apply=args.apply,
    )
    if args.apply:
        result["backup_path"] = str(backup)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result["counts"]["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
