"""Single-database SQLite gateway, migrations, health checks and backups."""
from __future__ import annotations
import hashlib
from contextlib import closing
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

class DatabaseError(RuntimeError):
    pass

class Database:
    """The only supported database gateway for all BEHZAD_AI modules."""

    def __init__(self, database_path: str | Path, busy_timeout_ms: int = 5000):
        self.path = Path(database_path).expanduser().resolve()
        self.busy_timeout_ms = int(busy_timeout_ms)
        if self.busy_timeout_ms < 0:
            raise ValueError("busy_timeout_ms cannot be negative.")

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.path), timeout=self.busy_timeout_ms / 1000)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms}")
        return conn

    def connect_readonly(self) -> sqlite3.Connection:
        """Open an existing database without creating files or permitting writes."""
        if not self.path.is_file():
            raise DatabaseError(f"Database not found: {self.path}")
        uri = self.path.as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=self.busy_timeout_ms / 1000)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms}")
        return conn

    def execute_readonly(self, sql: str, parameters: tuple = ()) -> list[dict[str, Any]]:
        """Execute a query through a SQLite read-only, query-only connection."""
        with closing(self.connect_readonly()) as conn:
            cursor = conn.execute(sql, parameters)
            if cursor.description is None:
                return []
            return [dict(row) for row in cursor.fetchall()]

    def read_only_health_check(self) -> dict[str, Any]:
        """Check read-only connectivity and schema metadata without PRAGMA quick_check."""
        if not self.path.is_file():
            return {"ok": False, "database_exists": False, "path": str(self.path)}
        try:
            with closing(self.connect_readonly()) as conn:
                version_count = conn.execute(
                    "SELECT COUNT(*) FROM schema_migrations"
                ).fetchone()[0] if self._table_exists(conn, "schema_migrations") else 0
                schema_version = conn.execute("PRAGMA schema_version").fetchone()[0]
            return {
                "ok": True,
                "database_exists": True,
                "integrity": "NOT_CHECKED_READ_ONLY_PROFILE",
                "integrity_check_performed": False,
                "migration_count": version_count,
                "schema_version": schema_version,
                "path": str(self.path),
            }
        except sqlite3.Error as exc:
            return {"ok": False, "database_exists": True, "error": str(exc), "path": str(self.path)}

    def read_only_integrity_check(self) -> dict[str, Any]:
        """Run PRAGMA quick_check through a strictly read-only SQLite connection."""
        if not self.path.is_file():
            return {"ok": False, "database_exists": False, "path": str(self.path)}
        try:
            with closing(self.connect_readonly()) as conn:
                integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
                version_count = conn.execute(
                    "SELECT COUNT(*) FROM schema_migrations"
                ).fetchone()[0] if self._table_exists(conn, "schema_migrations") else 0
                schema_version = conn.execute("PRAGMA schema_version").fetchone()[0]
            return {
                "ok": integrity == "ok",
                "database_exists": True,
                "integrity": integrity,
                "integrity_check_performed": True,
                "migration_count": version_count,
                "schema_version": schema_version,
                "path": str(self.path),
            }
        except sqlite3.Error as exc:
            return {"ok": False, "database_exists": True, "error": str(exc), "path": str(self.path)}

    def initialize(self, migrations_dir: str | Path) -> list[str]:
        migration_dir = Path(migrations_dir).resolve()
        if not migration_dir.is_dir():
            raise DatabaseError(f"Migration directory not found: {migration_dir}")
        applied_now: list[str] = []
        with self.connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
            """)
            for migration in sorted(migration_dir.glob("*.sql")):
                sql = migration.read_text(encoding="utf-8")
                checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
                row = conn.execute(
                    "SELECT checksum FROM schema_migrations WHERE version = ?",
                    (migration.name,),
                ).fetchone()
                if row:
                    if row["checksum"] != checksum:
                        raise DatabaseError(
                            f"Applied migration was modified: {migration.name}. "
                            "Create a new migration instead."
                        )
                    continue
                try:
                    # executescript() commits any pending transaction before running.
                    # Put the migration and its ledger row in the same explicit
                    # transaction so a failed DDL statement cannot leave a
                    # partially-applied schema without a migration record.
                    applied_at = datetime.now(timezone.utc).isoformat()
                    escaped_version = migration.name.replace("'", "''")
                    escaped_checksum = checksum.replace("'", "''")
                    escaped_applied_at = applied_at.replace("'", "''")
                    conn.executescript(
                        "BEGIN IMMEDIATE;\n"
                        + sql
                        + "\n"
                        + "INSERT INTO schema_migrations(version, checksum, applied_at) "
                        + "VALUES ('"
                        + escaped_version
                        + "', '"
                        + escaped_checksum
                        + "', '"
                        + escaped_applied_at
                        + "');\nCOMMIT;"
                    )
                    applied_now.append(migration.name)
                except sqlite3.Error as exc:
                    if conn.in_transaction:
                        conn.rollback()
                    raise DatabaseError(f"Migration failed: {migration.name}: {exc}") from exc
        return applied_now

    def health_check(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"ok": False, "database_exists": False, "path": str(self.path)}
        try:
            with self.connect() as conn:
                integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
                version_count = conn.execute(
                    "SELECT COUNT(*) FROM schema_migrations"
                ).fetchone()[0] if self._table_exists(conn, "schema_migrations") else 0
            return {
                "ok": integrity == "ok",
                "database_exists": True,
                "integrity": integrity,
                "migration_count": version_count,
                "path": str(self.path),
            }
        except sqlite3.Error as exc:
            return {"ok": False, "database_exists": True, "error": str(exc), "path": str(self.path)}

    @staticmethod
    def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
        return conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone() is not None

    def backup(self, backup_dir: str | Path) -> Path:
        if not self.path.exists():
            raise DatabaseError("Cannot back up a database that has not been initialized.")
        destination_dir = Path(backup_dir).resolve()
        destination_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        destination = destination_dir / f"behzad_ai_{stamp}.sqlite3"
        source_conn = self.connect()
        target_conn = sqlite3.connect(str(destination))
        try:
            source_conn.backup(target_conn)
            target_conn.commit()
        except sqlite3.Error as exc:
            destination.unlink(missing_ok=True)
            raise DatabaseError(f"Backup failed: {exc}") from exc
        finally:
            target_conn.close()
            source_conn.close()
        return destination

    def execute(self, sql: str, parameters: tuple = ()) -> list[dict[str, Any]]:
        """Execute parameterized SQL through the central writable gateway.

        Use execute_readonly() for queries that must never open a writable connection.
        """
        with self.connect() as conn:
            cursor = conn.execute(sql, parameters)
            if cursor.description is None:
                return []
            return [dict(row) for row in cursor.fetchall()]
