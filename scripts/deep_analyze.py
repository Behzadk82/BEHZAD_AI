#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI — DB-03 Deep Analysis (NO DATE BIAS)
==============================================
Compare 6 DBs (main + 5 backups) by DATA CONTENT, not dates.

For each DB:
  1. Schema version (schema_migrations)
  2. Row counts for 19 critical tables
  3. NULL % for key columns
  4. Content hash for small critical tables
  5. Latest timestamp of tracking events

READ-ONLY. Zero writes. Zero deletes.
"""

import os
import sys
import glob
import json
import signal
import sqlite3
import hashlib
from datetime import datetime

MAIN = "/data/data/com.termux/files/home/storage/downloads/BEHZAD_AI/database/behzad_ai.sqlite3"
BK_GLOB = "/data/data/com.termux/files/home/storage/downloads/BEHZAD_AI/PROJECT_CONTROL/backups/DB02_TSETMC_IDENTITY_*/behzad_ai_*.sqlite3"
OUT_DIR = "/data/data/com.termux/files/home/BEHZAD_AI/data/reports/audit"

TIMEOUT_SMALL = 30
TIMEOUT_LARGE = 180

CRITICAL = [
    "schema_migrations",
    "instrument_identity_registry",
    "instruments",
    "instrument_identity_aliases",
    "instrument_company_links",
    "company_identity_registry",
    "market_data_records",
    "market_data_batches",
    "market_history_records",
    "market_data_quality_issues",
    "market_observations",
    "ingestion_runs",
    "indicator_definitions",
    "mother_indicator_references",
    "mother_indicator_specs",
    "mother_indicator_execution_registry",
    "data_quality_issues",
    "data_sources",
    "market_data_source_status",
]

NULL_CHECK = {
    "instrument_identity_registry": ["tsetmc_id", "isin", "ticker", "symbol_name", "instrument_type", "market", "industry_name", "activity_status"],
    "instruments": ["tsetmc_id", "isin", "ticker"],
}

# Small tables whose CONTENT we hash to detect value changes
HASH_TABLES = [
    ("instrument_identity_registry", "isin"),
    ("instruments", "instrument_id"),
]

# Tables whose latest timestamp indicates recency of work
LATEST_CHECK = [
    ("ingestion_runs", "started_at"),
    ("market_observations", "observed_at"),
    ("data_quality_issues", "created_at"),
]


class Timeout(Exception):
    pass


def _h(s, f):
    raise Timeout()


def human_size(n):
    n = float(n)
    for u in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024:
            return "{:.2f} {}".format(n, u)
        n /= 1024
    return "{:.2f} PB".format(n)


def open_ro(p):
    return sqlite3.connect("file:{}?mode=ro".format(p), uri=True, timeout=10)


def tq(conn, sql, timeout=TIMEOUT_SMALL, params=()):
    old = signal.signal(signal.SIGALRM, _h)
    try:
        signal.alarm(timeout)
        cur = conn.cursor()
        cur.execute(sql, params)
        r = cur.fetchall()
        signal.alarm(0)
        return r
    except Timeout:
        signal.alarm(0)
        return None
    except Exception:
        signal.alarm(0)
        return None
    finally:
        signal.signal(signal.SIGALRM, old)


def get_pk_column(conn, table):
    r = tq(conn, 'PRAGMA table_info("{}")'.format(table), timeout=5)
    if not r:
        return None
    for row in r:
        if row[5] > 0:  # pk column
            return row[1]
    return None


def table_content_hash(conn, table, pk=None):
    """hash of all rows sorted by pk"""
    if not pk:
        return None
    try:
        old = signal.signal(signal.SIGALRM, _h)
        signal.alarm(TIMEOUT_SMALL)
        cur = conn.cursor()
        cur.execute('SELECT * FROM "{}" ORDER BY "{}"'.format(table, pk))
        h = hashlib.md5()
        n = 0
        for row in cur:
            h.update(repr(row).encode("utf-8"))
            n += 1
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)
        return {"md5": h.hexdigest(), "rows_hashed": n}
    except Timeout:
        signal.alarm(0)
        return {"error": "timeout"}
    except Exception as e:
        signal.alarm(0)
        return {"error": str(e)}


def analyze(path):
    if not os.path.exists(path):
        return {"error": "not found"}

    r = {
        "path": path,
        "size": os.path.getsize(path),
    }

    try:
        conn = open_ro(path)
    except Exception as e:
        return {"error": str(e)}

    # migrations
    r["migrations"] = None
    if tq(conn, "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'", 5):
        m = tq(conn, "SELECT COUNT(*) FROM schema_migrations", 5)
        if m:
            r["migrations"] = m[0][0]
        # try to get max version if column exists
        cols = tq(conn, 'PRAGMA table_info(schema_migrations)', 5)
        if cols:
            colnames = [c[1] for c in cols]
            if "version" in colnames:
                mv = tq(conn, "SELECT MAX(version) FROM schema_migrations", 5)
                if mv:
                    r["migrations_max_version"] = mv[0][0]

    # table count
    tc = tq(conn, "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'", 5)
    r["tables_count"] = tc[0][0] if tc else None

    # critical table counts
    r["tables"] = {}
    for t in CRITICAL:
        info = {}
        res = tq(conn, 'SELECT COUNT(*) FROM "{}"'.format(t), TIMEOUT_SMALL)
        if res is None:
            res = tq(conn, 'SELECT COUNT(*) FROM "{}"'.format(t), TIMEOUT_LARGE)
            if res is not None:
                info["slow"] = True
        if res is not None:
            info["rows"] = res[0][0]
        else:
            info["rows"] = None
            info["timeout"] = True
        r["tables"][t] = info

    # NULL analysis
    for t, cols in NULL_CHECK.items():
        info = r["tables"].get(t, {})
        if not info.get("rows"):
            continue
        tcols = tq(conn, 'PRAGMA table_info("{}")'.format(t), 5)
        actual_cols = [c[1] for c in tcols] if tcols else []
        info["nulls"] = {}
        for col in cols:
            if col not in actual_cols:
                continue
            res = tq(conn, 'SELECT COUNT(*) FROM "{}" WHERE "{}" IS NULL'.format(t, col), TIMEOUT_SMALL)
            if res is not None:
                info["nulls"][col] = res[0][0]

    # content hash for small critical tables
    r["content_hashes"] = {}
    for t, hint_pk in HASH_TABLES:
        info = r["tables"].get(t, {})
        rows = info.get("rows")
        if rows is None or rows == 0:
            continue
        if rows > 200000:  # skip huge
            continue
        pk = hint_pk if hint_pk in [c[1] for c in (tq(conn, 'PRAGMA table_info("{}")'.format(t), 5) or [])] else get_pk_column(conn, t)
        if pk:
            h = table_content_hash(conn, t, pk)
            if h:
                r["content_hashes"][t] = h

    # latest timestamps
    r["latest"] = {}
    for t, hint_col in LATEST_CHECK:
        tcols = tq(conn, 'PRAGMA table_info("{}")'.format(t), 5)
        if not tcols:
            continue
        actual_cols = [c[1] for c in tcols]
        if hint_col not in actual_cols:
            continue
        info = r["tables"].get(t, {})
        rows = info.get("rows")
        if rows is None or rows == 0:
            continue
        res = tq(conn, 'SELECT MAX("{}") FROM "{}"'.format(hint_col, t), 60)
        if res and res[0][0]:
            r["latest"][t] = res[0][0]

    conn.close()
    return r


def print_matrix(all_data):
    paths = list(all_data.keys())
    names = ["MAIN"] + [os.path.basename(p).replace("behzad_ai_", "").replace(".sqlite3", "") for p in paths[1:]]

    print("")
    print("=" * 100)
    print("1) SCHEMA VERSION")
    print("=" * 100)
    print("{:<30s} {:>12s} {:>15s} {:>10s} {:>12s}".format(
        "DB", "migrations", "max_version", "tables", "size"))
    print("-" * 100)
    for n, p in zip(names, paths):
        r = all_data[p]
        if "error" in r:
            print("{:<30s} ERROR: {}".format(n, r["error"]))
            continue
        print("{:<30s} {:>12} {:>15} {:>10} {:>12}".format(
            n,
            str(r.get("migrations", "?")),
            str(r.get("migrations_max_version", "?")),
            str(r.get("tables_count", "?")),
            human_size(r["size"]),
        ))

    print("")
    print("=" * 100)
    print("2) ROW COUNTS PER CRITICAL TABLE")
    print("=" * 100)
    header = "{:<38s}".format("table")
    for n in names:
        header += " {:>14s}".format(n[:12])
    print(header)
    print("-" * len(header))

    for t in CRITICAL:
        row = "{:<38s}".format(t[:38])
        any_data = False
        for n, p in zip(names, paths):
            info = all_data[p].get("tables", {}).get(t, {})
            rv = info.get("rows")
            if rv is None:
                cell = "timeout"
            else:
                cell = "{:,}".format(rv)
                if rv > 0:
                    any_data = True
            row += " {:>14s}".format(cell)
        if any_data:
            print(row)

    print("")
    print("=" * 100)
    print("3) NULL PERCENTAGE IN KEY COLUMNS")
    print("=" * 100)
    for t, cols in NULL_CHECK.items():
        print("")
        print("--- {} ---".format(t))
        header = "{:<28s}".format("column")
        for n in names:
            header += " {:>13s}".format(n[:11])
        print(header)
        print("-" * len(header))
        for col in cols:
            row = "{:<28s}".format(col[:28])
            for n, p in zip(names, paths):
                info = all_data[p].get("tables", {}).get(t, {})
                nulls = info.get("nulls", {}).get(col)
                total = info.get("rows")
                if nulls is None or total is None or total == 0:
                    cell = "-"
                else:
                    pct = 100.0 * nulls / total
                    cell = "{:.1f}%".format(pct)
                row += " {:>13s}".format(cell)
            print(row)

    print("")
    print("=" * 100)
    print("4) CONTENT HASH (detects any value changes)")
    print("=" * 100)
    for t in [h[0] for h in HASH_TABLES]:
        print("")
        print("--- {} ---".format(t))
        for n, p in zip(names, paths):
            h = all_data[p].get("content_hashes", {}).get(t)
            if not h:
                print("  {:<30s} (not hashed)".format(n))
            elif "error" in h:
                print("  {:<30s} error: {}".format(n, h["error"]))
            else:
                print("  {:<30s} {} ({} rows)".format(n, h["md5"][:16], h["rows_hashed"]))

    print("")
    print("=" * 100)
    print("5) LATEST TIMESTAMPS")
    print("=" * 100)
    for t, _ in LATEST_CHECK:
        print("")
        print("--- {} ---".format(t))
        for n, p in zip(names, paths):
            val = all_data[p].get("latest", {}).get(t, "?")
            print("  {:<30s} {}".format(n, val))


def main():
    print("=" * 100)
    print("BEHZAD_AI — DEEP ANALYSIS (NO DATE BIAS)")
    print("=" * 100)
    print("Mode: READ-ONLY")
    print("Time: {}".format(datetime.now().isoformat(timespec="seconds")))
    print("")

    if not os.path.exists(MAIN):
        print("ERROR: main not found")
        return 1

    backups = sorted(glob.glob(BK_GLOB))
    all_paths = [MAIN] + backups

    print("Analyzing {} databases...".format(len(all_paths)))
    print("May take 30-60 minutes for huge tables.")
    print("")

    all_data = {}
    for i, p in enumerate(all_paths, 1):
        name = "MAIN" if p == MAIN else os.path.basename(p)
        print("[{}/{}] {}".format(i, len(all_paths), name), flush=True)
        try:
            all_data[p] = analyze(p)
            n_tables = len(all_data[p].get("tables", {}))
            print("        analyzed ({} tables)".format(n_tables), flush=True)
        except Exception as e:
            all_data[p] = {"error": str(e)}
            print("        ERROR: {}".format(e), flush=True)
        print("", flush=True)

    print_matrix(all_data)

    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(OUT_DIR, "db03_deep_{}.json".format(stamp))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(all_data, f, indent=2, default=str, ensure_ascii=False)
    print("")
    print("Report JSON: {}".format(out))
    print("")
    print("=" * 100)
    print("READ-ONLY — NOTHING WAS MODIFIED")
    print("=" * 100)
    return 0


if __name__ == "__main__":
    sys.exit(main())
