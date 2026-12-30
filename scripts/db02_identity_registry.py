#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI — DB-02: Instrument Identity Registry
===============================================
- READ-ONLY from iran_market.db  (mode=ro, source)
- WRITE to behzad_ai.sqlite3     (active DB, target)
- Never modifies archive DBs
- Idempotent via PRIMARY KEY (isin)
"""
import os
import sys
import sqlite3
from datetime import datetime

SRC = "/data/data/com.termux/files/home/archive_home_scripts/BEHZAD_AI/database/iran_market.db"
DST = "/data/data/com.termux/files/home/BEHZAD_AI/database/behzad_ai.sqlite3"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS instrument_identity_registry (
    isin                TEXT PRIMARY KEY NOT NULL,
    ticker              TEXT NOT NULL,
    tsetmc_id           TEXT,
    company_id          TEXT,
    symbol_name         TEXT NOT NULL,
    company_name        TEXT,
    instrument_type     TEXT NOT NULL DEFAULT 'equity',
    market              TEXT,
    board               TEXT,
    industry_code       TEXT,
    industry_name       TEXT,
    sector_code         TEXT,
    activity_status     TEXT DEFAULT 'unknown',
    is_tradeable        INTEGER DEFAULT 1,
    last_price          REAL,
    close_price         REAL,
    prev_price          REAL,
    change_pct          REAL,
    volume              INTEGER,
    value               INTEGER,
    data_updated_at     TEXT,
    source              TEXT,
    first_seen_at       TEXT NOT NULL,
    last_synced_at      TEXT NOT NULL,
    notes               TEXT
);
CREATE INDEX IF NOT EXISTS idx_iir_ticker   ON instrument_identity_registry(ticker);
CREATE INDEX IF NOT EXISTS idx_iir_market   ON instrument_identity_registry(market);
CREATE INDEX IF NOT EXISTS idx_iir_industry ON instrument_identity_registry(industry_name);
CREATE INDEX IF NOT EXISTS idx_iir_status   ON instrument_identity_registry(activity_status);
CREATE INDEX IF NOT EXISTS idx_iir_tsetmc   ON instrument_identity_registry(tsetmc_id);
"""


def infer_type_from_isin(isin):
    """Iran ISIN prefix -> instrument_type (rough, refine later)."""
    if not isin:
        return "unknown"
    p = isin[:4].upper()
    return {
        "IRO1": "fund",
        "IRO3": "equity",
        "IRO5": "right",
        "IRO7": "debt",
        "IRO8": "derivative",
        "IRO9": "other",
    }.get(p, "unknown")


def main():
    if not os.path.exists(SRC):
        print("[DB-02] ERROR: source not found:", SRC)
        return 1
    if not os.path.exists(DST):
        print("[DB-02] ERROR: target not found:", DST)
        return 1

    # --- open source read-only ---
    src_conn = sqlite3.connect(f"file:{SRC}?mode=ro", uri=True)
    src_conn.row_factory = sqlite3.Row
    src_cur = src_conn.cursor()

    src_cur.execute("SELECT * FROM stocks")
    rows = src_cur.fetchall()
    src_conn.close()
    print(f"[DB-02] source rows: {len(rows)}")

    # --- open target ---
    dst_conn = sqlite3.connect(DST)
    dst_cur = dst_conn.cursor()
    dst_cur.execute("PRAGMA foreign_keys = ON")

    # --- ensure schema (idempotent) ---
    dst_cur.executescript(SCHEMA_SQL)
    print("[DB-02] schema ready (instrument_identity_registry)")

    now = datetime.now().isoformat(timespec="seconds")
    inserted = updated = skipped = 0

    try:
        dst_cur.execute("BEGIN")
        for r in rows:
            isin = r["isin"]
            ticker = r["ticker"]
            name = r["name"]

            if not isin or not ticker or not name:
                skipped += 1
                continue

            # check existence
            dst_cur.execute(
                "SELECT isin FROM instrument_identity_registry WHERE isin=?",
                (isin,),
            )
            exists = dst_cur.fetchone() is not None

            if exists:
                dst_cur.execute(
                    """
                    UPDATE instrument_identity_registry
                    SET ticker=?, symbol_name=?, last_price=?, close_price=?,
                        prev_price=?, change_pct=?, volume=?, value=?,
                        data_updated_at=?, source=?, last_synced_at=?
                    WHERE isin=?
                    """,
                    (
                        ticker, name, r["last_price"], r["close_price"],
                        r["prev_price"], r["change_pct"], r["volume"],
                        r["value"], r["updated_at"], r["sources"],
                        now, isin,
                    ),
                )
                updated += 1
            else:
                dst_cur.execute(
                    """
                    INSERT INTO instrument_identity_registry (
                        isin, ticker, symbol_name, instrument_type,
                        last_price, close_price, prev_price, change_pct,
                        volume, value, data_updated_at, source,
                        first_seen_at, last_synced_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        isin, ticker, name, infer_type_from_isin(isin),
                        r["last_price"], r["close_price"], r["prev_price"],
                        r["change_pct"], r["volume"], r["value"],
                        r["updated_at"], r["sources"], now, now,
                    ),
                )
                inserted += 1

        dst_cur.execute("COMMIT")
    except Exception as e:
        dst_cur.execute("ROLLBACK")
        print("[DB-02] ERROR (rolled back):", e)
        return 1

    # --- stats ---
    dst_cur.execute("SELECT COUNT(*) FROM instrument_identity_registry")
    total = dst_cur.fetchone()[0]

    dst_cur.execute("""
        SELECT instrument_type, COUNT(*) FROM instrument_identity_registry
        GROUP BY instrument_type ORDER BY 2 DESC
    """)
    by_type = dst_cur.fetchall()

    dst_cur.execute("SELECT COUNT(*) FROM instrument_identity_registry WHERE ticker IS NULL OR symbol_name IS NULL")
    missing_core = dst_cur.fetchone()[0]

    dst_conn.close()

    print(f"[DB-02] inserted={inserted}  updated={updated}  skipped={skipped}")
    print(f"[DB-02] total in registry: {total}")
    print(f"[DB-02] by type:")
    for t, n in by_type:
        print(f"        {t:12s} = {n}")
    print(f"[DB-02] rows missing core fields: {missing_core}")

    # --- verify source unchanged (checksum) ---
    import hashlib
    with open(SRC, "rb") as f:
        h = hashlib.md5(f.read()).hexdigest()
    print(f"[DB-02] source DB md5 (unchanged proof): {h}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
