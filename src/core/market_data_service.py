
import sqlite3,json,hashlib
from datetime import datetime,timezone

from src.core.database import Database

def _now():
    return datetime.now(timezone.utc).isoformat()

def _dump(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,
                      separators=(",",":"),allow_nan=False)

def _digest(x):
    return hashlib.sha256(x.encode("utf-8")).hexdigest()

class MarketDataService:
    """Market-data persistence through the project's central database gateway."""

    def __init__(self,database_path):
        self.database = (
            database_path if isinstance(database_path, Database)
            else Database(database_path, busy_timeout_ms=30000)
        )
        self.database_path = str(self.database.path)

    def _db(self):
        return self.database.connect()

    def register_source(self,source_id,source_name,source_type,
                        metadata=None,enabled=True):
        if not all((source_id,source_name,source_type)):
            raise ValueError("source identity fields are required")
        with self._db() as c:
            c.execute("""INSERT INTO market_data_source_status
            (source_id,source_name,source_type,enabled,metadata_json)
            VALUES(?,?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET
            source_name=excluded.source_name,source_type=excluded.source_type,
            enabled=excluded.enabled,metadata_json=excluded.metadata_json""",
            (source_id,source_name,source_type,int(enabled),_dump(metadata or {})))

    def ingest(self,source_id,dataset_type,records,metadata=None):
        if not source_id or not dataset_type:
            raise ValueError("source_id and dataset_type are required")
        if not isinstance(records,(list,tuple)):
            raise TypeError("records must be a list")
        inserted=duplicates=rejected=0
        issues=[]
        started=_now()
        with self._db() as c:
            source=c.execute(
                "SELECT enabled FROM market_data_source_status WHERE source_id=?",
                (source_id,)).fetchone()
            if source and not source["enabled"]:
                raise ValueError("source disabled")
            cur=c.execute("""INSERT INTO market_data_batches
            (source_id,dataset_type,started_at,status,metadata_json)
            VALUES(?,?,?,'running',?)""",
            (source_id,dataset_type,started,_dump(metadata or {})))
            batch=cur.lastrowid
            for item in records:
                if not isinstance(item,dict):
                    rejected+=1
                    issues.append((None,None,"INVALID_RECORD","error",None,{}))
                    continue
                try:
                    raw=_dump(item)
                except (TypeError,ValueError):
                    rejected+=1
                    issues.append((None,None,"INVALID_JSON_VALUE","error",None,{}))
                    continue
                iid=item.get("instrument_id")
                symbol=item.get("symbol")
                obs=item.get("observation_time")
                quality="valid"
                record_issues=[]
                if not iid and not symbol:
                    quality="incomplete"
                    record_issues.append((None,None,"MISSING_INSTRUMENT_ID","warning",
                                          "instrument_id",{}))
                if not obs:
                    quality="incomplete"
                    record_issues.append((None,iid,"MISSING_OBSERVATION_TIME","warning",
                                          "observation_time",{}))
                digest=_digest(_dump({"source":source_id,
                    "dataset":dataset_type,"record":item}))
                try:
                    cur=c.execute("""INSERT INTO market_data_records
                    (instrument_id,symbol,dataset_type,observation_time,
                     received_at,source_id,source_record_id,raw_json,
                     normalized_json,content_hash,quality_status,
                     adjustment_status,unit_metadata_json,batch_id)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (iid,symbol,dataset_type,obs,_now(),source_id,
                     item.get("source_record_id"),raw,raw,digest,quality,
                     item.get("adjustment_status"),
                     _dump(item.get("unit_metadata",{})),batch))
                    inserted+=1
                    record_id=cur.lastrowid
                    issues.extend(
                        (record_id, *issue[1:]) for issue in record_issues
                    )
                except sqlite3.IntegrityError as exc:
                    existing=c.execute(
                        "SELECT record_id FROM market_data_records WHERE content_hash=?",
                        (digest,),
                    ).fetchone()
                    if existing:
                        duplicates+=1
                        issues.append((None,iid,"DUPLICATE_RECORD","info",None,
                                       {"content_hash":digest}))
                    else:
                        rejected+=1
                        issues.append((None,iid,"INSERT_CONSTRAINT_VIOLATION","error",None,
                                       {"content_hash":digest,"error":str(exc)}))
            for rid,iid,code,severity,field,details in issues:
                c.execute("""INSERT INTO market_data_quality_issues
                (record_id,batch_id,instrument_id,issue_code,severity,
                 field_name,details_json,detected_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                (rid,batch,iid,code,severity,field,_dump(details),_now()))
            batch_status = (
                "completed" if rejected == 0
                else ("partial" if inserted or duplicates else "failed")
            )
            completed_at = _now()
            last_success_at = (
                completed_at if batch_status in ("completed", "partial") else None
            )
            last_error = (
                None if batch_status == "completed"
                else f"{rejected} rejected rows"
            )
            c.execute("""UPDATE market_data_batches SET completed_at=?,
            record_count=?,inserted_count=?,duplicate_count=?,rejected_count=?,
            status=? WHERE batch_id=?""",
            (completed_at,len(records),inserted,duplicates,rejected,
             batch_status,batch))
            c.execute("""UPDATE market_data_source_status SET
            last_attempt_at=?,last_success_at=COALESCE(?,last_success_at),
            last_status=?,last_error=? WHERE source_id=?""",
            (completed_at,last_success_at,batch_status,last_error,source_id))
        return {"batch_id":batch,"received":len(records),
                "inserted":inserted,"duplicates":duplicates,"rejected":rejected,
                "status":batch_status}

    def quality_report(self,batch_id=None):
        with self._db() as c:
            if batch_id is None:
                rows=c.execute("""SELECT issue_code,severity,COUNT(*) count
                FROM market_data_quality_issues GROUP BY issue_code,severity""")
            else:
                rows=c.execute("""SELECT issue_code,severity,COUNT(*) count
                FROM market_data_quality_issues WHERE batch_id=?
                GROUP BY issue_code,severity""",(batch_id,))
            return [dict(r) for r in rows]

    def get_records(self,instrument_id=None,symbol=None,
                    dataset_type=None,limit=1000):
        if not 1<=limit<=100000:
            raise ValueError("invalid limit")
        where=[];args=[]
        for key,val in (("instrument_id",instrument_id),
                        ("symbol",symbol),("dataset_type",dataset_type)):
            if val is not None:
                where.append(key+"=?");args.append(val)
        clause=(" WHERE "+" AND ".join(where)) if where else ""
        with self._db() as c:
            rows=c.execute("SELECT * FROM market_data_records"+clause+
                " ORDER BY observation_time,record_id LIMIT ?",
                (*args,limit)).fetchall()
        return [dict(r) for r in rows]
