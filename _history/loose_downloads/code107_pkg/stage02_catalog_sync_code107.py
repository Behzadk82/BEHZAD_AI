#!/usr/bin/env python3
"""Safely synchronize Stage 02 mother-reference mapping metadata to SQLite."""
from __future__ import annotations
import json
import shutil
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


def summarize_rows(rows):
    """Return a deterministic summary without collapsing reference IDs."""
    duplicate_map = defaultdict(list)
    status_counts = Counter()
    for row in rows:
        status_counts[str(row.get("implementation_status") or "unknown")] += 1
        key = row.get("implementation_key")
        if key:
            duplicate_map[str(key)].append(str(row.get("reference_id")))
    duplicates = {k: sorted(v) for k, v in sorted(duplicate_map.items()) if len(v) > 1}
    return {
        "reference_count": len(rows),
        "status_counts": dict(sorted(status_counts.items())),
        "unique_implementation_keys": len(duplicate_map),
        "duplicate_implementation_keys": duplicates,
    }


def _backup_database(db_path: Path, backup_path: Path):
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(backup_path))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()
    if not backup_path.is_file() or backup_path.stat().st_size == 0:
        raise RuntimeError("Database backup verification failed")


def _restore_database(db_path: Path, backup_path: Path):
    src = sqlite3.connect(str(backup_path))
    dst = sqlite3.connect(str(db_path))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()


def synchronize(project: str | Path):
    project = Path(project).resolve()
    db_path = project / "database" / "behzad_ai.sqlite3"
    if not db_path.is_file():
        raise FileNotFoundError(f"Central database not found: {db_path}")

    sys.path.insert(0, str(project))
    from src.indicators.registry import CATALOG, FUNCTIONS
    from src.indicators.mother_catalog import mother_catalog, register_mother_catalog

    source_refs = mother_catalog()
    if len(source_refs) != 222:
        raise RuntimeError(f"Unexpected mother catalog count: {len(source_refs)}; expected 222")

    with sqlite3.connect(str(db_path)) as con:
        con.row_factory = sqlite3.Row
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"Database integrity check failed before sync: {integrity}")
        fk_before = con.execute("PRAGMA foreign_key_check").fetchall()
        if fk_before:
            raise RuntimeError(f"Foreign-key errors before sync: {len(fk_before)}")
        exists = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mother_indicator_references'").fetchone()
        if not exists:
            raise RuntimeError("mother_indicator_references table is missing; refusing schema changes")
        before_ids = {r[0] for r in con.execute("SELECT reference_id FROM mother_indicator_references")}
        source_ids = {r["reference_id"] for r in source_refs}
        if before_ids != source_ids:
            missing = sorted(source_ids - before_ids)
            extra = sorted(before_ids - source_ids)
            raise RuntimeError(f"Reference identity mismatch; missing={missing}, extra={extra}; refusing sync")
        before_counts = {
            "mother_indicator_references": con.execute("SELECT COUNT(*) FROM mother_indicator_references").fetchone()[0],
            "indicator_definitions": con.execute("SELECT COUNT(*) FROM indicator_definitions").fetchone()[0],
            "mother_indicator_execution_registry": con.execute("SELECT COUNT(*) FROM mother_indicator_execution_registry").fetchone()[0],
            "schema_migrations": con.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone() else 0,
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = project / "database" / "backups" / f"pre_code107_catalog_sync_{stamp}.sqlite3"
    _backup_database(db_path, backup)

    try:
        with sqlite3.connect(str(db_path)) as con:
            con.execute("PRAGMA foreign_keys=ON")
            con.execute("BEGIN IMMEDIATE")
            register_mother_catalog(con, CATALOG)
            con.commit()
            con.row_factory = sqlite3.Row
            after_rows = [dict(r) for r in con.execute("SELECT reference_id, implementation_key, implementation_status FROM mother_indicator_references ORDER BY reference_id")]
            after_ids = {r["reference_id"] for r in after_rows}
            if after_ids != source_ids or len(after_rows) != 222:
                raise RuntimeError("Post-sync mother-reference identity/count verification failed")
            counts_after = {
                "mother_indicator_references": con.execute("SELECT COUNT(*) FROM mother_indicator_references").fetchone()[0],
                "indicator_definitions": con.execute("SELECT COUNT(*) FROM indicator_definitions").fetchone()[0],
                "mother_indicator_execution_registry": con.execute("SELECT COUNT(*) FROM mother_indicator_execution_registry").fetchone()[0],
                "schema_migrations": con.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone() else 0,
            }
            if counts_after != before_counts:
                raise RuntimeError(f"Protected table counts changed: before={before_counts}, after={counts_after}")
            bad_callable = [r for r in after_rows if r["implementation_status"] == "implemented" and str(r["implementation_key"] or "").upper() not in FUNCTIONS]
            if bad_callable:
                raise RuntimeError(f"Implemented references without callable functions: {bad_callable}")
            integrity_after = con.execute("PRAGMA integrity_check").fetchone()[0]
            fk_after = con.execute("PRAGMA foreign_key_check").fetchall()
            if integrity_after != "ok" or fk_after:
                raise RuntimeError(f"Post-sync database health failed: integrity={integrity_after}, fk={len(fk_after)}")
    except Exception:
        _restore_database(db_path, backup)
        raise

    summary = summarize_rows(after_rows)
    report = {
        "audit": "STAGE02_MOTHER_REFERENCE_DATABASE_SYNC_CODE107",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": str(project),
        "database": str(db_path),
        "backup": str(backup),
        "database_integrity": integrity_after,
        "foreign_key_errors": len(fk_after),
        "before_counts": before_counts,
        "after_counts": counts_after,
        "mother_reference_summary": summary,
        "source_registry_indicator_count": len(CATALOG),
        "callable_function_count": len(FUNCTIONS),
        "database_modified": True,
        "migration_added": False,
        "indicator_definitions_modified": False,
        "execution_registry_modified": False,
        "trading_signals": "NONE",
        "notes": [
            "All 222 reference IDs were preserved; no rows were deleted or merged.",
            "Duplicate VWMA and VOLUME_DELTA implementation keys remain shared mappings for distinct mother reference IDs.",
            "Iceberg Order Detection remains not_implemented because no validated real order-level iceberg detector is available; OHLCV is not substituted.",
        ],
    }
    reports = project / "reports"
    reports.mkdir(exist_ok=True)
    json_path = reports / f"STAGE02_CATALOG_SYNC_CODE107_{stamp}.json"
    txt_path = reports / f"STAGE02_CATALOG_SYNC_CODE107_{stamp}.txt"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    txt_path.write_text("\n".join(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, (dict,list)) else v}" for k,v in report.items()) + "\n", encoding="utf-8")
    report["json_report"] = str(json_path)
    report["text_report"] = str(txt_path)
    return report
