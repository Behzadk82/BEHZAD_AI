#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# READ-ONLY inspection of iran_market.db → stocks table
import sqlite3

DB = "/data/data/com.termux/files/home/archive_home_scripts/BEHZAD_AI/database/iran_market.db"

conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# ---- 1) schema ----
cur.execute("PRAGMA table_info(stocks)")
cols = cur.fetchall()
print("=== stocks SCHEMA ({} cols) ===".format(len(cols)))
for c in cols:
    print("  {:2d}  {:35s}  {:15s}  pk={} notnull={} default={}".format(
        c["cid"], c["name"], c["type"], c["pk"], c["notnull"], c["dflt_value"]))

# ---- 2) counts ----
cur.execute("SELECT COUNT(*) AS n FROM stocks")
print("\n=== ROWS ===")
print("  total = {}".format(cur.fetchone()["n"]))

# ---- 3) sample row (full) ----
print("\n=== SAMPLE ROW (first) ===")
cur.execute("SELECT * FROM stocks LIMIT 1")
row = cur.fetchone()
for k in row.keys():
    v = row[k]
    s = "NULL" if v is None else str(v)
    if len(s) > 90:
        s = s[:87] + "..."
    print("  {:35s} = {}".format(k, s))

# ---- 4) unique counts for likely classification columns ----
colnames = [c["name"] for c in cols]
print("\n=== KEY COLUMN DETECTION ===")
for k in ["id", "tsetmc", "isin", "symbol", "name", "company", "market",
          "board", "industry", "sector", "type", "status", "active"]:
    matches = [c for c in colnames if k.lower() in c.lower()]
    print("  {:15s} -> {}".format(k, matches if matches else "NOT FOUND"))

conn.close()
print("\n[DONE] read-only. nothing modified.")
