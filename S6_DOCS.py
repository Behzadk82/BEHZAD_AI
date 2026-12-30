#!/usr/bin/env python3
"""Update docs with final stats — safe, no f-strings, no backslashes"""
import sqlite3
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
DOCS = Path("/storage/emulated/0/Download/BEHZAD_AI/docs")
DOCS.mkdir(exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

con = sqlite3.connect(DB, timeout=60)
cur = con.cursor()

def count(t):
    try: return cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
    except Exception: return 0

TABLES = [
    "market_history_records", "instruments", "indicator_calculation_runs",
    "final_signals", "risk_metrics_snapshots", "valuation_snapshots_v2",
    "derivative_contracts", "shareholder_snapshots", "company_documents",
    "news_items", "event_calendar", "macro_series", "industry_rotation_history",
    "technical_patterns", "ml_stock_predictions", "microstructure_calculation_runs",
    "industry_peer_comparison", "industry_correlation_matrix",
    "company_industry_rankings", "market_sentiment_items",
    "event_impacts", "portfolio_optimization_results", "analyst_competency_matrix",
]

stats = {}
for tbl in TABLES:
    stats[tbl] = count(tbl)

ml_auc = None
try:
    r = cur.execute("SELECT auc FROM ml_model_runs ORDER BY trained_at DESC LIMIT 1").fetchone()
    if r: ml_auc = r[0]
except Exception: pass

ml_run = None
try:
    r = cur.execute("SELECT run_id FROM ml_stock_predictions ORDER BY pred_id DESC LIMIT 1").fetchone()
    if r: ml_run = r[0]
except Exception: pass

total_rows = sum(stats.values())

# ─── PROJECT_STATUS.md
lines = []
lines.append("# BEHZAD_AI - PROJECT STATUS")
lines.append("")
lines.append("Generated: " + TS)
lines.append("")
lines.append("## Database")
lines.append("")
lines.append("SQLite: database/behzad_ai.sqlite3")
lines.append("")
lines.append("Total rows across all tables: " + str(total_rows))
lines.append("")
lines.append("## Data Tables")
lines.append("")
lines.append("| Table | Records |")
lines.append("|---|---|")
sorted_tables = sorted(stats.keys(), key=lambda k: -stats[k])
for t in sorted_tables:
    lines.append("| " + t + " | " + str(stats[t]) + " |")

if ml_auc is not None:
    lines.append("")
    lines.append("## ML Model")
    lines.append("")
    lines.append("- AUC: " + str(ml_auc))
    if ml_run:
        lines.append("- Last run: " + str(ml_run))

lines.append("")
lines.append("## Documentation")
lines.append("")
lines.append("- docs/PROJECT_STATUS.md")
lines.append("- docs/CHANGELOG.md")
lines.append("- docs/FINAL_REPORT.txt")
lines.append("- docs/NANSEN_VS_BEHZAD_AI.txt")

(DOCS / "PROJECT_STATUS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote docs/PROJECT_STATUS.md")

# ─── CHANGELOG.md
cl = []
cl.append("# CHANGELOG")
cl.append("")
cl.append("## " + TS)
cl.append("")
cl.append("### Data collected (top 15 tables)")
cl.append("")
for t in sorted_tables[:15]:
    if stats[t] > 0:
        cl.append("- " + t + ": " + str(stats[t]) + " rows")

if ml_auc is not None:
    cl.append("")
    cl.append("### ML Model")
    cl.append("")
    cl.append("- AUC: " + str(ml_auc))
    if ml_run:
        cl.append("- Last run: " + str(ml_run))

cl.append("")
cl.append("### Dashboards")
cl.append("")
cl.append("- reports/stage19/FINAL_DASHBOARD.html")
cl.append("- reports/stage19/dashboards/ (5 JSON)")

(DOCS / "CHANGELOG.md").write_text("\n".join(cl) + "\n", encoding="utf-8")
print("wrote docs/CHANGELOG.md")

# ─── FINAL_REPORT.txt
fr = []
fr.append("FINAL REPORT - " + TS)
fr.append("")
fr.append("Total tables: " + str(len(stats)))
fr.append("Total rows: " + str(total_rows))
fr.append("")
fr.append("Per table:")
for t in sorted_tables:
    if stats[t] > 0:
        fr.append("  " + t + ": " + str(stats[t]))

(DOCS / "FINAL_REPORT.txt").write_text("\n".join(fr) + "\n", encoding="utf-8")
print("wrote docs/FINAL_REPORT.txt")

con.close()
print("")
print("Total rows: " + str(total_rows))
print("")
print("OK - Docs updated")
