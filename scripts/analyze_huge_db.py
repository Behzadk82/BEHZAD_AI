#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Analyze a potentially huge SQLite DB — READ-ONLY, with timeouts.
Never modifies anything. Safe on 6+ GB files.
"""
import os
import sys
import sqlite3
import signal
from datetime import datetime


class Timeout(Exception):
    pass


def _th(signum, frame):
    raise Timeout()


def human_size(n):
    for u in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024:
            return f"{n:.2f} {u}"
        n /= 1024
    return f"{n:.2f} PB"


def analyze(db_path, count_timeout=30):
    if not os.path.exists(db_path):
        print(f"ERROR: not found: {db_path}")
        return 1

    size = os.path.getsize(db_path)
    print("=" * 70)
    print(f"DB: {db_path}")
    print(f"Size: {human_size(size)} ({size:,} bytes)")
    print(f"Time: {datetime.now().isoformat(timespec='seconds')}")
    print("=" * 70)

    uri = f"file:{db_path}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=10)
    except Exception as e:
        print(f"ERROR: {e}")
        return 1

    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Integrity quick
    try:
        cur.execute("PRAGMA quick_check")
        print("quick_check:", cur.fetchone()[0])
    except Exception as e:
        print(f"quick_check: {e}")

    # Page info
    try:
        cur.execute("PRAGMA page_count")
        pages = cur.fetchone()[0]
        cur.execute("PRAGMA page_size")
        ps = cur.fetchone()[0]
        print(f"pages: {pages:,} x {ps} = {human_size(pages * ps)}")
    except Exception as e:
        print(f"page info: {e}")

    # Table list
    cur.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    tables = [r[0] for r in cur.fetchall()]
    print(f"\nTables: {len(tables)}")

    # Stats from sqlite_stat1
    stat1 = {}
    try:
        cur.execute("SELECT tbl, stat FROM sqlite_stat1")
        for r in cur.fetchall():
            stat1[r[0]] = r[1]
    except Exception:
        pass
    if stat1:
        print(f"(sqlite_stat1 available for {len(stat1)} tables)")

    # dbstat availability
    has_dbstat = False
    try:
        cur.execute(
            "SELECT COUNT(*) FROM sqlite_master "
            "WHERE name='dbstat'"
        )
        has_dbstat = cur.fetchone()[0] > 0
        if not has_dbstat:
            cur.execute("PRAGMA compile_options")
            for r in cur.fetchall():
                if "ENABLE_DBSTAT" in r[0]:
                    has_dbstat = True
                    break
    except Exception:
        pass

    old_handler = signal.signal(signal.SIGALRM, _th)

    print("\n" + "=" * 70)
    print(f"{'table':40s} {'rows':>15s} {'cols':>5s} {'size':>12s}")
    print("-" * 70)

    total_size = 0
    for tname in tables:
        # columns
        try:
            cur.execute(f'PRAGMA table_info("{tname}")')
            ncols = len(cur.fetchall())
        except Exception:
            ncols = "?"

        # count with timeout
        count_s = "?"
        rows_est = 0
        try:
            signal.alarm(count_timeout)
            cur.execute(f'SELECT COUNT(*) FROM "{tname}"')
            n = cur.fetchone()[0]
            signal.alarm(0)
            count_s = f"{n:,}"
            rows_est = n
        except Timeout:
            signal.alarm(0)
            if tname in stat1:
                try:
                    rows_est = int(stat1[tname].split()[0])
                    count_s = f"~{rows_est:,} (stat1)"
                except Exception:
                    count_s = f">{count_timeout}s"
            else:
                count_s = f">{count_timeout}s"
        except Exception as e:
            signal.alarm(0)
            count_s = "err"

        # per-table size via dbstat
        size_s = "?"
        if has_dbstat:
            try:
                cur.execute(
                    "SELECT sum(pgsize) FROM dbstat WHERE name = ?",
                    (tname,),
                )
                pg = cur.fetchone()[0]
                if pg:
                    size_s = human_size(pg)
                    total_size += pg
            except Exception:
                pass

        print(f"{tname:40s} {count_s:>15s} {str(ncols):>5s} {size_s:>12s}")

    signal.signal(signal.SIGALRM, old_handler)

    if total_size:
        print(f"\nTotal estimated: {human_size(total_size)}")

    # Indexes
    try:
        cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='index'")
        print(f"\nIndexes: {cur.fetchone()[0]}")
    except Exception:
        pass

    try:
        cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='view'")
        print(f"Views: {cur.fetchone()[0]}")
    except Exception:
        pass

    try:
        cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger'")
        print(f"Triggers: {cur.fetchone()[0]}")
    except Exception:
        pass

    conn.close()
    print("\n" + "=" * 70)
    print("READ-ONLY ANALYSIS COMPLETE — NOTHING MODIFIED")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: analyze_huge_db.py /path/to/db.sqlite3")
        sys.exit(1)
    sys.exit(analyze(sys.argv[1]))
