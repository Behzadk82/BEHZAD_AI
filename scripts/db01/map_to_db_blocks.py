#!/usr/bin/env python3
"""DB-01: نگاشت جداول موجود به بلوک‌های DB-02..DB-11 و تولید نقشه اجرایی."""
import sqlite3, json, re
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
OUT_DIR = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/db01_audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

# الگوهای نام‌گذاری -> بلوک
BLOCK_PATTERNS = [
    ("DB-02 Identity",       [r"instrument", r"identity", r"company", r"symbol", r"issuer", r"codal_identity", r"tse", r"tsetmc"]),
    ("DB-03 Raw Ingestion",  [r"source", r"payload", r"batch", r"ingestion", r"raw_"]),
    ("DB-04 Market Current", [r"market_watch", r"quote", r"last_price", r"snapshot"]),
    ("DB-05 Market History", [r"market_data_record", r"daily", r"history", r"adjusted", r"ohlc", r"candle"]),
    ("DB-06 Ownership",      [r"shareholder", r"ownership", r"real_", r"legal_", r"block_trade"]),
    ("DB-07 Codal Docs",     [r"codal", r"announcement", r"document_", r"attachment"]),
    ("DB-08 Financials",     [r"financial", r"income_statement", r"balance_sheet", r"cash_flow", r"fundamental", r"ratio"]),
    ("DB-09 Events Macro",   [r"event", r"dividend", r"capital_increase", r"agm", r"macro", r"index", r"industry", r"calendar"]),
    ("DB-10 News Derivatives", [r"news", r"sentiment", r"derivative", r"future", r"option", r"microstructure", r"orderbook"]),
    ("DB-11 Quality",        [r"quality", r"provenance", r"validation", r"data_contract"]),
]

def classify(name):
    n = name.lower()
    for block, pats in BLOCK_PATTERNS:
        for p in pats:
            if re.search(p, n):
                return block
    return "UNCLASSIFIED"

def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
    cur = con.cursor()
    tables = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()]

    mapping = {}
    for t in tables:
        block = classify(t)
        n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        mapping.setdefault(block, []).append({"table": t, "rows": n})

    out = {"timestamp": TS, "mapping": mapping}
    out_path = OUT_DIR / f"db01_block_map_{TS}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # خلاصه متنی
    txt_path = OUT_DIR / f"db01_block_map_{TS}.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        for block, items in sorted(mapping.items()):
            total = sum(x["rows"] for x in items)
            f.write(f"\n=== {block} ({len(items)} جدول، {total} رکورد) ===\n")
            for it in items:
                f.write(f"  {it['rows']:>10}  {it['table']}\n")

    print(f"نقشه بلوک‌ها: {txt_path}")
    print(f"JSON:         {out_path}")
    for block, items in sorted(mapping.items()):
        print(f"  {block}: {len(items)} جدول")
    con.close()

if __name__ == "__main__":
    main()
