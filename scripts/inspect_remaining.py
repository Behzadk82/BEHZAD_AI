#!/usr/bin/env python3
# READ-ONLY inspection of remaining loose files
import os

DL = "/storage/emulated/0/Download"

FILES = [
    "BEHZAD_AI_CMC_FULL_ANALYSIS_AND_ROADMAP_FA.txt",
    "BEHZAD_AI_CMC_FULL_ANALYSIS_AND_ROADMAP_FA_V2.txt",
    "BEHZAD_AI_LIVE_MARKET_20261211T114005Z.txt",
    "BEHZAD_AI_MISSING_ITEMS_20261211.txt",
    "BEHZAD_AI_PROJECT_AUDIT_20261211.txt",
    "BEHZAD_AI_STAGE01_LIVE_DIAGNOSTIC_20261211_194312.json",
    "DOWNLOAD_FILE_LIST.txt",
    "PHASE07_09_INSTALL.txt",
    "PHASE10_12_INSTALL.txt",
    "README.txt",
    "STAGE08_TEST_FAILURES.txt",
    "نقشه اصلی .txt",
]


def human(n):
    for u in ["B", "KB", "MB"]:
        if abs(n) < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} GB"


for name in FILES:
    p = os.path.join(DL, name)
    if not os.path.exists(p):
        print(f"MISSING: {name}")
        continue

    size = os.path.getsize(p)
    print("=" * 80)
    print(f"FILE: {name}")
    print(f"SIZE: {human(size)}  ({size:,} bytes)")

    try:
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
        print(f"LINES: {len(lines)}")
        print("--- first 15 lines ---")
        for l in lines[:15]:
            print(" ", l.rstrip()[:100])
        print("--- last 5 lines ---")
        for l in lines[-5:]:
            print(" ", l.rstrip()[:100])
    except Exception as e:
        print("ERROR:", e)
    print()


# Special check: PDF (just header)
print("=" * 80)
print("PDF: ipo_iran_1392_1405_a4-1.pdf")
print("=" * 80)
pdf = os.path.join(DL, "ipo_iran_1392_1405_a4-1.pdf")
if os.path.exists(pdf):
    print(f"SIZE: {human(os.path.getsize(pdf))}")
    with open(pdf, "rb") as f:
        head = f.read(8)
    print(f"MAGIC: {head}")
    print("→ PDF (binary). Need pdftext or manual viewing to inspect.")
else:
    print("MISSING")

print()
print("=" * 80)
print("READ-ONLY — NOTHING MODIFIED")
print("=" * 80)
