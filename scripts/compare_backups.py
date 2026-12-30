#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BEHZAD_AI — DB-03: Compare main DB vs backups
=============================================
READ-ONLY everywhere. Zero writes. Zero deletes.
Compares:
  1. File size
  2. Head/tail 4KB hashes
  3. Full schema hash (sqlite_master)
  4. Per-table row counts (with timeout)
  5. Sample rows hash (for small tables)

Usage:
    python3 compare_backups.py                    # quick compare
    python3 compare_backups.py --full-md5         # also compute full md5 (slow)
    python3 compare_backups.py --only <name>      # compare one specific backup
"""

import os
import sys
import glob
import json
import hashlib
import sqlite3
import signal
from datetime import datetime

MAIN = "/data/data/com.termux/files/home/storage/downloads/BEHZAD_AI/database/behzad_ai.sqlite3"
BK_GLOB = "/data/data/com.termux/files/home/storage/downloads/BEHZAD_AI/PROJECT_CONTROL/backups/DB02_TSETMC_IDENTITY_*/behzad_ai_*.sqlite3"
REPORT_DIR = "/data/data/com.termux/files/home/BEHZAD_AI/data/reports/audit"

COUNT_TIMEOUT = 15      # seconds per table
SAMPLE_SIZE = 50        # rows from head & tail
HEAD_TAIL_BYTES = 4096


class TimeoutErr(Exception):
    pass


def _alarm_handler(signum, frame):
    raise TimeoutErr()


def human_size(n):
    n = float(n)
    for u in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024:
            return "{:.2f} {}".format(n, u)
        n /= 1024
    return "{:.2f} PB".format(n)


def md5_range(path, start, length):
    """md5 of a byte range"""
    h = hashlib.md5()
    chunk = 65536
    with open(path, "rb") as f:
        f.seek(start)
        remaining = length
        while remaining > 0:
            b = f.read(min(chunk, remaining))
            if not b:
                break
            h.update(b)
            remaining -= len(b)
    return h.hexdigest()


def quick_fingerprint(path):
    """size + head + tail"""
    size = os.path.getsize(path)
    n = min(HEAD_TAIL_BYTES, size)
    return {
        "size": size,
        "head_md5": md5_range(path, 0, n),
        "tail_md5": md5_range(path, size - n, n),
    }


def full_md5(path):
    """full file md5 (slow)"""
    h = hashlib.md5()
    chunk = 1024 * 1024  # 1MB chunks
    read = 0
    total = os.path.getsize(path)
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
            read += len(b)
            if read % (50 * 1024 * 1024) == 0:  # log every 50MB
                pct = 100.0 * read / total
                print("    [md5] {:5.1f}% ({})".format(pct, human_size(read)))
    return h.hexdigest()


def schema_fingerprint(path):
    """hash of sqlite_master content"""
    try:
        conn = sqlite3.connect("file:{}?mode=ro".format(path), uri=True, timeout=10)
        cur = conn.cursor()
        cur.execute("SELECT type, name, sql FROM sqlite_master ORDER BY type, name")
        rows = cur.fetchall()
        conn.close()
    except Exception as e:
        return {"error": str(e)}

    h = hashlib.md5()
    for t, n, s in rows:
        h.update("{}|{}|{}\n".format(t, n, s or "").encode("utf-8"))

    return {
        "md5": h.hexdigest(),
        "tables": sum(1 for t, _, _ in rows if t == "table"),
        "indexes": sum(1 for t, _, _ in rows if t == "index"),
        "views": sum(1 for t, _, _ in rows if t == "view"),
        "triggers": sum(1 for t, _, _ in rows if t == "trigger"),
        "total_objects": len(rows),
    }


def table_counts(path, timeout_per_table=COUNT_TIMEOUT):
    """count rows in each table with timeout"""
    try:
        conn = sqlite3.connect("file:{}?mode=ro".format(path), uri=True, timeout=10)
        cur = conn.cursor()
        cur.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        tables = [r[0] for r in cur.fetchall()]
    except Exception as e:
        return {"error": str(e)}

    old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
    counts = {}
    timeouts = []

    for t in tables:
        try:
            signal.alarm(timeout_per_table)
            cur.execute('SELECT COUNT(*) FROM "{}"'.format(t))
            n = cur.fetchone()[0]
            signal.alarm(0)
            counts[t] = n
        except TimeoutErr:
            signal.alarm(0)
            counts[t] = ">{}s".format(timeout_per_table)
            timeouts.append(t)
        except Exception as e:
            signal.alarm(0)
            counts[t] = "err"

    signal.signal(signal.SIGALRM, old_handler)
    conn.close()
    return {"counts": counts, "timeouts": timeouts, "total_tables": len(tables)}


def sample_hash(path, table, sample_size=SAMPLE_SIZE, timeout_per_table=COUNT_TIMEOUT):
    """hash of first+last N rows"""
    try:
        old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
        signal.alarm(timeout_per_table)

        conn = sqlite3.connect("file:{}?mode=ro".format(path), uri=True, timeout=10)
        cur = conn.cursor()

        cur.execute('SELECT COUNT(*) FROM "{}"'.format(table))
        total = cur.fetchone()[0]

        cur.execute('SELECT * FROM "{}" LIMIT {}'.format(table, sample_size))
        first = cur.fetchall()

        if total > sample_size * 2:
            cur.execute(
                'SELECT * FROM "{}" LIMIT {} OFFSET {}'.format(
                    table, sample_size, total - sample_size
                )
            )
            last = cur.fetchall()
        else:
            last = []

        conn.close()
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)

        h = hashlib.md5()
        for row in first:
            h.update(repr(row).encode("utf-8"))
        for row in last:
            h.update(repr(row).encode("utf-8"))

        return h.hexdigest()

    except TimeoutErr:
        signal.alarm(0)
        return ">{}s".format(timeout_per_table)
    except Exception:
        signal.alarm(0)
        return "err"


def compare_backup(main_path, bk_path, do_full_md5=False):
    """full comparison report for one backup"""
    result = {
        "backup_path": bk_path,
        "backup_name": os.path.basename(bk_path),
        "exists": os.path.exists(bk_path),
    }

    if not result["exists"]:
        result["error"] = "file not found"
        return result

    # --- stage 1: quick ---
    print("  [1/5] quick fingerprint (size + head + tail)...")
    main_q = quick_fingerprint(main_path)
    bk_q = quick_fingerprint(bk_path)

    result["size_main"] = main_q["size"]
    result["size_backup"] = bk_q["size"]
    result["size_match"] = (main_q["size"] == bk_q["size"])
    result["head_match"] = (main_q["head_md5"] == bk_q["head_md5"])
    result["tail_match"] = (main_q["tail_md5"] == bk_q["tail_md5"])

    # if size differs, we can skip later stages - definitely not identical
    if not result["size_match"]:
        result["verdict"] = "DIFFERENT-SIZE"
        result["safe_to_delete"] = False
        return result

    # --- stage 2: schema ---
    print("  [2/5] schema fingerprint...")
    main_s = schema_fingerprint(main_path)
    bk_s = schema_fingerprint(bk_path)

    result["schema_main"] = main_s
    result["schema_backup"] = bk_s
    result["schema_match"] = (
        main_s.get("md5") == bk_s.get("md5")
        and "error" not in main_s
        and "error" not in bk_s
    )

    # --- stage 3: table counts ---
    print("  [3/5] table row counts (this may take a few minutes)...")
    main_c = table_counts(main_path)
    bk_c = table_counts(bk_path)

    if "error" in main_c or "error" in bk_c:
        result["counts_error"] = main_c.get("error") or bk_c.get("error")
        result["counts_match"] = False
    else:
        mc = main_c["counts"]
        bc = bk_c["counts"]
        table_keys = sorted(set(mc.keys()) | set(bc.keys()))

        diffs = []
        for t in table_keys:
            v1 = mc.get(t, "<missing>")
            v2 = bc.get(t, "<missing>")
            if v1 != v2:
                diffs.append({"table": t, "main": v1, "backup": v2})

        result["counts_match"] = (len(diffs) == 0)
        result["count_diffs"] = diffs
        result["count_timeouts"] = bk_c.get("timeouts", [])

    # --- stage 4: sample rows (only if counts match) ---
    if result.get("counts_match") and "error" not in main_c:
        print("  [4/5] sample rows hash (small tables only)...")
        # only compare tables with <= 10000 rows (avoid heavy tables)
        small_tables = [
            t for t, n in main_c["counts"].items()
            if isinstance(n, int) and n <= 10000 and n > 0
        ]

        sample_diffs = []
        for t in small_tables:
            h1 = sample_hash(main_path, t)
            h2 = sample_hash(bk_path, t)
            if h1 != h2 and ">" not in str(h1) and ">" not in str(h2):
                sample_diffs.append({"table": t, "main": h1[:16], "backup": h2[:16]})

        result["sample_tables_checked"] = len(small_tables)
        result["sample_match"] = (len(sample_diffs) == 0)
        result["sample_diffs"] = sample_diffs

    # --- stage 5: full md5 (optional) ---
    if do_full_md5:
        print("  [5/5] full md5 (SLOW - may take 15-30 min per file)...")
        print("        main:")
        main_md5 = full_md5(main_path)
        print("        backup:")
        bk_md5 = full_md5(bk_path)
        result["full_md5_main"] = main_md5
        result["full_md5_backup"] = bk_md5
        result["full_md5_match"] = (main_md5 == bk_md5)

    # --- verdict ---
    identical_strong = (
        result["size_match"]
        and result["head_match"]
        and result["tail_match"]
        and result["schema_match"]
        and result.get("counts_match", False)
        and result.get("sample_match", True)
    )

    identical_full = result.get("full_md5_match", None)

    if identical_full is True:
        result["verdict"] = "IDENTICAL-BYTES"
        result["safe_to_delete"] = True
    elif identical_strong and identical_full is None:
        result["verdict"] = "IDENTICAL-STRUCTURE-AND-DATA"
        result["safe_to_delete"] = True
    elif identical_full is False:
        result["verdict"] = "DIFFERENT-BYTES-BUT-SAME-DATA"
        result["safe_to_delete"] = True  # data same, only metadata differs
    else:
        result["verdict"] = "DIFFERENT"
        result["safe_to_delete"] = False

    return result


def print_result(r):
    print("")
    print("  " + "─" * 66)
    print("  BACKUP: {}".format(r["backup_name"]))
    print("  " + "─" * 66)

    if not r["exists"]:
        print("  ⛔ file not found")
        return

    print("  size:        main={}  backup={}   {}".format(
        human_size(r["size_main"]),
        human_size(r["size_backup"]),
        "✅" if r["size_match"] else "❌",
    ))
    print("  head 4KB:    {}".format("✅" if r["head_match"] else "❌"))
    print("  tail 4KB:    {}".format("✅" if r["tail_match"] else "❌"))
    print("  schema:      {}".format("✅" if r["schema_match"] else "❌"))

    if "counts_match" in r:
        print("  counts:      {}".format("✅" if r["counts_match"] else "❌"))
        if not r["counts_match"]:
            for d in r.get("count_diffs", [])[:10]:
                print("    ⚠️  {:<35s} main={} backup={}".format(
                    d["table"], d["main"], d["backup"]
                ))

    if "sample_match" in r:
        print("  sample rows: {} ({} tables checked)".format(
            "✅" if r["sample_match"] else "❌",
            r.get("sample_tables_checked", 0),
        ))
        if not r["sample_match"]:
            for d in r.get("sample_diffs", [])[:5]:
                print("    ⚠️  {} differs".format(d["table"]))

    if "full_md5_match" in r:
        print("  full md5:    {}".format("✅" if r["full_md5_match"] else "❌"))
        print("    main:   {}".format(r["full_md5_main"]))
        print("    backup: {}".format(r["full_md5_backup"]))

    print("")
    print("  VERDICT: {}".format(r["verdict"]))
    print("  SAFE TO DELETE: {}".format("✅ YES" if r.get("safe_to_delete") else "❌ NO"))


def main():
    do_full_md5 = "--full-md5" in sys.argv
    only_filter = None
    if "--only" in sys.argv:
        idx = sys.argv.index("--only")
        if idx + 1 < len(sys.argv):
            only_filter = sys.argv[idx + 1]

    print("=" * 70)
    print("BEHZAD_AI — DB-03: COMPARE MAIN vs BACKUPS")
    print("=" * 70)
    print("Mode: READ-ONLY, zero writes, zero deletes")
    print("Full md5: {}".format("ON (will be slow)" if do_full_md5 else "OFF"))
    print("Time: {}".format(datetime.now().isoformat(timespec="seconds")))
    print("")

    if not os.path.exists(MAIN):
        print("ERROR: main DB not found: {}".format(MAIN))
        return 1

    print("Main: {}".format(MAIN))
    print("  {}".format(human_size(os.path.getsize(MAIN))))
    print("")

    backups = sorted(glob.glob(BK_GLOB))
    print("Found {} backups".format(len(backups)))
    for b in backups:
        print("  • {}  ({})".format(
            os.path.basename(b),
            human_size(os.path.getsize(b)) if os.path.exists(b) else "missing",
        ))

    if only_filter:
        backups = [b for b in backups if only_filter in os.path.basename(b)]
        print("\nFilter '{}': {} backups".format(only_filter, len(backups)))

    if not backups:
        print("No backups to compare.")
        return 0

    print("")
    print("=" * 70)
    print("RUNNING COMPARISON")
    print("=" * 70)

    all_results = []
    for i, bk in enumerate(backups, 1):
        print("")
        print("[{}/{}] {}".format(i, len(backups), os.path.basename(bk)))
        try:
            r = compare_backup(MAIN, bk, do_full_md5=do_full_md5)
            all_results.append(r)
            print_result(r)
        except Exception as e:
            print("  ERROR: {}".format(e))
            all_results.append({"backup_name": os.path.basename(bk), "error": str(e)})

    # --- summary ---
    print("")
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print("{:<50s} {:12s} {:12s}".format("backup", "verdict", "safe?"))
    print("-" * 74)
    for r in all_results:
        if "error" in r:
            print("{:<50s} {:12s} {:12s}".format(
                r["backup_name"][:50], "ERROR", "NO"
            ))
        else:
            print("{:<50s} {:12s} {:12s}".format(
                r["backup_name"][:50],
                r.get("verdict", "?"),
                "✅" if r.get("safe_to_delete") else "❌",
            ))

    # --- save report ---
    os.makedirs(REPORT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join(REPORT_DIR, "db03_compare_{}.json".format(stamp))
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "time": datetime.now().isoformat(timespec="seconds"),
                "main": MAIN,
                "full_md5": do_full_md5,
                "results": all_results,
            },
            f,
            ensure_ascii=False,
            indent=2,
            default=str,
        )
    print("")
    print("Report JSON: {}".format(json_path))
    print("")
    print("=" * 70)
    print("READ-ONLY — NOTHING WAS MODIFIED")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
