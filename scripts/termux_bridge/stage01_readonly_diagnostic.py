#!/usr/bin/env python3
"""Bounded read-only Stage01 source probe; no DB access and no project writes."""
from __future__ import annotations
import hashlib, json, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

ALLOWED_HOSTS={"cdn.tsetmc.com","search.codal.ir"}
MAX_BYTES=1024*1024
TIMEOUT=20

class RestrictedRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host=(urlsplit(newurl).hostname or "").lower()
        if host not in ALLOWED_HOSTS:
            raise RuntimeError("redirect_host_not_allowlisted")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def _url(base, params):
    query=urlencode(params,doseq=True)
    return base+("?"+query if query else "")

def probe_status(name, base, params):
    """Check TSETMC reachability while reading at most one response byte."""
    url=_url(base,params)
    host=(urlsplit(url).hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        return {"name":name,"status":"BLOCKED","error":"host_not_allowlisted"}
    req=Request(url,headers={
        "User-Agent":"BEHZAD_AI-Stage01-ReadOnly/1.0",
        "Accept":"application/json",
        "Range":"bytes=0-0"
    },method="GET")
    started=time.monotonic()
    try:
        opener=build_opener(RestrictedRedirect())
        with opener.open(req,timeout=TIMEOUT) as response:
            sample=response.read(1)
            code=getattr(response,"status",200)
            headers=response.headers
            content_type=headers.get("Content-Type","")
            content_length=headers.get("Content-Length")
            content_range=headers.get("Content-Range")
            final_host=(urlsplit(response.geturl()).hostname or "").lower()
        if final_host not in ALLOWED_HOSTS:
            raise RuntimeError("final_host_not_allowlisted")
        return {"name":name,"status":"PASS" if 200<=code<300 else "FAIL",
                "http_status":code,"content_type":content_type,
                "content_length":content_length,"content_range":content_range,
                "sample_bytes_read":len(sample),"body_validated":False,
                "inspection":"HTTP_STATUS_ONLY",
                "elapsed_ms":round((time.monotonic()-started)*1000,1)}
    except Exception as exc:
        return {"name":name,"status":"FAIL","error":type(exc).__name__+": "+str(exc)[:500],
                "elapsed_ms":round((time.monotonic()-started)*1000,1)}

def probe(name, base, params, timeout=TIMEOUT):
    """Read and validate a small JSON response, bounded to MAX_BYTES."""
    url=_url(base,params)
    host=(urlsplit(url).hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        return {"name":name,"status":"BLOCKED","error":"host_not_allowlisted"}
    req=Request(url,headers={"User-Agent":"BEHZAD_AI-Stage01-ReadOnly/1.0","Accept":"application/json"},method="GET")
    started=time.monotonic()
    try:
        opener=build_opener(RestrictedRedirect())
        with opener.open(req,timeout=timeout) as response:
            body=response.read(MAX_BYTES+1)
            code=getattr(response,"status",200)
            content_type=response.headers.get("Content-Type","")
            final_host=(urlsplit(response.geturl()).hostname or "").lower()
        elapsed=round((time.monotonic()-started)*1000,1)
        if final_host not in ALLOWED_HOSTS:
            raise RuntimeError("final_host_not_allowlisted")
        if len(body)>MAX_BYTES:
            raise RuntimeError("response_exceeds_1MiB")
        parsed=json.loads(body.decode("utf-8-sig"))
        if isinstance(parsed,dict):
            keys=list(parsed.keys())[:100]
            lists=[{"key":str(k),"count":len(v)} for k,v in parsed.items() if isinstance(v,list)]
            first=[]
            for value in parsed.values():
                if isinstance(value,list) and value and isinstance(value[0],dict):
                    first=list(value[0].keys())[:100]
                    break
            shape={"root_type":"object","root_keys":keys,"list_candidates":lists,"first_record_keys":first}
        elif isinstance(parsed,list):
            first=list(parsed[0].keys())[:100] if parsed and isinstance(parsed[0],dict) else []
            shape={"root_type":"array","record_count":len(parsed),"first_record_keys":first}
        else:
            shape={"root_type":type(parsed).__name__}
        return {"name":name,"status":"PASS" if 200<=code<300 else "FAIL","http_status":code,
                "content_type":content_type,"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),
                "elapsed_ms":elapsed,"shape":shape}
    except Exception as exc:
        return {"name":name,"status":"FAIL","error":type(exc).__name__+": "+str(exc)[:500],
                "elapsed_ms":round((time.monotonic()-started)*1000,1)}

def probe_configured_rss(config_path, provider_factory=None):
    """Probe only explicitly enabled, operator-verified feeds from the project config."""
    config_path=Path(config_path)
    if not config_path.is_file():
        return {"status":"CONFIG_NOT_FOUND","configured_feed_count":0,"feeds":[]}
    try:
        config=json.loads(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status":"CONFIG_INVALID","configured_feed_count":0,
                "feeds":[],"error":type(exc).__name__+": "+str(exc)[:300]}
    feeds=config.get("feeds") if isinstance(config,dict) else None
    if not isinstance(feeds,list):
        return {"status":"CONFIG_INVALID","configured_feed_count":0,"feeds":[],
                "error":"feeds_must_be_a_list"}
    if not feeds:
        return {"status":"AWAITING_OPERATOR_CONFIG","configured_feed_count":0,"feeds":[],
                "note":"No operator-configured RSS/Atom feeds; none were invented or enabled."}
    from src.data.providers import RssFeedProvider
    factory=provider_factory or RssFeedProvider
    results=[]
    for index,item in enumerate(feeds):
        if not isinstance(item,dict):
            results.append({"index":index,"status":"CONFIG_INVALID","error":"feed_entry_must_be_an_object"})
            continue
        publisher=item.get("publisher")
        category=item.get("category")
        url=item.get("url")
        if item.get("enabled") is not True or item.get("operator_verified") is not True:
            results.append({"publisher":publisher,"category":category,"url":url,
                            "status":"AWAITING_OPERATOR_VERIFICATION"})
            continue
        if not all(isinstance(v,str) and v.strip() for v in (publisher,category,url)):
            results.append({"publisher":publisher,"status":"CONFIG_INVALID",
                            "error":"publisher_category_url_required"})
            continue
        try:
            rows=factory().fetch(url,max_bytes=MAX_BYTES,max_items=3)
            results.append({"publisher":publisher,"category":category,"url":url,
                            "status":"PASS" if rows else "PASS_EMPTY_FEED",
                            "items_sampled":len(rows),"payload_saved":False})
        except Exception as exc:
            results.append({"publisher":publisher,"category":category,"url":url,
                            "status":"FAIL","error":type(exc).__name__+": "+str(exc)[:300]})
    statuses={x["status"] for x in results}
    overall="PASS" if results and statuses.issubset({"PASS","PASS_EMPTY_FEED"}) else "PARTIAL_OR_FAILED"
    return {"status":overall,"configured_feed_count":len(feeds),"feeds":results}

def main():
    project_root=Path(__file__).resolve().parents[2]
    checks=[
        probe_status("tsetmc_market_watch","https://cdn.tsetmc.com/api/ClosingPrice/GetMarketWatch",
              {"market":0,"paperTypes[]":[1,2,3,4,5,6,7,8,9],"withBestLimits":"false","hEven":0,"RefID":0}),
        probe("tsetmc_instrument_search","https://cdn.tsetmc.com/api/Instrument/GetInstrumentSearch/"+quote("فولاد",safe=""),{}),
        probe("codal_search","https://search.codal.ir/api/search/v2/q",
              {"Audited":True,"AuditorRef":-1,"Category":-1,"Childs":True,
               "CompanyState":-1,"CompanyType":-1,"Consolidatable":True,
               "IsNotAudited":False,"Length":-1,"LetterType":-1,
               "Mains":True,"NotAudited":True,"NotConsolidatable":True,
               "PageNumber":1,"Publisher":False,"TracingNo":-1,"search":True},timeout=45)
    ]
    rss=probe_configured_rss(project_root/"config"/"stage01_rss_feeds.json")
    http_pass=all(x["status"]=="PASS" for x in checks)
    report={"diagnostic":"BEHZAD_AI_STAGE01_READ_ONLY","generated_at":datetime.now(timezone.utc).isoformat(),
            "checks":checks,"rss_atom":rss,
            "overall":"PASS_HTTP_PROBES_ONLY" if http_pass else "PARTIAL_OR_FAILED",
            "source_catalog_acceptance":"PASS" if rss["status"]=="PASS" else rss["status"],
            "database_access":"NOT_PERFORMED","database_modified":"NO","project_files_modified":"NO",
            "raw_payloads_saved":"NO"}
    outdir=Path.home()/"behzad_bridge"/"reports"
    outdir.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out=outdir/f"stage01_readonly_{stamp}.json"
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    report["report_path"]=str(out)
    print(json.dumps(report,ensure_ascii=False))
    return 0 if http_pass else 2

if __name__=="__main__":
    raise SystemExit(main())
