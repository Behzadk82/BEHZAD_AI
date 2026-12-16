import sqlite3

from scripts.behzad_sync import safe_for_git, safe_path, sqlite_consistent_copy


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
        assert safe_path(path)  # preserved inside the encrypted full-project snapshot


def test_source_files_remain_syncable():
    assert safe_for_git("src/core/database.py")
    assert safe_path("src/core/database.py")
    assert not safe_for_git("scripts/service.py.local-backup")
    assert not safe_for_git("scripts/service.py.local-20261216.bak")


def test_sqlite_consistent_copy_preserves_database_rows(tmp_path):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "snapshot.sqlite3"
    conn = sqlite3.connect(source)
    conn.execute("CREATE TABLE sample (value TEXT NOT NULL)")
    conn.execute("INSERT INTO sample VALUES ('persisted')")
    conn.commit()
    conn.close()

    sqlite_consistent_copy(source, target)

    copied = sqlite3.connect(target)
    try:
        assert copied.execute("SELECT value FROM sample").fetchone()[0] == "persisted"
        assert copied.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        copied.close()


def test_tracked_deletions_are_blocked_from_auto_sync(tmp_path, monkeypatch):
    from scripts import behzad_sync

    tracked = tmp_path / "important.txt"
    tracked.write_text("original", encoding="utf-8")
    monkeypatch.setattr(behzad_sync, "ROOT", tmp_path)

    assert behzad_sync._deleted_staged_paths(["important.txt", "missing.txt"]) == ["missing.txt"]


def test_pull_source_never_stashes_or_pops(monkeypatch):
    from scripts import behzad_sync

    calls = []
    monkeypatch.setattr(behzad_sync, "git", lambda *args, **kwargs: calls.append(args))
    behzad_sync.pull_source()

    assert calls == [("fetch", "origin", "main"), ("pull", "--rebase", "origin", "main")]
