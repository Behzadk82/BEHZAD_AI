"""Central configuration; database path is defined once for the whole project."""
from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

@dataclass(frozen=True)
class Settings:
    project_root: Path
    database_path: Path
    backup_dir: Path
    log_level: str = "INFO"
    busy_timeout_ms: int = 5000

    @classmethod
    def from_environment(cls, project_root: Path | None = None) -> "Settings":
        root = (project_root or PROJECT_ROOT).resolve()
        raw_db = os.environ.get("BEHZAD_AI_DB_PATH", "database/behzad_ai.sqlite3")
        db_path = Path(raw_db)
        if not db_path.is_absolute():
            db_path = root / db_path
        raw_timeout = os.environ.get("BEHZAD_AI_BUSY_TIMEOUT_MS", "5000")
        try:
            timeout = int(raw_timeout)
        except ValueError as exc:
            raise ValueError("BEHZAD_AI_BUSY_TIMEOUT_MS must be an integer.") from exc
        if timeout < 0:
            raise ValueError("BEHZAD_AI_BUSY_TIMEOUT_MS cannot be negative.")
        return cls(
            project_root=root,
            database_path=db_path.resolve(),
            backup_dir=(root / "database" / "backups").resolve(),
            log_level=os.environ.get("BEHZAD_AI_LOG_LEVEL", "INFO").upper(),
            busy_timeout_ms=timeout,
        )

def load_settings(project_root: Path | None = None) -> Settings:
    return Settings.from_environment(project_root)
