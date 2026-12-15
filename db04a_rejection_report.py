import sqlite3, json
from pathlib import Path
from collections import Counter
from datetime import datetime

db = Path("database/behzad_ai.sqlite3")
out = Path("PROJECT_CONTROL/DB_AUDITS/DB04A_REJECTION_REPORT.txt")
out.parent.mkdir(parents=True, exist_ok=True)

c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
c.row_factory = sqlite3.Row

batch = c.execute(
    "SELECT * FROM market_data_batches WHERE batch_id=3"
).fetchone()

if not batch:
    raise SystemExit("BATCH 3 NOT FOUND")

metadata = json.loads(batch["metadata_json"])
raw = json.loads(metadata["raw_response_json"])

def find_rows(obj):
    if isinstance(obj, list):
        if obj and all(isinstance(x, dict) for x in obj):
            if any(any(k in x for k in (
                "insCode","inscode","instrumentId",
                "instrumentID","insID","instrument_id"
            )) for x in obj):
                return obj
        for x in obj:
            r = find_rows(x)
            if r is not None:
                return r
    elif isinstance(obj, dict):
        for v in obj.values():
            r = find_rows(v)
            if r is not None:
                return r
    return None

def get_id(r):
    for k in ("insCode","inscode","instrumentId","instrumentID",
              "instrument_id","insID","insId","id"):
        if r.get(k) is not None:
            return str(r[k]).strip()
    return ""

def get_symbol(r):
    for k in ("lva","lVa","LVA","lVal18AFC","symbol","ticker",
              "Symbol","shortName","shortname","instrumentName"):
        if r.get(k) not in (None, ""):
            return str(r[k]).strip()
    return ""

rows = find_rows(raw)
if rows is None:
    raise SystemExit("RAW ROWS NOT FOUND")

issues = c.execute("""
SELECT instrument_id, issue_code, details_json
FROM market_data_quality_issues
WHERE batch_id=3 AND resolved_at IS NULL
AND issue_code='INSTRUMENT_NOT_REGISTERED'
""").fetchall()

targets = {}
for x in issues:
    if x["instrument_id"]:
        targets[str(x["instrument_id"])] = json.loads(x["details_json"])

registered = {
    str(x["instrument_id"]): x["symbol"]
    for x in c.execute("SELECT instrument_id,symbol FROM instruments")
}

raw_by_id = {}
for r in rows:
    iid = get_id(r)
    if iid:
        raw_by_id.setdefault(iid, r)

lines = []
lines.append("BEHZAD_AI - DB-04A REJECTION REPORT")
lines.append("Generated: " + datetime.now().astimezone().isoformat())
lines.append("=" * 70)
lines.append(f"Batch status: {batch['status']}")
lines.append(f"Batch records: {batch['record_count']}")
lines.append(f"Raw payload rows: {len(rows)}")
lines.append(f"Open rejection issues: {len(issues)}")
lines.append(f"Unique rejected IDs: {len(targets)}")
lines.append(f"Found in raw payload: {sum(i in raw_by_id for i in targets)}")
lines.append(f"Already registered: {sum(i in registered for i in targets)}")
lines.append(f"Still unregistered: {sum(i not in registered for i in targets)}")
lines.append("")
lines.append("REJECTION REASONS")
reasons = Counter(
    x.get("reason", "UNKNOWN") for x in targets.values()
)
for reason, count in sorted(reasons.items()):
    lines.append(f"{reason}: {count}")

lines.append("")
lines.append("REJECTED INSTRUMENT DETAILS")
lines.append("=" * 70)

for iid in sorted(targets):
    r = raw_by_id.get(iid, {})
    lines.append(json.dumps({
        "instrument_id": iid,
        "raw_symbol": get_symbol(r) or None,
        "registered_symbol": registered.get(iid),
        "raw_keys": sorted(r.keys()) if r else [],
        "raw_record": r or None,
        "issue": targets[iid],
    }, ensure_ascii=False, default=str))

c.close()
out.write_text("\n".join(lines), encoding="utf-8")

print("REPORT_CREATED:", out)
print("FILE_SIZE_BYTES:", out.stat().st_size)
print("UNIQUE_REJECTED_IDS:", len(targets))
print("OPEN_ISSUES:", len(issues))
