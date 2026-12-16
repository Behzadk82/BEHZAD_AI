#!/usr/bin/env python3
"""Safe bidirectional source sync and encrypted full-project snapshots for Termux."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = "Behzadk82/BEHZAD_AI"
REMOTE = "origin"
PART_SIZE = 45 * 1024 * 1024
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".mypy_cache"}
EXCLUDED_PREFIXES = {"PROJECT_CONTROL/TRANSFER/SNAPSHOTS"}
SECRET_NAMES = {".env", ".env.local", "id_rsa", "id_ed25519"}
ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
STATE = HOME / ".config" / "behzad-ai-sync"
IDENTITY = STATE / "age-identity.txt"
RECIPIENT_FILE = ROOT / ".sync" / "age-recipient.txt"
BOOT = HOME / ".termux" / "boot" / "behzad-ai-sync"
SNAPSHOT_DIR = ROOT / "PROJECT_CONTROL" / "TRANSFER" / "SNAPSHOTS"
MANIFEST = SNAPSHOT_DIR / "manifest.json"


def run(args, *, cwd=ROOT, check=True, capture=False, input_text=None):
    return subprocess.run(
        [str(x) for x in args], cwd=cwd, check=check,
        text=True, capture_output=capture, input=input_text
    )


def git(*args, check=True, capture=False):
    return run(["git", *args], check=check, capture=capture)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_path(rel: str) -> bool:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        return False
    if any(part in EXCLUDED_DIRS for part in p.parts):
        return False
    if any(rel.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
        return False
    if p.suffix in {".pyc", ".pyo"}:
        return False
    return True


def safe_for_git(rel: str) -> bool:
    """Never place plaintext databases or backup trees in Git."""
    p = Path(rel)
    if rel.startswith("PROJECT_CONTROL/TRANSFER/SNAPSHOTS/"):
        return p.name == "manifest.json" or p.name.startswith("BEHZAD_AI_FULL.age.part")
    if not safe_path(rel):
        return False
    name = p.name.lower()
    if name.endswith((".bak", ".backup", ".local-backup")) or ".local-" in name:
        return False
    if name in SECRET_NAMES or name.startswith(".env") or name.endswith((".pem", ".key")):
        return False
    if any(term in name for term in ("credential", "secret", "token")):
        return False
    if any(part.lower() in {"secrets", "credentials"} for part in p.parts):
        return False
    if p.suffix.lower() in {".sqlite", ".sqlite3", ".db", ".sqlite-wal", ".sqlite-shm", ".sqlite3-wal", ".sqlite3-shm", ".db-wal", ".db-shm"}:
        return False
    if p.name.lower().endswith(("-wal", "-shm")):
        return False
    if "backups" in {part.lower() for part in p.parts}:
        return False
    return True


def content_tree_digest():
    """Hash actual file bytes, not timestamps, so every content change is snapshotted."""
    h = hashlib.sha256()
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(".git/") or rel.startswith("PROJECT_CONTROL/TRANSFER/"):
            continue
        if not safe_path(rel):
            continue
        h.update(rel.encode("utf-8") + b"\\0")
        file_hash = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                file_hash.update(chunk)
        h.update(file_hash.digest())
    return h.hexdigest()


def ensure_identity():
    """Create/reuse an SSH Ed25519 identity accepted by age.

    Termux's packaged age-keygen is affected by a known CLI failure
    (it reports 'too many arguments' even for valid invocations). age itself
    supports OpenSSH Ed25519 recipients and identities, so avoid age-keygen.
    """
    STATE.mkdir(parents=True, exist_ok=True)
    os.chmod(STATE, 0o700)
    if not shutil.which("age"):
        pkg = shutil.which("pkg")
        if pkg:
            run([pkg, "install", "-y", "age", "openssh", "git", "python"])
        if not shutil.which("age"):
            raise RuntimeError("age is missing. Install the Termux package 'age'.")
    if not shutil.which("ssh-keygen"):
        pkg = shutil.which("pkg")
        if pkg:
            run([pkg, "install", "-y", "openssh"])
        if not shutil.which("ssh-keygen"):
            raise RuntimeError("ssh-keygen is missing. Install the Termux package 'openssh'.")

    def public_from_identity(path):
        result = run(["ssh-keygen", "-y", "-f", path], cwd=STATE, capture=True)
        public = result.stdout.strip()
        if not public.startswith(("ssh-ed25519 ", "ssh-rsa ")):
            raise RuntimeError("Could not derive a supported OpenSSH public recipient from the local private identity.")
        return " ".join(public.split()[:2])

    if IDENTITY.exists():
        public = public_from_identity(IDENTITY)
        if RECIPIENT_FILE.exists():
            configured = RECIPIENT_FILE.read_text(encoding="utf-8").strip()
            if configured != public:
                raise RuntimeError("Local private identity does not match the repository recipient. Preserve both keys; do not generate a replacement.")
        else:
            RECIPIENT_FILE.parent.mkdir(parents=True, exist_ok=True)
            RECIPIENT_FILE.write_text(public + "\n", encoding="utf-8")
            git("add", ".sync/age-recipient.txt")
            git("commit", "-m", "Configure device public key for encrypted project snapshots")
            git("push", REMOTE, "HEAD:main")
        os.chmod(IDENTITY, 0o600)
        return public

    if RECIPIENT_FILE.exists():
        raise RuntimeError("Repository recipient exists but this device has no private identity. Restore the original private identity; creating a new one would make prior snapshots unreadable.")

    fd, temp_name = tempfile.mkstemp(prefix="ssh-identity-", suffix=".tmp", dir=STATE)
    os.close(fd)
    os.unlink(temp_name)
    temp_identity = Path(temp_name)
    temp_public = Path(str(temp_identity) + ".pub")
    try:
        run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "behzad-ai-sync", "-f", temp_identity], cwd=STATE, capture=True)
        if not temp_identity.is_file() or temp_identity.stat().st_size == 0:
            raise RuntimeError("ssh-keygen exited without creating a private identity file.")
        public = public_from_identity(temp_identity)
        os.chmod(temp_identity, 0o600)
        os.replace(temp_identity, IDENTITY)
        temp_public.unlink(missing_ok=True)
        Path(str(IDENTITY) + ".pub").unlink(missing_ok=True)
        RECIPIENT_FILE.parent.mkdir(parents=True, exist_ok=True)
        RECIPIENT_FILE.write_text(public + "\n", encoding="utf-8")
        git("add", ".sync/age-recipient.txt")
        git("commit", "-m", "Configure SSH recipient for encrypted project snapshots")
        git("push", REMOTE, "HEAD:main")
        return public
    finally:
        temp_identity.unlink(missing_ok=True)
        temp_public.unlink(missing_ok=True)


def ensure_repo():
    if not (ROOT / ".git").exists():
        raise RuntimeError(f"{ROOT} is not a Git repository; clone the private repository first.")
    remote = git("remote", "get-url", REMOTE, capture=True).stdout.strip()
    if "BEHZAD_AI" not in remote:
        raise RuntimeError(f"Unexpected {REMOTE} remote: {remote}")
    branch = git("branch", "--show-current", capture=True).stdout.strip()
    if branch != "main":
        raise RuntimeError(f"Expected main branch, found {branch!r}; no automatic branch rewrite performed.")


def pull_source():
    # Never auto-apply a stash: this previously caused destructive-looking
    # conflicts when a local snapshot contained deletions of tracked files.
    # Local edits are committed first by sync_once; rebase conflicts preserve
    # that commit and stop without dropping or rewriting user data.
    git("fetch", REMOTE, "main")
    git("pull", "--rebase", REMOTE, "main")


def _deleted_staged_paths(paths):
    return [p for p in paths if not (ROOT / p).exists()]


def commit_local_source():
    git("add", "-A")
    staged = git("diff", "--cached", "--name-only", capture=True).stdout.splitlines()
    # Deletions are never synchronized automatically. Restore tracked files
    # from HEAD instead of allowing an accidental folder removal to propagate.
    deleted = _deleted_staged_paths(staged)
    if deleted:
        git("restore", "--source=HEAD", "--worktree", "--staged", "--", *deleted)
    staged = git("diff", "--cached", "--name-only", capture=True).stdout.splitlines()
    unsafe = [p for p in staged if not safe_for_git(p)]
    if unsafe:
        git("reset", "--", *unsafe)
    staged = git("diff", "--cached", "--name-only", capture=True).stdout.splitlines()
    if not staged:
        return False
    git("commit", "-m", "Sync local BEHZAD_AI source changes")
    return True



def sqlite_consistent_copy(source: Path, destination: Path):
    """Use SQLite's online backup API so a live DB/WAL is captured consistently."""
    import sqlite3
    source_uri = source.resolve().as_uri() + "?mode=ro"
    src = sqlite3.connect(source_uri, uri=True, timeout=30)
    dst = sqlite3.connect(destination, timeout=30)
    try:
        src.backup(dst, pages=2048, sleep=0.05)
        result = dst.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise RuntimeError(f"SQLite backup integrity failure for {source}: {result}")
    finally:
        dst.close()
        src.close()


def build_encrypted_snapshot(recipient: str):
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    tree_digest = content_tree_digest()
    if MANIFEST.exists():
        try:
            previous = json.loads(MANIFEST.read_text(encoding="utf-8"))
            if previous.get("content_tree_sha256") == tree_digest:
                return previous
        except (OSError, ValueError):
            pass
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    tar_path = STATE / f"behzad_ai_{stamp}.tar.gz"
    enc_path = SNAPSHOT_DIR / "BEHZAD_AI_FULL.tar.gz.age"
    entries = []
    with tarfile.open(tar_path, "w:gz", compresslevel=6) as archive:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith(".git/") or rel == ".git":
                continue
            if not safe_path(rel):
                continue
            # Avoid embedding the previous encrypted full snapshot in itself.
            if rel.startswith("PROJECT_CONTROL/TRANSFER/"):
                continue
            if path.name.lower().endswith(("-wal", "-shm")):
                continue
            if path.suffix.lower() in {".sqlite", ".sqlite3", ".db"}:
                db_copy = STATE / f"snapshot_{hashlib.sha256(rel.encode()).hexdigest()}.sqlite3"
                sqlite_consistent_copy(path, db_copy)
                try:
                    archive.add(db_copy, arcname=rel, recursive=False)
                finally:
                    db_copy.unlink(missing_ok=True)
            else:
                archive.add(path, arcname=rel, recursive=False)
            entries.append(rel)
    digest = sha256(tar_path)
    temp_enc = enc_path.with_suffix(enc_path.suffix + ".tmp")
    temp_enc.unlink(missing_ok=True)
    run(["age", "-r", recipient, "-o", temp_enc, tar_path])
    tar_path.unlink(missing_ok=True)
    encrypted_digest = sha256(temp_enc)
    temp_enc.replace(enc_path)

    # Split into GitHub-compatible chunks; replace stale chunk set atomically
    # at the working-tree level. The source archive remains encrypted.
    chunks = []
    with enc_path.open("rb") as source:
        index = 0
        while True:
            block = source.read(PART_SIZE)
            if not block:
                break
            name = f"BEHZAD_AI_FULL.age.part{index:03d}"
            target = SNAPSHOT_DIR / name
            target.write_bytes(block)
            chunks.append({"file": name, "bytes": target.stat().st_size, "sha256": sha256(target)})
            index += 1
    enc_path.unlink(missing_ok=True)
    keep = {x["file"] for x in chunks}
    for old in SNAPSHOT_DIR.glob("BEHZAD_AI_FULL.age.part*"):
        if old.name not in keep:
            old.unlink()
    manifest = {
        "format": 1, "created_utc": stamp, "repository": REPO, "content_tree_sha256": tree_digest,
        "encryption": "age-recipient", "plaintext_archive_sha256": digest,
        "encrypted_archive_sha256": encrypted_digest, "encrypted_bytes": sum(x["bytes"] for x in chunks),
        "file_count": len(entries), "chunk_size_bytes": PART_SIZE, "chunks": chunks,
        "database_policy": "All SQLite databases and backups are included only inside this encrypted snapshot.",
        "restore_policy": "Never overwrite the active project automatically; restore into a staging directory and validate first."
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def push_all():
    git("push", REMOTE, "HEAD:main")


def _sync_once_unlocked():
    ensure_repo()
    recipient = ensure_identity()
    changed = commit_local_source()
    pull_source()
    manifest = build_encrypted_snapshot(recipient)
    git("add", "PROJECT_CONTROL/TRANSFER/SNAPSHOTS")
    diff = git("diff", "--cached", "--quiet", check=False)
    if diff.returncode != 0:
        git("commit", "-m", "Publish encrypted full-project and SQLite snapshot")
        changed = True
    if changed:
        push_all()
    else:
        # A local source-only push may have been unnecessary; ensure remote is current.
        git("push", REMOTE, "HEAD:main")
    print(json.dumps({
        "status": "SYNCED", "branch": "main", "source_changes_committed": changed,
        "snapshot_file_count": manifest["file_count"],
        "encrypted_bytes": manifest["encrypted_bytes"],
        "encrypted_archive_sha256": manifest["encrypted_archive_sha256"],
        "database_included_encrypted": True, "plaintext_database_committed": False
    }, ensure_ascii=False, indent=2))


def sync_once():
    """Run at most one sync process per device; overlapping pollers exit safely."""
    import fcntl

    STATE.mkdir(parents=True, exist_ok=True)
    lock_path = STATE / "sync.lock"
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("SYNC_SKIPPED: another BEHZAD_AI sync is already running.", flush=True)
            return
        try:
            _sync_once_unlocked()
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def restore_to_staging():
    if not MANIFEST.exists():
        raise RuntimeError("No encrypted snapshot manifest found in the repository.")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    STATE.mkdir(parents=True, exist_ok=True)
    encrypted = STATE / "restore.age"
    plaintext = STATE / "restore.tar.gz"
    encrypted.unlink(missing_ok=True)
    plaintext.unlink(missing_ok=True)
    with encrypted.open("wb") as target:
        for chunk in manifest.get("chunks", []):
            part = SNAPSHOT_DIR / chunk["file"]
            if not part.is_file() or sha256(part) != chunk["sha256"]:
                raise RuntimeError(f"Snapshot chunk missing or checksum mismatch: {part.name}")
            with part.open("rb") as source:
                shutil.copyfileobj(source, target, 1024 * 1024)
    if sha256(encrypted) != manifest.get("encrypted_archive_sha256"):
        raise RuntimeError("Encrypted archive checksum mismatch.")
    run(["age", "-d", "-i", IDENTITY, "-o", plaintext, encrypted])
    if sha256(plaintext) != manifest.get("plaintext_archive_sha256"):
        raise RuntimeError("Decrypted archive checksum mismatch.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = HOME / f"BEHZAD_AI_RESTORE_{stamp}"
    destination.mkdir(parents=True, exist_ok=False)
    with tarfile.open(plaintext, "r:gz") as archive:
        members = archive.getmembers()
        for member in members:
            member_path = Path(member.name)
            if member_path.is_absolute() or ".." in member_path.parts or member.issym() or member.islnk():
                raise RuntimeError(f"Unsafe archive member rejected: {member.name}")
        archive.extractall(destination, members=members)
    plaintext.unlink(missing_ok=True)
    encrypted.unlink(missing_ok=True)

    import sqlite3
    databases = sorted(p for p in destination.rglob("*")
                       if p.is_file() and p.suffix.lower() in {".sqlite", ".sqlite3", ".db"})
    checks = []
    for db_path in databases:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10)
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            fk = conn.execute("PRAGMA foreign_key_check").fetchall()
            checks.append({"path": str(db_path.relative_to(destination)),
                           "integrity": integrity, "foreign_key_violations": len(fk)})
        finally:
            conn.close()
    failed = [x for x in checks if x["integrity"] != "ok" or x["foreign_key_violations"]]
    result = {"status": "VALIDATED" if not failed else "VALIDATION_FAILED",
              "restore_directory": str(destination), "file_count": manifest.get("file_count"),
              "sqlite_files_checked": len(checks), "sqlite_checks": checks}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if failed:
        raise RuntimeError("One or more restored SQLite files failed validation; active project was not changed.")


def install():
    ensure_repo()
    sync_once()
    BOOT.parent.mkdir(parents=True, exist_ok=True)
    BOOT.write_text(
        "#!/data/data/com.termux/files/usr/bin/sh\n"
        "PROJECT=\"$HOME/storage/shared/Download/BEHZAD_AI\"\n"
        "[ -d \"$PROJECT/.git\" ] || PROJECT=\"/storage/emulated/0/Download/BEHZAD_AI\"\n"
        "cd \"$PROJECT\" || exit 1\n"
        "while true; do\n"
        "  python scripts/behzad_sync.py sync >> \"$HOME/.config/behzad-ai-sync/sync.log\" 2>&1\n"
        "  sleep 300\n"
        "done\n", encoding="utf-8"
    )
    os.chmod(BOOT, 0o700)
    print(f"Installed. Boot poller: {BOOT}")
    print("Termux:Boot app must be installed and opened once to enable automatic startup.")
    print("Initial source and encrypted-data sync completed during installation.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("install", "sync", "daemon", "restore"))
    parser.add_argument("--interval", type=int, default=300)
    args = parser.parse_args()
    if args.command == "install":
        install()
    elif args.command == "sync":
        sync_once()
    elif args.command == "restore":
        restore_to_staging()
    else:
        while True:
            try:
                sync_once()
            except Exception as exc:
                print(f"SYNC_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            time.sleep(max(60, args.interval))


if __name__ == "__main__":
    main()
