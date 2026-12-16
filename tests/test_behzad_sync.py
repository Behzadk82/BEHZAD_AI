from scripts.behzad_sync import safe_for_git, safe_path


def test_plain_sqlite_is_never_git_safe_but_is_snapshot_safe():
    assert not safe_for_git("database/behzad_ai.sqlite3")
    assert not safe_for_git("database/behzad_ai.sqlite3-wal")
    assert safe_path("database/behzad_ai.sqlite3")


def test_backup_files_are_only_snapshot_safe():
    assert not safe_for_git("database/backups/pre_change.sqlite3")
    assert safe_path("database/backups/pre_change.sqlite3")


def test_encrypted_snapshot_parts_can_be_committed():
    assert safe_for_git("PROJECT_CONTROL/TRANSFER/SNAPSHOTS/BEHZAD_AI_FULL.age.part000")


def test_secrets_are_excluded_from_both_git_and_snapshot():
    for path in (".env", "config/api_token.txt", "secrets/private.json", "keys/private.pem"):
        assert not safe_for_git(path)
        assert not safe_path(path)


def test_source_files_remain_syncable():
    assert safe_for_git("src/core/database.py")
    assert safe_path("src/core/database.py")
