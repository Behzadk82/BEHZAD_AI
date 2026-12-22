#!/usr/bin/env python3
# READ-ONLY inspection of 5 biggest loose files
import os
import tarfile
import zipfile

ROOT = "/storage/emulated/0/Download"

FILES = [
    "BEHZAD_AI_FULL_PROJECT_DATA.txt",
    "BEHZAD_AI_STAGE09_SOURCE.tar.gz",
    "BEHZAD_AI_SOURCE.tar.gz",
    "BEHZAD_AI_FINAL_CURRENT_SOURCE.tar.gz",
    "BEHZAD_AI_LATEST_SOURCE.tar.gz",
]


def human(n):
    for u in ["B", "KB", "MB", "GB"]:
        if abs(n) < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


for name in FILES:
    p = os.path.join(ROOT, name)
    if not os.path.exists(p):
        print(f"MISSING: {name}")
        continue

    size = os.path.getsize(p)
    print("=" * 80)
    print(f"FILE: {name}")
    print(f"SIZE: {human(size)}")
    print(f"MTIME: {os.path.getmtime(p)}")
    print("=" * 80)

    # ─── .txt: show head/tail ───
    if name.endswith(".txt"):
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            print(f"LINES: {len(lines)}")
            print("--- first 25 lines ---")
            for l in lines[:25]:
                print(" ", l.rstrip()[:120])
            print("--- last 10 lines ---")
            for l in lines[-10:]:
                print(" ", l.rstrip()[:120])
            # keywords
            for kw in ["isin", "ticker", "market_history", "instrument_identity",
                       "table", "CREATE TABLE", "INSERT INTO"]:
                cnt = sum(1 for l in lines if kw.lower() in l.lower())
                if cnt:
                    print(f"  keyword '{kw}': {cnt} lines")
        except Exception as e:
            print("ERROR:", e)

    # ─── .tar.gz: list top-level ───
    elif name.endswith(".tar.gz"):
        try:
            with tarfile.open(p, "r:gz") as t:
                members = t.getmembers()
            print(f"ENTRIES: {len(members)}")
            # top-level dirs/files
            tops = {}
            for m in members:
                parts = m.name.split("/")
                top = parts[0] if parts else m.name
                tops.setdefault(top, {"count": 0, "size": 0})
                tops[top]["count"] += 1
                tops[top]["size"] += m.size
            print("--- top-level (count, size) ---")
            for top, info in sorted(tops.items(), key=lambda x: -x[1]["size"])[:15]:
                print(f"  {info['count']:5d} files  {human(info['size']):>10s}  {top}")
            print("--- sample 15 entries ---")
            for m in members[:15]:
                print(f"  {human(m.size):>10s}  {m.name}")
        except Exception as e:
            print("ERROR:", e)

    print()
