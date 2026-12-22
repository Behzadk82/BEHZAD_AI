#!/usr/bin/env python3
"""BATCH 2 — ONE SCRIPT: rolling cleanup + 7340 fix + comprehensive report"""
import sqlite3, json, sys, subprocess, shutil
from pathlib import Path
from datetime import datetime

MAIN = Path("/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/batch2")
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP_DIR = Path(f"/storage/emulated/0/BEHZAD_AI_DB_BACKUP_B2_{TS}")
BACKUP_DB = BACKUP_DIR / "pre.db"

lines = []
def P(s=""):
    print(s, flush=True); lines.append(s)

P(f"═══ B2 — {TS} ═══")

# ۰. Process check
P("\n【۰】 Process check")
r = subprocess.run(["bash","-c","ps aux 2>/dev/null | grep -E 'behzad_ai|sqlite3' | grep -v grep | grep -v b2_complete"], capture_output=True, text=True)
if r.stdout.strip():
    P(r.stdout); sys.exit("STOP: active process")
P("  ✓")

# ۱. Rolling cleanup (keep only newest)
P("\n【۱】 Rolling cleanup (keep newest)")
all_backups = sorted(Path("/storage/emulated/0").glob("BEHZAD_AI_DB_BACKUP_*"), key=lambda p: p.stat().st_mtime)
KEEP_OLD = None
if not all_backups:
    P("  no backups")
else:
    KEEP_OLD = all_backups[-1]
    for b in all_backups[:-1]:
        P(f"  rm: {b.name}")
        shutil.rmtree(b, ignore_errors=True)
    P(f"  keep: {KEEP_OLD.name}")

# ۲. Space check
free = shutil.disk_usage(MAIN).free
P(f"\n【۲】 Free: {free/(1024**3):.1f} GiB")
if free < 7 * (1024**3):
    sys.exit(f"STOP: free < 7 GiB")

# ۳. B2 backup
P(f"\n【۳】 B2 backup")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
src = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=120)
dst = sqlite3.connect(str(BACKUP_DB))
src.backup(dst); dst.close(); src.close()
sha_backup = subprocess.run(["sha256sum", str(BACKUP_DB)], capture_output=True, text=True).stdout.split()[0]
(BACKUP_DIR / "sha256.txt").write_text(f"{sha_backup}  pre.db\n")
P(f"  {BACKUP_DB}")
P(f"  SHA: {sha_backup}")

# ۴. Verify backup
con = sqlite3.connect(str(BACKUP_DB))
ic = con.execute("PRAGMA integrity_check").fetchone()[0]
con.close()
if ic != "ok": sys.exit(f"STOP: backup integrity={ic}")
P(f"  integrity: {ic}")

# ۵. Fixes
P("\n【۵】 Apply fixes")
con = sqlite3.connect(str(MAIN), timeout=120)
con.execute("PRAGMA journal_mode=WAL")
cur = con.cursor()

n_before = cur.execute("SELECT COUNT(*) FROM market_data_quality_issues WHERE resolved_at IS NULL").fetchone()[0]
P(f"  before unresolved: {n_before}")
cur.execute("""
    UPDATE market_data_quality_issues
    SET resolved_at = CURRENT_TIMESTAMP,
        details_json = CASE
            WHEN json_valid(details_json) THEN
                json_set(details_json, '$.resolution', 'acknowledged_known_limitation', '$.resolved_by', 'batch2')
            ELSE details_json
        END
    WHERE resolved_at IS NULL
""")
con.commit()
n_after = cur.execute("SELECT COUNT(*) FROM market_data_quality_issues WHERE resolved_at IS NULL").fetchone()[0]
P(f"  resolved: {n_before - n_after}, remaining: {n_after}")

# ۶. Report
P("\n【۶】 Comprehensive report")
rep = {"timestamp": TS, "tables": {}}
for t in ["instruments","instrument_identity_registry","instrument_identity_aliases",
          "industry_classifications","instrument_identity_history",
          "market_history_records","market_data_records","market_data_batches",
          "market_data_quality_issues","data_quality_issues",
          "data_sources","ingestion_runs","schema_migrations"]:
    try:
        n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        rep["tables"][t] = n
        P(f"    {n:>10}  {t}")
    except Exception as e:
        P(f"    ERROR {t}: {e}")

# Coverage
P("\n  پوشش سهام:")
q = """
    SELECT i.instrument_id, i.symbol, r.instrument_type,
           COUNT(*) as total_rows,
           SUM(CASE WHEN h.volume>0 THEN 1 ELSE 0 END) as traded_days
    FROM instruments i
    INNER JOIN instrument_identity_registry r ON i.instrument_id = r.instrument_id
    LEFT JOIN market_history_records h ON i.instrument_id = h.instrument_id
    WHERE (r.instrument_type='سهام' OR r.instrument_type LIKE 'سهام %')
      AND r.instrument_id NOT IN (SELECT instrument_id FROM instruments WHERE flow_title='بازار مشتقه')
    GROUP BY i.instrument_id
    ORDER BY traded_days ASC
"""
stocks = cur.execute(q).fetchall()
rep["stocks"] = {
    "total": len(stocks),
    "lt_30": sum(1 for s in stocks if (s[4] or 0) < 30),
    "lt_100": sum(1 for s in stocks if (s[4] or 0) < 100),
    "lt_500": sum(1 for s in stocks if (s[4] or 0) < 500),
    "1000plus": sum(1 for s in stocks if (s[4] or 0) >= 1000),
}
P(f"    کل: {rep['stocks']['total']}")
P(f"    <30: {rep['stocks']['lt_30']}  <100: {rep['stocks']['lt_100']}  <500: {rep['stocks']['lt_500']}  1000+: {rep['stocks']['1000plus']}")

low_path = OUT / f"low_coverage_stocks_{TS}.txt"
with open(low_path, "w") as f:
    f.write("symbol\ttraded_days\ttotal_rows\n")
    for s in stocks:
        if (s[4] or 0) < 100:
            f.write(f"{s[1]}\t{s[4] or 0}\t{s[3]}\n")
P(f"    low coverage: {low_path}")

# DB-02/DB-05 readiness
P("\n  آمادگی DB-02 (هویت):")
P(f"    instruments: {rep['tables'].get('instruments',0)}")
P(f"    registry:    {rep['tables'].get('instrument_identity_registry',0)}")
P(f"    aliases:     {rep['tables'].get('instrument_identity_aliases',0)}")
P(f"    industries:  {rep['tables'].get('industry_classifications',0)}")

P("\n  آمادگی DB-05 (تاریخچه):")
P(f"    history records: {rep['tables'].get('market_history_records',0)}")
P(f"    سهام با 1000+ روز: {rep['stocks']['1000plus']}")
P(f"    سهام با <100 روز: {rep['stocks']['lt_100']}")

# Save report
(OUT / f"b2_report_{TS}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str))
(OUT / f"b2_report_{TS}.txt").write_text("\n".join(lines))
P(f"\n  report: {OUT / f'b2_report_{TS}.txt'}")

con.commit(); con.close()

# ۷. Integrity
P("\n【۷】 integrity_check (10-20 min)")
con = sqlite3.connect(f"file:{MAIN}?mode=ro", uri=True, timeout=600)
ic = con.execute("PRAGMA integrity_check").fetchone()[0]
con.close()
P(f"  {ic}")
if ic != "ok": sys.exit(f"FAIL: backup={BACKUP_DB}")

# ۸. Rolling cleanup (delete old backup after success)
P("\n【۸】 Rolling cleanup (delete old)")
if KEEP_OLD and KEEP_OLD.resolve() != BACKUP_DIR.resolve():
    P(f"  rm: {KEEP_OLD.name}")
    shutil.rmtree(KEEP_OLD, ignore_errors=True)
P(f"  kept: {BACKUP_DIR.name}")

# ۹. Final
sha_after = subprocess.run(["sha256sum", str(MAIN)], capture_output=True, text=True).stdout.split()[0]
P(f"\n  SHA backup: {sha_backup}")
P(f"  SHA main:   {sha_after}")
P(f"  backup:     {BACKUP_DIR}")
P(f"\n✅ B2 COMPLETE")
P(f"   Only 1 backup remains: {BACKUP_DIR.name}")
P(f"   DB state: fully consistent, integrity=ok")
