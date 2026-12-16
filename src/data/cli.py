"""CLI for Phase 01 ZIP 02. Does not replace the core CLI."""
from __future__ import annotations
import argparse, json
from src.data.service import DataService
from src.data.providers import TsetmcProvider
from src.data.http import JsonHttpClient

def main(argv=None):
    p=argparse.ArgumentParser(prog="behzad-data",description="BEHZAD_AI data collection")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("init",help="Apply all central DB migrations and register source metadata")
    sub.add_parser("sources",help="List registered sources")
    sub.add_parser("market-watch",help="Fetch TSETMC market watch into central DB")
    s=sub.add_parser("search",help="Search TSETMC instruments"); s.add_argument("query")
    h=sub.add_parser("history",help="Fetch quote/history/client type/shareholders"); h.add_argument("ins_code"); h.add_argument("--top",type=int,default=0)
    q=sub.add_parser("quality",help="Run and update operational data quality checks"); q.add_argument("--stale-minutes",type=int,default=60)
    sub.add_parser("quality-snapshot",help="Read-only DB-11 coverage, completeness and integrity snapshot")
    c=sub.add_parser("codal-search",help="Search Codal using explicit query parameters"); c.add_argument("--params",required=True,help='JSON object, e.g. {"Symbol":"..."}'); c.add_argument("--document-type",default="codal_disclosure",choices=["codal_disclosure","financial_report","capital_increase","dividend","corporate_action"])
    r=sub.add_parser("rss",help="Collect an operator-configured RSS/Atom feed"); r.add_argument("category",choices=["company_news","industry_news","economic_news","global_news"]); r.add_argument("url")
    args=p.parse_args(argv); svc=DataService()
    try:
        if args.cmd=="init":
            applied=svc.initialize(); n=svc.register_default_sources(); out={"applied_migrations":applied,"registered_sources":n,"database":str(svc.db.path)}
        elif args.cmd=="sources": out=svc.db.execute("SELECT source_id,display_name,source_type,base_url,trust_level,enabled,notes FROM data_sources ORDER BY source_id")
        elif args.cmd=="market-watch": out=svc.collect_market_watch()
        elif args.cmd=="search": out=svc.search_symbols(args.query)
        elif args.cmd=="history": out=svc.collect_symbol_history(args.ins_code,args.top)
        elif args.cmd=="quality": out=svc.quality_report(args.stale_minutes)
        elif args.cmd=="quality-snapshot": out=svc.database_quality_snapshot()
        elif args.cmd=="codal-search":
            svc.register_default_sources(); out=svc.collect_codal_search(json.loads(args.params),args.document_type)
        elif args.cmd=="rss":
            svc.register_rss_source(args.category,args.url); out=svc.collect_rss_feed(args.url,args.category)
        else: return 2
        print(json.dumps(out,ensure_ascii=False,indent=2,default=str)); return 0
    except Exception as exc:
        print(json.dumps({"ok":False,"error":str(exc)},ensure_ascii=False,indent=2)); return 1

if __name__=="__main__": raise SystemExit(main())
