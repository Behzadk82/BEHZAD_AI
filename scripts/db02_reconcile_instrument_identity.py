#!/usr/bin/env python3
"""Safe, source-backed reconciliation of instruments into the identity registry.

Default mode is read-only. Applying changes requires an automatic SQLite backup.
No company/issuer links or unverified market attributes are inferred.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src.core.config import load_settings
from src.core.instrument_identity import InstrumentIdentityService


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=None)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--apply", action="store_true", help="Apply the reconciliation after creating a backup.")
    parser.add_argument("--backup-dir", type=Path, default=None)
    parser.add_argument(
        "--tsetmc-source-id", action="append", dest="tsetmc_source_ids",
        help="TSETMC source ID; may be supplied more than once.",
    )
    args = parser.parse_args()

    settings = load_settings(args.project_root)
    project_root = settings.project_root
    database_path = (args.database or settings.database_path).expanduser().resolve()
    if not database_path.is_file():
        parser.error(f"Existing central SQLite database not found: {database_path}")

    backup_dir = args.backup_dir or (
        project_root / "PROJECT_CONTROL" / "backups" / "pre_db02_identity_reconcile"
    )
    service = InstrumentIdentityService(database_path)
    result = service.reconcile_from_instruments(
        apply=args.apply,
        backup_dir=backup_dir if args.apply else None,
        tsetmc_source_ids=tuple(args.tsetmc_source_ids or ["tsetmc_cdn_unofficial"]),
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_dir = project_root / "PROJECT_CONTROL" / "DB_AUDITS"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"DB02_IDENTITY_RECONCILIATION_{stamp}.json"
    report = {
        "package": "DB-02",
        "database": str(database_path),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "database_modified": bool(args.apply),
        "backup_required_for_apply": True,
        "reconciliation": result,
    }
    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    temporary.replace(report_path)
    print(json.dumps({**report, "report_path": str(report_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
