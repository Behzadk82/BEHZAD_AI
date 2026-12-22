#!/usr/bin/env python3
"""Read-only DB-02 identity coverage; --apply performs backed-up registry reconciliation only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import load_settings
from src.core.database import Database
from src.core.instrument_identity import InstrumentIdentityService


TSETMC_SOURCE = "tsetmc_cdn_unofficial"


def identity_coverage(database: Database, source_id: str = TSETMC_SOURCE) -> dict:
    """Return source-backed identity completeness without mutating SQLite."""
    with database.connect() as conn:
        source_rows = conn.execute(
            "SELECT instrument_id,symbol,name,isin,instrument_type,status "
            "FROM instruments WHERE source_id=? ORDER BY instrument_id",
            (source_id,),
        ).fetchall()
        counts = {
            "target_instruments": len(source_rows),
            "missing_symbol": 0,
            "missing_company_name": 0,
            "missing_isin": 0,
            "missing_instrument_type": 0,
            "unknown_activity_status": 0,
        }
        for row in source_rows:
            for field, column in (
                ("missing_symbol", "symbol"),
                ("missing_company_name", "name"),
                ("missing_isin", "isin"),
                ("missing_instrument_type", "instrument_type"),
            ):
                if row[column] is None or not str(row[column]).strip():
                    counts[field] += 1
            if row["status"] is None or str(row["status"]).strip().lower() in ("", "unknown"):
                counts["unknown_activity_status"] += 1

        counts["registry_rows"] = int(conn.execute(
            "SELECT COUNT(*) FROM instrument_identity_registry r "
            "JOIN instruments i ON i.instrument_id=r.instrument_id "
            "WHERE i.source_id=?", (source_id,)
        ).fetchone()[0])
        counts["registry_verified_rows"] = int(conn.execute(
            "SELECT COUNT(*) FROM instrument_identity_registry r "
            "JOIN instruments i ON i.instrument_id=r.instrument_id "
            "WHERE i.source_id=? AND r.identity_status='verified'", (source_id,)
        ).fetchone()[0])
        counts["registry_unverified_rows"] = (
            counts["registry_rows"] - counts["registry_verified_rows"]
        )
        counts["alias_rows"] = int(conn.execute(
            "SELECT COUNT(*) FROM instrument_identity_aliases a "
            "JOIN instruments i ON i.instrument_id=a.instrument_id "
            "WHERE i.source_id=?", (source_id,)
        ).fetchone()[0])
        counts["company_rows"] = int(conn.execute(
            "SELECT COUNT(DISTINCT l.company_id) FROM instrument_company_links l "
            "JOIN instruments i ON i.instrument_id=l.instrument_id "
            "WHERE i.source_id=?", (source_id,)
        ).fetchone()[0])
        counts["instrument_company_links"] = int(conn.execute(
            "SELECT COUNT(*) FROM instrument_company_links l "
            "JOIN instruments i ON i.instrument_id=l.instrument_id "
            "WHERE i.source_id=?", (source_id,)
        ).fetchone()[0])
        counts["ambiguous_symbol_values"] = int(conn.execute(
            "SELECT COUNT(*) FROM (SELECT symbol FROM instruments "
            "WHERE source_id=? AND symbol IS NOT NULL AND TRIM(symbol)<>'' "
            "GROUP BY symbol HAVING COUNT(DISTINCT instrument_id)>1)",
            (source_id,),
        ).fetchone()[0])
        counts["ambiguous_isin_values"] = int(conn.execute(
            "SELECT COUNT(*) FROM (SELECT UPPER(TRIM(isin)) AS normalized_isin "
            "FROM instruments WHERE source_id=? AND isin IS NOT NULL AND TRIM(isin)<>'' "
            "GROUP BY UPPER(TRIM(isin)) HAVING COUNT(DISTINCT instrument_id)>1)",
            (source_id,),
        ).fetchone()[0])
        counts["source_id"] = source_id
        counts["read_only"] = True
        counts["synthetic_data_used"] = False
        return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=None)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument(
        "--apply", action="store_true",
        help="Create a verified SQLite backup and reconcile source-backed identity rows and unique aliases.",
    )
    args = parser.parse_args()
    settings = load_settings(args.project_root)
    db_path = (args.database or settings.database_path).expanduser().resolve()
    if not db_path.is_file():
        parser.error(f"Existing central SQLite database not found: {db_path}")
    database = Database(db_path, settings.busy_timeout_ms)
    before = identity_coverage(database)
    result = None
    if args.apply:
        identity = InstrumentIdentityService(db_path)
        backup_dir = (
            settings.project_root / "PROJECT_CONTROL" / "backups"
            / ("DB02_IDENTITY_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        )
        result = identity.reconcile_from_instruments(
            apply=True, backup_dir=backup_dir,
            tsetmc_source_ids=(TSETMC_SOURCE,),
        )
    after = identity_coverage(database) if args.apply else before
    output = {
        "package": "DB-02_IDENTITY_COVERAGE",
        "mode": "apply" if args.apply else "read_only",
        "before": before,
        "reconciliation": result,
        "after": after,
        "acceptance": "NOT_ACCEPTED_DATA_COVERAGE_REQUIRES_SOURCE_VERIFICATION",
    }
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
