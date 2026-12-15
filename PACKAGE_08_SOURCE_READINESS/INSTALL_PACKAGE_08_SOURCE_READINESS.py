#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, traceback
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.resolve()
PAYLOAD = HERE / "PACKAGE_08_PAYLOAD"
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
BACKUP = ROOT / "PROJECT_CONTROL" / "backups" / f"pre_stage08_source_readiness_{STAMP}"
REPORT = ROOT / "PROJECT_CONTROL" / "STAGE08_SOURCE_READINESS_REPORT.json"
DB = ROOT / "database" / "behzad_ai.sqlite3"


def main() -> int:
    result = {"package": "PACKAGE_08_SOURCE_READINESS", "stage": 8,
              "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "project_root": str(ROOT), "database_path": str(DB),
              "database_modified": False, "migrations_added": False,
              "files_installed": [], "files_backed_up": [], "steps": {},
              "errors": [], "stage_status": "IN_PROGRESS"}
    originals = {}
    try:
        if not (ROOT / "src" / "core" / "database.py").is_file():
            raise RuntimeError("Installer must be extracted directly under BEHZAD_AI.")
        if not DB.is_file():
            raise RuntimeError(f"Central SQLite database not found: {DB}")
        if not PAYLOAD.is_dir():
            raise RuntimeError("PACKAGE_08_PAYLOAD is missing.")
        manifest_path = HERE / "PACKAGE_08_SOURCE_READINESS_MANIFEST.json"
        if not manifest_path.is_file():
            raise RuntimeError("Package integrity manifest is missing.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest.get("files", []):
            target = (HERE / entry["path"]).resolve()
            if HERE.resolve() not in target.parents or not target.is_file():
                raise RuntimeError(f"Manifest file missing or unsafe: {entry.get('path')}")
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if digest != entry["sha256"]:
                raise RuntimeError(f"Package integrity mismatch: {entry['path']}")
        result["package_integrity"] = {"status": "PASS", "verified_files": len(manifest.get("files", []))}
        result["steps"]["package_integrity"] = "PASS"
        BACKUP.mkdir(parents=True, exist_ok=False)
        sys.path.insert(0, str(ROOT))
        from src.core.database import Database
        db = Database(DB)
        health = db.health_check()
        if not health.get("ok"):
            raise RuntimeError(f"Central database health check failed: {health}")
        result["database_health_before"] = health
        backup_db = db.backup(BACKUP / "database")
        result["database_backup"] = str(backup_db)
        result["steps"]["database_backup"] = "PASS"

        for source in sorted(PAYLOAD.rglob("*")):
            if not source.is_file():
                continue
            rel = source.relative_to(PAYLOAD)
            destination = ROOT / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                backup_file = BACKUP / "files" / rel
                backup_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(destination, backup_file)
                originals[destination] = backup_file
                result["files_backed_up"].append(rel.as_posix())
            else:
                originals[destination] = None
            shutil.copy2(source, destination)
            result["files_installed"].append(rel.as_posix())
        result["steps"]["payload_install"] = "PASS"

        tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"market_observations", "quant_ai_sentiment_artifacts"}
        result["required_tables"] = {name: name in tables for name in sorted(required)}
        if not required.issubset(tables):
            raise RuntimeError("Required Stage 08 tables are missing; no migration was applied.")
        result["steps"]["central_database_contract"] = "PASS"

        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join([str(ROOT), str(ROOT / "tests"), str(ROOT / "src"), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
        test_files = [ROOT / "tests" / name for name in (
            "test_stage08_ai_ecosystem.py", "test_stage08_unified.py",
            "test_stage08_project_integration.py", "test_stage08_source_readiness.py")]
        if not all(path.is_file() for path in test_files):
            raise RuntimeError("One or more Stage 08 test files are missing.")
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", *map(str, test_files)],
                              cwd=ROOT, env=env, text=True, capture_output=True)
        result["tests"] = {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
        if proc.returncode:
            raise RuntimeError("Stage 08 test suite failed.")
        result["steps"]["unit_and_integration_tests"] = "PASS"

        from src.ai_ecosystem.source_readiness import Stage08SourceReadinessProfiler
        readiness = Stage08SourceReadinessProfiler(str(DB)).profile()
        result["source_readiness"] = readiness
        if readiness.get("status") == "DATABASE_UNHEALTHY":
            raise RuntimeError("Read-only source profiler reported an unhealthy database.")
        result["steps"]["read_only_source_profile"] = "PASS"
        result["source_acceptance"] = ("AWAITING_SOURCE" if readiness.get("observation_count") == 0
                                        else "MAPPING_REVIEW_REQUIRED")
        result["infrastructure_acceptance"] = "AWAITING_INFRASTRUCTURE"
        result["stage_status"] = "IN_PROGRESS"
        result["database_modified"] = False
        result["migrations_added"] = False
        result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        result["steps"]["overall"] = "PASS_WITH_ACCEPTANCE_GATES_OPEN"
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("PACKAGE_08_SOURCE_READINESS: PASS")
        print("BACKUP:", BACKUP)
        print("REPORT:", REPORT)
        print("TESTS:", proc.stdout.strip())
        print("MARKET_OBSERVATIONS:", readiness.get("observation_count"))
        print("SOURCE_ACCEPTANCE:", result["source_acceptance"])
        print("INFRASTRUCTURE_ACCEPTANCE: AWAITING_INFRASTRUCTURE")
        print("STAGE_STATUS: IN_PROGRESS")
        return 0
    except Exception as exc:
        result["errors"].append({"error": repr(exc), "traceback": traceback.format_exc()})
        for destination, backup_file in reversed(list(originals.items())):
            try:
                if backup_file is None:
                    destination.unlink(missing_ok=True)
                elif backup_file.exists():
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(backup_file, destination)
            except Exception as restore_exc:
                result["errors"].append({"restore_error": str(destination), "detail": repr(restore_exc)})
        result["rollback"] = "FILES_RESTORED"
        result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        try:
            REPORT.parent.mkdir(parents=True, exist_ok=True)
            REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        print("PACKAGE_08_SOURCE_READINESS: FAIL")
        print("ERROR:", repr(exc))
        print("ROLLBACK: FILES_RESTORED")
        print("REPORT:", REPORT)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
