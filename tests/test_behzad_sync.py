import sqlite3
from pathlib import Path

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


def test_termux_identity_generation_uses_openssh_not_age_keygen(monkeypatch, tmp_path):
    from scripts import behzad_sync

    state = tmp_path / "state"
    identity = state / "age-identity.txt"
    recipient_file = tmp_path / ".sync" / "age-recipient.txt"
    monkeypatch.setattr(behzad_sync, "STATE", state)
    monkeypatch.setattr(behzad_sync, "IDENTITY", identity)
    monkeypatch.setattr(behzad_sync, "RECIPIENT_FILE", recipient_file)
    monkeypatch.setattr(behzad_sync.shutil, "which", lambda name: "/usr/bin/" + name)

    calls = []
    public = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIexample"
    def fake_run(args, **kwargs):
        calls.append([str(x) for x in args])
        if args[0] == "ssh-keygen" and "-t" in args:
            key_path = Path(args[args.index("-f") + 1])
            key_path.write_text("OPENSSH PRIVATE KEY TEST", encoding="utf-8")
            Path(str(key_path) + ".pub").write_text(public + " behzad-ai-sync\n", encoding="utf-8")
        elif args[0] == "ssh-keygen" and "-y" in args:
            return type("Result", (), {"stdout": public + " behzad-ai-sync\n"})()
        return type("Result", (), {"stdout": ""})()

    monkeypatch.setattr(behzad_sync, "run", fake_run)
    monkeypatch.setattr(behzad_sync, "git", lambda *args, **kwargs: None)

    assert behzad_sync.ensure_identity() == public
    assert identity.exists()
    assert recipient_file.read_text(encoding="utf-8").strip() == public
    assert any(call[0] == "ssh-keygen" and "-t" in call for call in calls)
    assert not any(call[0] == "age-keygen" for call in calls)


def test_sync_once_skips_when_another_process_holds_lock(monkeypatch, tmp_path, capsys):
    import fcntl
    from scripts import behzad_sync

    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setattr(behzad_sync, "STATE", state)
    lock_path = state / "sync.lock"
    with lock_path.open("a+") as held_lock:
        fcntl.flock(held_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        monkeypatch.setattr(
            behzad_sync, "_sync_once_unlocked",
            lambda: (_ for _ in ()).throw(AssertionError("sync must not run while locked")),
        )
        behzad_sync.sync_once()
    assert "SYNC_SKIPPED" in capsys.readouterr().out
