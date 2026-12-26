import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from tools.release.package_builder import (
    MANIFEST_NAME, build_source_package, verify_source_package,
)
from tools.release.safe_installer import apply_install, plan_install, rollback_install
from tools.release.termux_preflight import run_preflight


def write(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_source_package_excludes_database_market_data_and_secrets(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/app.py", "print('source')\n")
    write(root, "tests/test_app.py", "def test_ok(): pass\n")
    write(root, "README.md", "BEHZAD_AI\n")
    write(root, "requirements.txt", "pytest\n")
    write(root, "PROJECT_CONTROL/MASTER_TASK_LIST.md", "1. exact master list\n")
    write(root, "PROJECT_CONTROL/TRANSFER/SNAPSHOTS/BEHZAD_AI_FULL.age.part000", "encrypted snapshot fragment")
    write(root, "PROJECT_CONTROL/TRANSFER/TRANSFER_MANIFEST.txt", "transfer metadata")
    write(root, "database/behzad_ai.db", "not a real database")
    write(root, "data/raw/market.json", '{"secret":"market"}')
    write(root, ".env", "API_KEY=never-package")
    write(root, "frontend/node_modules/lib/index.js", "vendor")
    package = tmp_path / "release" / "source.zip"

    result = build_source_package(root, package, package_version="24.0")
    assert result["status"] == "BUILT_AND_VERIFIED"
    assert result["verification"]["status"] == "PASS"
    assert result["manifest"]["operational_database_included"] is False
    assert result["manifest"]["market_data_included"] is False
    assert result["manifest"]["master_task_list_sha256"]
    with ZipFile(package) as archive:
        names = archive.namelist()
    assert "src/app.py" in names
    assert "PROJECT_CONTROL/MASTER_TASK_LIST.md" in names
    assert MANIFEST_NAME in names
    assert not any(name.startswith("PROJECT_CONTROL/TRANSFER/") for name in names)
    assert not any(".age" in name.lower() or (
        ".part" in name.lower() and name.lower().rsplit(".part", 1)[-1].isdigit()
    ) for name in names)
    assert not any("database/" in name or "data/" in name or "node_modules/" in name for name in names)
    assert ".env" not in names
    assert verify_source_package(package)["status"] == "PASS"


def test_package_verifier_detects_tampering_and_forbidden_entries(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/app.py", "print('safe')\n")
    package = tmp_path / "source.zip"
    build_source_package(root, package)
    tampered = tmp_path / "tampered.zip"
    with ZipFile(package) as source, ZipFile(tampered, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "src/app.py":
                data = b"changed"
            target.writestr(name, data)
    with pytest.raises(ValueError, match="integrity mismatch"):
        verify_source_package(tampered)


def test_installer_dry_run_preserves_local_differences_and_master_list(tmp_path):
    package_root = tmp_path / "package-root"
    package_root.mkdir()
    write(package_root, "src/existing.py", "package version\n")
    write(package_root, "src/new.py", "new source\n")
    write(package_root, "PROJECT_CONTROL/MASTER_TASK_LIST.md", "package master\n")
    package = tmp_path / "package.zip"
    build_source_package(package_root, package)

    target = tmp_path / "target"
    target.mkdir()
    write(target, "src/existing.py", "local edits\n")
    write(target, "PROJECT_CONTROL/MASTER_TASK_LIST.md", "local canonical master\n")
    write(target, "database/behzad_ai.db", "protected-db-bytes")
    plan = plan_install(package, target)
    assert plan["status"] == "DRY_RUN_PLAN"
    assert plan["files_modified"] is False
    assert any(item["action"] == "PRESERVE_LOCAL_DIFFERENCE" for item in plan["actions"])
    assert any(item["action"] == "PROTECTED_MASTER_LIST" for item in plan["actions"])
    with pytest.raises(PermissionError, match="dry-run"):
        apply_install(plan)
    assert (target / "src/existing.py").read_text() == "local edits\n"
    assert (target / "PROJECT_CONTROL/MASTER_TASK_LIST.md").read_text() == "local canonical master\n"
    assert (target / "database/behzad_ai.db").read_text() == "protected-db-bytes"


def test_installer_explicit_replace_backup_and_rollback_are_scoped(tmp_path):
    package_root = tmp_path / "package-root"
    package_root.mkdir()
    write(package_root, "src/existing.py", "package version\n")
    write(package_root, "src/new.py", "new source\n")
    write(package_root, "PROJECT_CONTROL/MASTER_TASK_LIST.md", "new master must never install\n")
    package = tmp_path / "package.zip"
    build_source_package(package_root, package)

    target = tmp_path / "target"
    target.mkdir()
    write(target, "src/existing.py", "old code\n")
    write(target, "PROJECT_CONTROL/MASTER_TASK_LIST.md", "canonical master\n")
    write(target, "database/behzad_ai.db", "db-safe")
    plan = plan_install(package, target, replace_paths=["src/existing.py"])
    result = apply_install(plan, apply=True)
    assert (target / "src/existing.py").read_text() == "package version\n"
    assert (target / "src/new.py").read_text() == "new source\n"
    assert (target / "PROJECT_CONTROL/MASTER_TASK_LIST.md").read_text() == "canonical master\n"
    assert (target / "database/behzad_ai.db").read_text() == "db-safe"

    rollback = rollback_install(result["report_path"], apply=True)
    assert rollback["status"] == "ROLLED_BACK"
    assert (target / "src/existing.py").read_text() == "old code\n"
    assert not (target / "src/new.py").exists()
    assert (target / "PROJECT_CONTROL/MASTER_TASK_LIST.md").read_text() == "canonical master\n"
    assert (target / "database/behzad_ai.db").read_text() == "db-safe"


def test_installer_refuses_master_replacement_and_protects_local_changes_on_rollback(tmp_path):
    package_root = tmp_path / "package-root"
    package_root.mkdir()
    write(package_root, "src/existing.py", "package version\n")
    package = tmp_path / "package.zip"
    build_source_package(package_root, package)
    target = tmp_path / "target"
    target.mkdir()
    write(target, "src/existing.py", "old code\n")
    with pytest.raises(ValueError, match="master list"):
        plan_install(package, target, replace_paths=["PROJECT_CONTROL/MASTER_TASK_LIST.md"])

    plan = plan_install(package, target, replace_paths=["src/existing.py"])
    result = apply_install(plan, apply=True)
    (target / "src/existing.py").write_text("new local edit after install\n")
    rollback = rollback_install(result["report_path"], apply=True)
    assert rollback["status"] == "PARTIAL_ROLLBACK"
    assert (target / "src/existing.py").read_text() == "new local edit after install\n"


def test_termux_preflight_is_read_only_and_reports_missing_requirements(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    result = run_preflight(root, required_free_bytes=1)
    assert result["status"] == "BLOCKED"
    assert result["database_opened"] is False
    assert result["database_modified"] is False
    assert result["files_modified"] is False
    assert result["packages_installed"] is False
    assert any(item["name"] == "directory:src" for item in result["checks"])
