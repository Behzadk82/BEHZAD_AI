import os
import re
import sys
import json
import sqlite3
import hashlib
import subprocess
import traceback
from pathlib import Path
from datetime import datetime

ROOT = Path.cwd()
OUT = ROOT.parent / "BEHZAD_AI_FULL_PROJECT_DATA.txt"
DB = ROOT / "database" / "behzad_ai.sqlite3"

SKIP_DIRS = {
    ".git", "__pycache__", ".pytest_cache",
    ".venv", "venv", "node_modules",
    "site-packages", "backups"
}

TEXT_EXT = {
    ".py", ".sql", ".md", ".txt", ".json",
    ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".sh", ".csv", ".xml", ".html", ".css",
    ".ts", ".tsx", ".js", ".jsx"
}

SECRET = re.compile(
    r"""(?i)(api[_-]?key|secret|password|token|access[_-]?key|private[_-]?key)\\s*[:=]\\s*['"]?[^,\\s;]+"""
)

def redact(text):
    text = SECRET.sub(lambda m: m.group(0).split(
        "=")[0].split(":")[0] + "=<REDACTED>", text)
    text = re.sub(
        r'(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+',
        r'\1<REDACTED>', text
    )
    return text

def section(f, title):
    f.write("\n\n" + "=" * 90 + "\n")
    f.write(title + "\n")
    f.write("=" * 90 + "\n")

def run_command(cmd, cwd=ROOT, timeout=600):
    try:
        p = subprocess.run(
            cmd, cwd=cwd, capture_output=True,
            text=True, errors="replace", timeout=timeout
        )
        return (
            "COMMAND: " + " ".join(cmd) +
            "\nEXIT CODE: " + str(p.returncode) +
            "\nSTDOUT:\n" + redact(p.stdout) +
            "\nSTDERR:\n" + redact(p.stderr)
        )
    except Exception:
        return traceback.format_exc()

def main():
    files = []
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            p = Path(base) / name
            if p.suffix.lower() in TEXT_EXT:
                files.append(p)

    files.sort()

    with OUT.open("w", encoding="utf-8") as f:
        section(f, "BEHZAD_AI - COMPLETE PROJECT INTAKE")
        f.write("Generated: " + datetime.now().isoformat() + "\n")
        f.write("Root: " + str(ROOT) + "\n")
        f.write("Database: " + str(DB) + "\n")

        section(f, "1. PROJECT DIRECTORY TREE")
        for p in sorted(ROOT.rglob("*")):
            if any(x in SKIP_DIRS for x in p.parts):
                continue
            try:
                rel = p.relative_to(ROOT)
                if p.is_file():
                    f.write(f"FILE {rel} | {p.stat().st_size} bytes\n")
                elif p.is_dir():
                    f.write(f"DIR  {rel}/\n")
            except Exception:
                pass

        section(f, "2. PROJECT FILE CONTENTS")
        for p in files:
            try:
                data = p.read_text(
                    encoding="utf-8", errors="replace"
                )
                f.write("\n\n--- FILE: " +
                        str(p.relative_to(ROOT)) + " ---\n")
                f.write("SIZE: " + str(p.stat().st_size) + "\n")
                f.write("SHA256: " +
                        hashlib.sha256(p.read_bytes()).hexdigest() +
                        "\n")
                f.write(redact(data))
                f.write("\n--- END FILE ---\n")
            except Exception as e:
                f.write(f"\nREAD ERROR {p}: {e}\n")

        section(f, "3. DATABASE INSPECTION")

        if DB.exists():
            f.write("DATABASE EXISTS\n")
            f.write("SIZE: " + str(DB.stat().st_size) + "\n")
            try:
                uri = DB.as_uri() + "?mode=ro"
                con = sqlite3.connect(uri, uri=True)
                con.row_factory = sqlite3.Row

                f.write("SQLITE VERSION: " +
                        sqlite3.sqlite_version + "\n")

                f.write("\nINTEGRITY CHECK:\n")
                f.write(str(con.execute(
                    "PRAGMA integrity_check"
                ).fetchall()) + "\n")

                f.write("\nFOREIGN KEY CHECK:\n")
                f.write(str(con.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()) + "\n")

                f.write("\nDATABASE VERSION:\n")
                f.write(str(con.execute(
                    "PRAGMA user_version"
                ).fetchone()[0]) + "\n")

                tables = con.execute("""
                    SELECT name, sql
                    FROM sqlite_master
                    WHERE type='table'
                    ORDER BY name
                """).fetchall()

                for table in tables:
                    name = table["name"]
                    if name.startswith("sqlite_"):
                        continue

                    section(f, "TABLE: {name}".format(name=name))
                    f.write("CREATE SQL:\n")
                    f.write(str(table["sql"]) + "\n")

                    columns = con.execute(
                        f'PRAGMA table_info("{name}")'
                    ).fetchall()

                    f.write("\nCOLUMNS:\n")
                    for col in columns:
                        f.write(json.dumps(
                            dict(col), ensure_ascii=False
                        ) + "\n")

                    try:
                        count = con.execute(
                            f'SELECT COUNT(*) FROM "{name}"'
                        ).fetchone()[0]
                        f.write(f"\nTOTAL ROWS: {count}\n")
                    except Exception as e:
                        f.write("COUNT ERROR: " + str(e) + "\n")
                        continue

                    f.write("\nALL TABLE DATA (JSONL):\n")
                    cursor = con.execute(
                        f'SELECT * FROM "{name}"'
                    )
                    for row in cursor:
                        record = dict(row)
                        for key in list(record):
                            if re.search(
                                r'(?i)password|secret|token|api_key|private_key',
                                key
                            ):
                                record[key] = "<REDACTED>"
                        f.write(json.dumps(
                            record, ensure_ascii=False,
                            default=str
                        ) + "\n")

                con.close()
            except Exception:
                f.write("\nDATABASE ERROR:\n")
                f.write(traceback.format_exc())
        else:
            f.write("DATABASE NOT FOUND\n")

        section(f, "4. BACKUP INVENTORY")
        backup = ROOT / "database" / "backups"
        if backup.exists():
            for p in sorted(backup.rglob("*")):
                if p.is_file():
                    f.write(
                        f"{p.relative_to(ROOT)} | {p.stat().st_size} bytes\n"
                    )
        else:
            f.write("BACKUP DIRECTORY NOT FOUND\n")

        section(f, "5. GIT STATUS")
        f.write(run_command(["git", "status", "--short", "--branch"]))
        f.write("\n\nGIT RECENT HISTORY:\n")
        f.write(run_command(["git", "log", "-10", "--oneline"]))

        section(f, "6. PYTHON ENVIRONMENT")
        f.write(run_command(["python", "--version"]))
        f.write(run_command(
            ["python", "-m", "pip", "list", "--format=columns"]
        ))

        section(f, "7. COMPLETE TEST EXECUTION")
        f.write(run_command(
            ["python", "-m", "pytest", "-v", "--tb=long"],
            timeout=900
        ))

        section(f, "8. COLLECTION SUMMARY")
        f.write("Text files collected: " + str(len(files)) + "\n")
        f.write("Database exists: " + str(DB.exists()) + "\n")
        f.write("Report path: " + str(OUT) + "\n")

    print("\nCOLLECTION FINISHED")
    print("REPORT:", OUT)
    print("SIZE:", OUT.stat().st_size, "bytes")

if __name__ == "__main__":
    main()
