#!/data/data/com.termux/files/usr/bin/bash
# DB-01 runner — READ-ONLY audit
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR/.."

DB="${1:-data/db/behzad_ai.db}"

if [ ! -f "$DB" ]; then
    echo "[DB-01] ERROR: database not found: $DB"
    echo "[DB-01] Usage: bash scripts/run_db01.sh /path/to/behzad_ai.db"
    exit 1
fi

exec python3 scripts/db_audit.py "$DB"
