import json
import stat
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from tools.release.package_builder import (
    MANIFEST_NAME,
    MAX_SINGLE_FILE_BYTES,
    build_source_package,
    verify_source_package,
)


def write(root, relative, data):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def test_source_package_is_reproducible_for_identical_inputs(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/module.py", "VALUE = 42\n")
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"

    one = build_source_package(root, first, package_version="25.0")
    two = build_source_package(root, second, package_version="25.0")

    assert one["package_sha256"] == two["package_sha256"]
    assert first.read_bytes() == second.read_bytes()
    assert one["verification"]["status"] == "PASS"


def test_verifier_rejects_manifest_schema_or_policy_drift(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/module.py", "VALUE = 1\n")
    package = tmp_path / "source.zip"
    build_source_package(root, package)

    invalid = tmp_path / "invalid-manifest.zip"
    with ZipFile(package) as source, ZipFile(invalid, "w", ZIP_DEFLATED) as target:
        for name in source.namelist():
            data = source.read(name)
            if name == MANIFEST_NAME:
                manifest = json.loads(data)
                manifest["secrets_included"] = True
                data = json.dumps(manifest).encode("utf-8")
            target.writestr(name, data)

    with pytest.raises(ValueError, match="no secrets"):
        verify_source_package(invalid)


def test_verifier_rejects_case_insensitive_path_collisions(tmp_path):
    package = tmp_path / "collision.zip"
    manifest = {
        "manifest_schema_version": 1,
        "package_name": "BEHZAD_AI",
        "package_version": "1.0",
        "package_type": "source_only_no_runtime_data",
        "file_count": 0,
        "files": [],
        "master_task_list_sha256": None,
        "operational_database_included": False,
        "market_data_included": False,
        "secrets_included": False,
    }
    with ZipFile(package, "w", ZIP_DEFLATED) as archive:
        archive.writestr("src/Module.py", b"a")
        archive.writestr("src/module.py", b"b")
        archive.writestr(MANIFEST_NAME, json.dumps(manifest).encode("utf-8"))
    with pytest.raises(ValueError, match="case-insensitive"):
        verify_source_package(package)


def test_verifier_rejects_symlink_members(tmp_path):
    package = tmp_path / "symlink.zip"
    info = ZipInfo("src/linked.py")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with ZipFile(package, "w", ZIP_DEFLATED) as archive:
        archive.writestr(info, b"../../outside.py")
        archive.writestr(MANIFEST_NAME, b"{}")
    with pytest.raises(ValueError, match="non-regular"):
        verify_source_package(package)


def test_verifier_rejects_excessive_compression_ratio_before_reading(tmp_path):
    package = tmp_path / "zip-bomb.zip"
    payload = b"\x00" * 2_000_000
    with ZipFile(package, "w", ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("src/payload.bin", payload)
        archive.writestr(MANIFEST_NAME, b"{}")
    with pytest.raises(ValueError, match="compression ratio"):
        verify_source_package(package)


def test_builder_rejects_unsafe_package_version_and_oversized_source(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/module.py", "ok")
    with pytest.raises(ValueError, match="package_version"):
        build_source_package(root, tmp_path / "bad.zip", package_version="../unsafe")

    oversized = root / "src" / "oversized.bin"
    with oversized.open("wb") as handle:
        handle.truncate(MAX_SINGLE_FILE_BYTES + 1)
    with pytest.raises(ValueError, match="size limit"):
        build_source_package(root, tmp_path / "oversized.zip")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("manifest_schema_version", True),
        ("file_count", True),
    ],
)
def test_manifest_rejects_boolean_values_for_integer_fields(tmp_path, field, value):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/module.py", "VALUE = 1\\n")
    package = tmp_path / "source.zip"
    build_source_package(root, package)

    invalid = tmp_path / "invalid-integer-manifest.zip"
    with ZipFile(package) as source, ZipFile(invalid, "w", ZIP_DEFLATED) as target:
        for name in source.namelist():
            data = source.read(name)
            if name == MANIFEST_NAME:
                manifest = json.loads(data)
                manifest[field] = value
                data = json.dumps(manifest).encode("utf-8")
            target.writestr(name, data)

    with pytest.raises(ValueError):
        verify_source_package(invalid)


def test_verifier_rejects_directory_entries_and_missing_manifest(tmp_path):
    directory_package = tmp_path / "directory-entry.zip"
    with ZipFile(directory_package, "w", ZIP_DEFLATED) as archive:
        archive.writestr("src/", b"")
        archive.writestr(MANIFEST_NAME, b"{}")
    with pytest.raises(ValueError, match="directory entries"):
        verify_source_package(directory_package)

    no_manifest = tmp_path / "no-manifest.zip"
    with ZipFile(no_manifest, "w", ZIP_DEFLATED) as archive:
        archive.writestr("src/module.py", b"VALUE = 1")
    with pytest.raises(ValueError, match="manifest is missing"):
        verify_source_package(no_manifest)


def test_builder_rejects_symlink_output_path(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    write(root, "src/module.py", "VALUE = 1\\n")
    real_output = tmp_path / "real.zip"
    real_output.write_bytes(b"existing")
    alias = tmp_path / "alias.zip"
    try:
        alias.symlink_to(real_output)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable")
    with pytest.raises(ValueError, match="non-symlink"):
        build_source_package(root, alias)
    assert real_output.read_bytes() == b"existing"
