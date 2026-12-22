import sqlite3, json, hashlib, shutil
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict, Counter

DB = Path("database/behzad_ai.sqlite3")
BACKUPS = Path("PROJECT_CONTROL/backups")
REPORTS = Path("PROJECT_CONTROL/DB_AUDITS")
BATCH = 3

def parse(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except Exception:
        return None

def js(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def value_key(v):
    if v is None or isinstance(v, (dict, list)):
        return None
    return str(v).strip()

def main(apply=False):
    if not DB.exists():
        raise SystemExit("DATABASE_NOT_FOUND")

    before = digest(DB)
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")

    batch = c.execute(
        "SELECT * FROM market_data_batches WHERE batch_id=?",
        (BATCH,)
    ).fetchone()
    if not batch:
        raise SystemExit("BATCH_NOT_FOUND")

    rows = c.execute("""
        SELECT record_id, instrument_id, symbol, dataset_type,
               observation_time, source_id, raw_json,
               normalized_json, quality_status
        FROM market_data_records
        WHERE batch_id=?
        ORDER BY record_id
    """, (BATCH,)).fetchall()

    mapping_counts = defaultdict(Counter)
    usable_examples = 0
    targets = []

    for r in rows:
        raw = parse(r["raw_json"])
        norm = parse(r["normalized_json"])

        if not isinstance(raw, dict) or not isinstance(norm, dict) or not norm:
            if isinstance(raw, dict) and (not isinstance(norm, dict) or not norm):
                targets.append(r)
            continue

        usable_examples += 1
        for rk, rv in raw.items():
            rvk = value_key(rv)
            if rvk is None or rvk == "":
                continue
            for nk, nv in norm.items():
                nvk = value_key(nv)
                if nvk is not None and nvk == rvk:
                    mapping_counts[rk][nk] += 1

    mapping = {}
    mapping_evidence = {}

    for raw_key, candidates in mapping_counts.items():
        ranked = candidates.most_common()
        if not ranked:
            continue
        top_key, top_count = ranked[0]
        second_count = ranked[1][1] if len(ranked) > 1 else 0
        if top_count >= 5 and top_count > second_count:
            mapping[raw_key] = top_key
            mapping_evidence[raw_key] = {
                "normalized_key": top_key,
                "matched_examples": top_count,
                "second_candidate_count": second_count
            }

    plans = []
    skipped = 0
    unmapped_counts = Counter()

    for r in targets:
        raw = parse(r["raw_json"])
        if not isinstance(raw, dict):
            skipped += 1
            continue

        normalized = {}
        unmapped = {}

        for raw_key, value in raw.items():
            if raw_key in mapping:
                target_key = mapping[raw_key]
                if value is not None:
                    normalized[target_key] = value
            elif value is not None:
                unmapped[raw_key] = value
                unmapped_counts[raw_key] += 1

        if not normalized:
            skipped += 1
            continue

        normalized["_source_metadata"] = {
            "normalization_version": "db04h_evidence_mapped_v1",
            "source_id": r["source_id"],
            "dataset_type": r["dataset_type"],
            "instrument_id": r["instrument_id"],
            "symbol": r["symbol"],
            "mapping_method": "exact_value_match_against_existing_normalized_records",
            "source_date_inferred": False,
            "observation_time_inferred": False,
            "timezone_inferred": False,
            "unmapped_source_fields_preserved": True
        }
        normalized["_unmapped_source_fields"] = unmapped

        plans.append((r["record_id"], js(normalized)))

    report = {
        "package": "DB-04H",
        "generated_at": datetime.now().astimezone().isoformat(),
        "mode": "apply" if apply else "dry_run",
        "batch_id": BATCH,
        "batch_records": len(rows),
        "existing_normalized_examples": usable_examples,
        "empty_normalized_targets": len(targets),
        "inferred_field_mappings": mapping_evidence,
        "mapping_count": len(mapping),
        "planned_updates": len(plans),
        "skipped_records": skipped,
        "unmapped_source_field_frequency": dict(unmapped_counts.most_common(100)),
        "date_inference": False,
        "observation_time_inference": False,
        "timezone_inference": False,
        "raw_json_modified": False,
        "schema_changes": False,
        "database_sha256_before": before
    }

    if not apply:
        report["status"] = "READY_FOR_APPLY" if plans else "NO_SAFE_UPDATES"
        report["database_changed"] = False
        REPORTS.mkdir(parents=True, exist_ok=True)
        path = REPORTS / "DB04H_DRY_RUN.json"
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        c.close()
        print("PACKAGE: DB-04H")
        print("STATUS:", report["status"])
        print("EXISTING_EXAMPLES:", usable_examples)
        print("EMPTY_TARGETS:", len(targets))
        print("INFERRED_MAPPINGS:", len(mapping))
        print("PLANNED_UPDATES:", len(plans))
        print("SKIPPED:", skipped)
        print("DATABASE_CHANGED: false")
        print("REPORT:", path)
        return

    if not plans:
        raise SystemExit("NO_SAFE_UPDATES")

    BACKUPS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    backup = BACKUPS / f"pre_db04h_{stamp}.sqlite3"

    dst = sqlite3.connect(str(backup))
    c.backup(dst)
    dst.close()
    backup_hash = digest(backup)

    updated = 0
    try:
        c.execute("BEGIN IMMEDIATE")

        for record_id, normalized_json in plans:
            cur = c.execute("""
                UPDATE market_data_records
                SET normalized_json=?
                WHERE record_id=?
                  AND batch_id=?
                  AND (normalized_json IS NULL OR normalized_json='' OR normalized_json='{}')
            """, (normalized_json, record_id, BATCH))
            updated += cur.rowcount

        integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
        fk = c.execute("PRAGMA foreign_key_check").fetchall()

        if integrity != "ok" or fk or updated != len(plans):
            raise RuntimeError("POST_APPLY_VALIDATION_FAILED")

        c.commit()
    except Exception:
        c.rollback()
        c.close()
        raise

    after = digest(DB)

    report.update({
        "status": "PASS",
        "mode": "apply",
        "updated_records": updated,
        "skipped_records": skipped,
        "backup_path": str(backup),
        "backup_sha256": backup_hash,
        "database_sha256_after": after,
        "database_changed": before != after,
        "integrity_check": integrity,
        "foreign_key_violations": len(fk),
        "quality_issues_resolved": 0,
        "observation_time_nulls_changed": 0
    })

    path = REPORTS / f"DB04H_APPLY_{stamp}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    c.close()

    print("PACKAGE: DB-04H")
    print("STATUS: PASS")
    print("UPDATED_RECORDS:", updated)
    print("SKIPPED_RECORDS:", skipped)
    print("BACKUP:", backup)
    print("INTEGRITY:", integrity)
    print("FOREIGN_KEY_VIOLATIONS:", len(fk))
    print("REPORT:", path)

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    main(args.apply)
