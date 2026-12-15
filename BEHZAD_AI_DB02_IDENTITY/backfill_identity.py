#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Conservative, backed-up identity registry population for BEHZAD_AI."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, shutil, sqlite3, sys
from pathlib import Path

REQUIRED = {
    "instruments": {"instrument_id", "symbol", "name", "isin", "instrument_type", "source_id", "source_updated_at", "fetched_at", "raw_json"},
    "instrument_identity_registry": {"instrument_id", "instrument_type", "canonical_symbol", "canonical_name", "identity_status", "evidence_json", "created_at", "updated_at"},
    "instrument_identity_aliases": {"instrument_id", "namespace", "alias_value", "evidence_json", "created_at"},
    "identity_resolution_audit": {"entity_type", "supplied_namespace", "supplied_value", "resolution_status", "resolved_id", "candidates_json", "details_json", "created_at"},
}
def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def cols(c, table):
    return {r[1] for r in c.execute(f'PRAGMA table_info("{table}")')}
def validate(c):
    missing={}
    for t, needed in REQUIRED.items():
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone()
        if not exists:
            missing[t]=sorted(needed); continue
        absent=needed-cols(c,t)
        if absent: missing[t]=sorted(absent)
    if missing:
        raise RuntimeError("Schema contract mismatch; no changes made: "+json.dumps(missing,ensure_ascii=False))
def build_plan(c):
    rows=c.execute("""SELECT instrument_id,symbol,name,isin,instrument_type,source_id,
                      source_updated_at,fetched_at,raw_json
                      FROM instruments ORDER BY instrument_id""").fetchall()
    existing_ids={r[0] for r in c.execute("SELECT instrument_id FROM instrument_identity_registry")}
    existing_aliases={(r[0],r[1]):r[2] for r in c.execute(
        "SELECT namespace,alias_value,instrument_id FROM instrument_identity_aliases")}
    symbol_counts={}
    isin_counts={}
    for r in rows:
        sym=(r[1] or "").strip()
        isin=(r[3] or "").strip()
        if sym: symbol_counts[sym]=symbol_counts.get(sym,0)+1
        if isin: isin_counts[isin]=isin_counts.get(isin,0)+1
    plan={"source_instruments":len(rows),"new_registry_rows":0,"already_registered":0,
          "new_tsetmc_id_aliases":0,"new_isin_aliases":0,"new_unique_symbol_aliases":0,
          "ambiguous_symbols":0,"ambiguous_isins":0,"alias_conflicts":0,
          "company_rows_created":0,"company_link_rows_created":0,
          "notes":["All imported identities remain provisional; no instrument is promoted to verified.",
                   "Company identities and issuer links are not fabricated. They require a verified company identifier."],
          "actions":[]}
    ambiguous=[]
    for r in rows:
        iid,symbol,name,isin,itype,source_id,source_updated,fetched,raw=r
        if iid not in existing_ids:
            plan["new_registry_rows"]+=1
            plan["actions"].append({"action":"register_instrument","instrument_id":iid})
        else: plan["already_registered"]+=1
        aliases=[("tsetmc_ins_code",str(iid),True)]
        if isin and isin_counts.get(isin)==1: aliases.append(("isin",isin,True))
        elif isin: plan["ambiguous_isins"]+=1
        if symbol and symbol_counts.get(symbol)==1: aliases.append(("tsetmc_symbol",symbol,True))
        elif symbol:
            plan["ambiguous_symbols"]+=1
            ambiguous.append((symbol,iid))
        for ns,val,_ in aliases:
            owner=existing_aliases.get((ns,val))
            if owner is None:
                if ns=="tsetmc_ins_code": plan["new_tsetmc_id_aliases"]+=1
                elif ns=="isin": plan["new_isin_aliases"]+=1
                elif ns=="tsetmc_symbol": plan["new_unique_symbol_aliases"]+=1
            elif owner != iid: plan["alias_conflicts"]+=1
    plan["ambiguous_symbol_values"]=len({x[0] for x in ambiguous})
    plan["actions_count"]=len(plan["actions"])
    plan.pop("actions")
    return rows,plan,ambiguous
def backup_db(db:Path, backup_dir:Path):
    backup_dir.mkdir(parents=True,exist_ok=True)
    target=backup_dir/f"pre_db02_identity_{dt.datetime.now().strftime('%Y%m%dT%H%M%S')}.sqlite3"
    src=sqlite3.connect(db)
    dst=sqlite3.connect(target)
    try: src.backup(dst)
    finally: dst.close(); src.close()
    return target
def execute(db:Path, out:Path, apply=False):
    db=db.expanduser().resolve()
    if not db.is_file(): raise FileNotFoundError(f"Database not found: {db}")
    before=sha(db)
    c=sqlite3.connect(db,timeout=30)
    c.row_factory=sqlite3.Row
    try:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
        validate(c)
        integrity=c.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity!="ok": raise RuntimeError(f"Database integrity check failed: {integrity}")
        rows,plan,ambiguous=build_plan(c)
        result={"report_type":"BEHZAD_AI_DB02_IDENTITY_BACKFILL","generated_at":now(),
                "database_path":str(db),"mode":"apply" if apply else "dry_run",
                "database_sha256_before":before,"database_sha256_after":before,
                "database_unchanged":True,"integrity_before":integrity,
                "plan":plan,"execution":None,
                "company_identity_status":"AWAITING_VERIFIED_COMPANY_IDENTIFIER",
                "acceptance":"DRY_RUN_ONLY" if not apply else "PENDING_POST_EXECUTION_VERIFICATION"}
        if apply:
            backup=backup_db(db,db.parent.parent/"PROJECT_CONTROL"/"backups")
            created_registry=created_aliases=ambiguous_audits=0
            stamp=now()
            try:
                c.execute("BEGIN IMMEDIATE")
                for r in rows:
                    iid,symbol,name,isin,itype,source_id,source_updated,fetched,raw = tuple(r)
                    evidence={"origin":"instruments","source_id":source_id,
                              "source_updated_at":source_updated,"fetched_at":fetched,
                              "source_raw_sha256":hashlib.sha256((raw or "").encode("utf-8")).hexdigest(),
                              "identity_policy":"provisional_until_independent_verification"}
                    cur=c.execute("""INSERT OR IGNORE INTO instrument_identity_registry
                        (instrument_id,instrument_type,canonical_symbol,canonical_name,
                         exchange_code,country_code,currency_code,identity_status,
                         evidence_json,created_at,updated_at)
                        VALUES(?,?,?,?,NULL,NULL,NULL,'provisional',?,?,?)""",
                        (iid,itype,symbol,name,json.dumps(evidence,ensure_ascii=False,sort_keys=True),stamp,stamp))
                    created_registry += max(cur.rowcount,0)
                # Recompute uniqueness from source records. Ambiguous symbols/ISINs are not assigned.
                sym_counts={}; isin_counts={}
                for r in rows:
                    if r["symbol"]: sym_counts[r["symbol"].strip()]=sym_counts.get(r["symbol"].strip(),0)+1
                    if r["isin"]: isin_counts[r["isin"].strip()]=isin_counts.get(r["isin"].strip(),0)+1
                for r in rows:
                    iid=str(r["instrument_id"])
                    candidates=[("tsetmc_ins_code",iid)]
                    isin=(r["isin"] or "").strip(); sym=(r["symbol"] or "").strip()
                    if isin and isin_counts.get(isin)==1: candidates.append(("isin",isin))
                    if sym and sym_counts.get(sym)==1: candidates.append(("tsetmc_symbol",sym))
                    for ns,val in candidates:
                        owner=c.execute("SELECT instrument_id FROM instrument_identity_aliases WHERE namespace=? AND alias_value=?",(ns,val)).fetchone()
                        if owner and owner[0]!=iid:
                            continue
                        cur=c.execute("""INSERT OR IGNORE INTO instrument_identity_aliases
                            (instrument_id,namespace,alias_value,evidence_json,created_at)
                            VALUES(?,?,?,?,?)""",(iid,ns,val,json.dumps({"source":"TSETMC","source_table":"instruments","identity_status":"provisional"},ensure_ascii=False),stamp))
                        created_aliases += max(cur.rowcount,0)
                for sym,n in sorted(sym_counts.items()):
                    if n>1:
                        c.execute("""INSERT INTO identity_resolution_audit
                            (entity_type,supplied_namespace,supplied_value,resolution_status,
                             resolved_id,candidates_json,details_json,created_at)
                            VALUES('instrument','tsetmc_symbol',?,'ambiguous',NULL,?,?,?)""",
                            (sym,json.dumps([str(r["instrument_id"]) for r in rows if (r["symbol"] or "").strip()==sym]),
                             json.dumps({"reason":"symbol_not_unique_in_instruments","automatic_assignment":False},ensure_ascii=False),stamp))
                        ambiguous_audits += 1
                c.commit()
            except Exception:
                c.rollback()
                raise
            after=sha(db)
            result.update({"database_sha256_after":after,"database_unchanged":before==after,
                           "execution":{"backup_path":str(backup),"backup_sha256":sha(backup),
                                        "registry_rows_inserted":created_registry,
                                        "aliases_inserted":created_aliases,
                                        "ambiguous_symbol_audits_inserted":ambiguous_audits},
                           "acceptance":"APPLIED_PENDING_LIVE_SOURCE_VALIDATION"})
            # Verify persisted counts after commit.
            result["post_counts"]={
                "instruments":c.execute("SELECT COUNT(*) FROM instruments").fetchone()[0],
                "identity_registry":c.execute("SELECT COUNT(*) FROM instrument_identity_registry").fetchone()[0],
                "identity_aliases":c.execute("SELECT COUNT(*) FROM instrument_identity_aliases").fetchone()[0],
                "company_identity_registry":c.execute("SELECT COUNT(*) FROM company_identity_registry").fetchone()[0],
                "identity_resolution_audit":c.execute("SELECT COUNT(*) FROM identity_resolution_audit").fetchone()[0],
                "foreign_key_violations":len(c.execute("PRAGMA foreign_key_check").fetchall()),
                "integrity_after":c.execute("PRAGMA integrity_check").fetchone()[0],
            }
            result["acceptance"]="PASS" if result["post_counts"]["integrity_after"]=="ok" and result["post_counts"]["foreign_key_violations"]==0 else "FAILED"
        out.mkdir(parents=True,exist_ok=True)
        stamp=dt.datetime.now().strftime("%Y%m%dT%H%M%S")
        jp=out/f"DB02_IDENTITY_{stamp}.json"
        mp=out/f"DB02_IDENTITY_{stamp}.md"
        jp.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
        lines=["# BEHZAD_AI — DB-02 هویت نمادها","",f"- حالت: **{result['mode']}**",
               f"- تعداد instruments: **{plan['source_instruments']}**",
               f"- هویت جدید برنامه‌ریزی‌شده: **{plan['new_registry_rows']}**",
               f"- شناسه TSETMC: **{plan['new_tsetmc_id_aliases']}**",
               f"- ISIN یکتا: **{plan['new_isin_aliases']}**",
               f"- نماد یکتای قابل اتصال: **{plan['new_unique_symbol_aliases']}**",
               f"- نمادهای مبهم: **{plan['ambiguous_symbols']}**",
               f"- ISINهای تکراری: **{plan['ambiguous_isins']}**",
               f"- تعارض alias: **{plan['alias_conflicts']}**",
               "- وضعیت هویت‌های واردشده: `provisional`؛ هیچ هویتی خودکار `verified` نمی‌شود.",
               "- شرکت‌ها و پیوند ناشر فقط با شناسه شرکتی قابل اتکا ساخته می‌شوند؛ نام نماد به‌تنهایی کافی نیست.",""]
        if result["execution"]:
            lines += ["## نتیجه اجرا", "```json",json.dumps(result["execution"],ensure_ascii=False,indent=2),"```",
                      "## شمارش پس از اجرا","```json",json.dumps(result["post_counts"],ensure_ascii=False,indent=2),"```"]
        else:
            lines += ["## اجرای واقعی", "برای اعمال تغییرات پس از بررسی طرح، دستور را با `--apply` اجرا کنید."]
        lines += ["","## فایل گزارش کامل",f"`{jp.name}`"]
        mp.write_text("\n".join(lines)+"\n",encoding="utf-8")
        return result,jp,mp
    finally:
        c.close()
def main():
    p=argparse.ArgumentParser(description="DB-02 conservative identity backfill")
    p.add_argument("--db",default="database/behzad_ai.sqlite3")
    p.add_argument("--out",default="PROJECT_CONTROL/DB_AUDITS")
    p.add_argument("--apply",action="store_true",help="Create backup then apply idempotent backfill")
    a=p.parse_args()
    result,jp,mp=execute(Path(a.db),Path(a.out),a.apply)
    print(json.dumps({"status":result["acceptance"],"mode":result["mode"],"plan":result["plan"],
                      "execution":result["execution"],"post_counts":result.get("post_counts"),
                      "json_report":str(jp),"markdown_report":str(mp)},ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
