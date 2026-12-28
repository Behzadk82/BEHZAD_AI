"""Persistence and quality controls using the project's single Database gateway."""
from __future__ import annotations
from urllib.parse import urljoin
from html.parser import HTMLParser
from html import unescape
import hashlib, json, uuid
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from src.core.database import Database
from src.core.config import load_settings
from .providers import TsetmcProvider, CodalSearchProvider, RssFeedProvider


def now_iso(): return datetime.now(timezone.utc).isoformat()
def canonical(value: Any) -> str: return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
def digest(value: Any) -> str: return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()
def pick(row: dict, *keys, default=None):
    for key in keys:
        if key in row and row[key] is not None: return row[key]
    return default


CODAL_DOCUMENT_RULES = {
    "financial_statement": (
        "صورت مالی", "صورت‌های مالی", "صورتهاي مالي",
        "financial statement", "financial statements"
    ),
    "monthly_activity": (
        "گزارش فعالیت ماهانه", "فعالیت ماهانه",
        "monthly activity"
    ),
    "quarterly_report": (
        "گزارش تفسیری", "گزارش سه ماهه", "گزارش فصلی",
        "quarterly report"
    ),
    "audit_report": (
        "گزارش حسابرس", "اظهارنظر حسابرس", "auditor report"
    ),
    "capital_increase": (
        "افزایش سرمایه", "capital increase"
    ),
    "dividend": (
        "تقسیم سود", "سود نقدی", "dividend"
    ),
    "assembly": (
        "مجمع عمومی", "آگهی دعوت به مجمع", "general assembly"
    ),
    "material_disclosure": (
        "افشای اطلاعات بااهمیت", "اطلاعات با اهمیت",
        "material disclosure"
    ),
    "management_report": (
        "گزارش هیئت مدیره", "گزارش هیات مدیره",
        "board of directors"
    ),
}


def classify_codal_title(title):
    text = str(title or "").strip().casefold()
    matches = [
        category
        for category, terms in CODAL_DOCUMENT_RULES.items()
        if any(term.casefold() in text for term in terms)
    ]
    return matches or ["unclassified"]



class _CodalHTMLTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ("script", "style", "noscript"):
            self.hidden_depth += 1
        elif tag.lower() in ("p", "div", "br", "tr", "li", "h1", "h2", "h3"):
            self.parts.append("\\n")

    def handle_endtag(self, tag):
        if tag.lower() in ("script", "style", "noscript") and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag.lower() in ("p", "div", "tr", "li"):
            self.parts.append("\\n")

    def handle_data(self, data):
        if not self.hidden_depth and data and data.strip():
            self.parts.append(data.strip())

    def text(self):
        return " ".join(self.parts).replace("\\n ", "\\n").strip()


_CODAL_CONTENT_KEYS = {
    "content", "body", "html", "description", "summary",
    "lettercontent", "letterbody", "text", "reportcontent",
    "reporttext", "detail", "details", "message"
}

_CODAL_TABLE_KEYS = {
    "tables", "table", "financialtables", "financialdata",
    "rows", "cells", "data"
}


def _extract_codal_values(value, depth=0):
    if depth > 8:
        return [], []

    texts = []
    structures = []

    if isinstance(value, dict):
        for key, child in value.items():
            normalized_key = str(key).replace("_", "").casefold()

            if normalized_key in _CODAL_CONTENT_KEYS:
                if isinstance(child, str):
                    parser = _CodalHTMLTextParser()
                    try:
                        parser.feed(child)
                        extracted = parser.text()
                    except Exception:
                        extracted = unescape(child).strip()
                    if extracted:
                        texts.append(extracted)
                elif isinstance(child, (dict, list)):
                    nested_texts, nested_structures = _extract_codal_values(
                        child, depth + 1
                    )
                    texts.extend(nested_texts)
                    structures.extend(nested_structures)

            elif normalized_key in _CODAL_TABLE_KEYS:
                if isinstance(child, (dict, list)):
                    structures.append({"source_key": str(key), "value": child})
                elif child is not None:
                    structures.append({"source_key": str(key), "value": child})

            elif isinstance(child, (dict, list)):
                nested_texts, nested_structures = _extract_codal_values(
                    child, depth + 1
                )
                texts.extend(nested_texts)
                structures.extend(nested_structures)

    elif isinstance(value, list):
        for child in value:
            nested_texts, nested_structures = _extract_codal_values(
                child, depth + 1
            )
            texts.extend(nested_texts)
            structures.extend(nested_structures)

    return texts, structures


def extract_codal_content(document):
    texts, structures = _extract_codal_values(document)
    unique_texts = []
    seen = set()

    for text_value in texts:
        normalized = " ".join(str(text_value).split())
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique_texts.append(normalized)

    return {
        "text": "\\n\\n".join(unique_texts),
        "text_parts": len(unique_texts),
        "structured_sections": structures,
        "extraction_method": "available_search_payload_fields",
        "full_document_fetched": False,
    }


def normalize_codal_metadata(document):
    if not isinstance(document, dict):
        raise TypeError("Codal document must be a dictionary")

    fields = {
        "title": ("title", "Title", "letterTitle", "LetterTitle", "subject", "Subject"),
        "symbol": ("symbol", "Symbol", "ticker", "Ticker", "shortName", "lVal18AFC"),
        "company_name": ("companyName", "CompanyName", "company", "Company", "lVal30"),
        "instrument_id": ("instrument_id", "insCode", "InsCode", "instrumentId", "InstrumentID"),
        "published_at": ("published_at", "PublishDateTime", "publishDateTime", "date", "Date", "sentDate"),
        "url": ("url", "Url", "letterUrl", "LetterUrl", "link", "Link"),
        "letter_code": ("letterCode", "LetterCode", "letter_code", "TracingNo", "tracingNo"),
        "company_code": ("companyCode", "CompanyCode", "company_code", "NscCode"),
    }

    result = {}
    for output_key, aliases in fields.items():
        value = pick(document, *aliases)
        if value is not None and value != "":
            result[output_key] = value
    return result


def validate_codal_metadata(document):
    metadata = normalize_codal_metadata(document)
    issues = []

    published = metadata.get("published_at")
    if published is None:
        issues.append({
            "field": "published_at",
            "code": "publication_date_missing",
            "severity": "warning",
        })
    elif not isinstance(published, (str, int, float)):
        issues.append({
            "field": "published_at",
            "code": "publication_date_invalid_type",
            "severity": "warning",
        })

    url = metadata.get("url")
    if url is not None:
        from urllib.parse import urlsplit
        try:
            parsed = urlsplit(str(url))
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError
        except Exception:
            issues.append({
                "field": "url",
                "code": "document_url_invalid",
                "severity": "warning",
            })

    identity = metadata.get("instrument_id")
    if identity is not None and not str(identity).strip():
        issues.append({
            "field": "instrument_id",
            "code": "instrument_identity_empty",
            "severity": "warning",
        })

    return {
        "valid": not any(x["severity"] == "error" for x in issues),
        "metadata": metadata,
        "issues": issues,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "source_record_preserved": True,
    }


class _CodalLinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)

        if tag == "a":
            href = attrs.get("href")
            if href:
                self.links.append({
                    "url": href,
                    "text": "",
                    "kind": "link",
                })

        elif tag in ("iframe", "embed", "object"):
            target = attrs.get("src") or attrs.get("data")
            if target:
                self.links.append({
                    "url": target,
                    "text": "",
                    "kind": tag,
                })


def extract_codal_links(html, base_url):
    from urllib.parse import urljoin, urlsplit
    if not isinstance(html, str):
        raise TypeError("HTML content must be a string")

    parser = _CodalLinkParser()
    parser.feed(html)

    result = []
    seen = set()

    for item in parser.links:
        absolute = urljoin(base_url, item["url"])
        parsed = urlsplit(absolute)

        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            continue

        if absolute in seen:
            continue

        seen.add(absolute)
        result.append({
            "url": absolute,
            "kind": item["kind"],
            "source": "codal_document_html",
        })

    return result

def normalize_codal_document(document):
    if not isinstance(document, dict):
        raise TypeError("Codal document must be a dictionary")

    item = dict(document)
    title = pick(
        item, "title", "Title", "letterTitle",
        "LetterTitle", "subject", "Subject", default=""
    )

    item["title"] = str(title or "").strip()
    extracted = extract_codal_content(item)
    raw_html = pick(item, "html", "Html", "letterHtml", "LetterHtml")
    base_url = pick(item, "url", "Url", "letterUrl", "LetterUrl")
    links = (
        extract_codal_links(str(raw_html), str(base_url))
        if isinstance(raw_html, str) and isinstance(base_url, str)
        else []
    )
    item["_behzad_ai"] = {
        "metadata": normalize_codal_metadata(item),
        "metadata_validation": validate_codal_metadata(item),
        "classification": classify_codal_title(title),
        "classification_method": "title_keyword_rules",
        "classification_version": 1,
        "raw_record_preserved": True,
        "content_extraction": extracted,
        "attachments": links,
        "attachment_count": len(links),
        "content_status": (
            "extracted_from_search_payload"
            if extracted["text"] or extracted["structured_sections"]
            else "search_metadata_only"
        ),
    }
    return item

class DataService:
    def __init__(self, db: Database | None = None, tsetmc: TsetmcProvider | None = None,
                 codal: CodalSearchProvider | None = None):
        settings = load_settings()
        self.db = db or Database(settings.database_path, settings.busy_timeout_ms)
        self.tsetmc = tsetmc or TsetmcProvider()
        self.codal = codal or CodalSearchProvider()
        self.rss = RssFeedProvider()

    def initialize(self):
        settings = load_settings()
        return self.db.initialize(settings.project_root / "database" / "schema")

    def register_default_sources(self):
        sources = [
            ("tsetmc_cdn_unofficial", "TSETMC CDN (undocumented)", "market_data", TsetmcProvider.BASE_URL, "unofficial", "Public endpoints observed in community-maintained endpoint catalogs; no stability guarantee."),
            ("codal_search_unofficial", "Codal search (undocumented)", "company_disclosures", CodalSearchProvider.BASE_URL, "unofficial", "No documented public API; search endpoint used by Codal website clients."),
        ]
        with closing(self.db.connect()) as c, c:
            for sid, name, typ, url, trust, notes in sources:
                c.execute("""INSERT INTO data_sources(source_id,display_name,source_type,base_url,trust_level,enabled,notes,created_at,updated_at)
                    VALUES(?,?,?,?,?,1,?,?,?) ON CONFLICT(source_id) DO UPDATE SET display_name=excluded.display_name,base_url=excluded.base_url,notes=excluded.notes,updated_at=excluded.updated_at""",
                    (sid,name,typ,url,trust,notes,now_iso(),now_iso()))
        return len(sources)

    def _run_start(self, source_id: str, task: str) -> str:
        rid = str(uuid.uuid4())
        with closing(self.db.connect()) as c, c:
            c.execute("INSERT INTO ingestion_runs(run_id,source_id,task,started_at,status) VALUES(?,?,?,?,?)", (rid,source_id,task,now_iso(),"running"))
        return rid

    def _run_finish(self, rid, status, seen, saved, duplicates, errors):
        with closing(self.db.connect()) as c, c:
            c.execute("UPDATE ingestion_runs SET finished_at=?,status=?,records_seen=?,records_saved=?,duplicates=?,errors_json=? WHERE run_id=?",
                      (now_iso(),status,seen,saved,duplicates,canonical(errors),rid))

    def _upsert_instrument(self, row: dict, source_id: str):
        code_value = pick(
            row, "insCode", "inscode", "instrumentId", "instrumentID",
            "instrument_id", "insID", "insId", "id", default="",
        )
        symbol_value = pick(
            row, "lva", "lVa", "LVA", "lVal18AFC", "symbol", "ticker",
            "Symbol", "shortName", "shortname", "instrumentName", default="",
        )
        if isinstance(code_value, bool) or isinstance(symbol_value, bool):
            return False, "invalid_identity_type"
        code = str(code_value).strip()
        symbol = str(symbol_value).strip()
        name_value = pick(row,"lvc","lVc","LVC","lVal30","name","companyName","longName")
        name = str(name_value).strip() if name_value is not None and str(name_value).strip() else None
        if not code or not symbol: return False, "missing_identity"
        if not name:
            with closing(self.db.connect()) as lookup_conn:
                existing_name = lookup_conn.execute(
                    "SELECT name FROM instruments WHERE instrument_id=?", (code,)
                ).fetchone()
            name = (existing_name["name"] if existing_name and existing_name["name"] else symbol)
        # TSETMC instrumentID is the instrument ISIN; cIsin is a separate issuer/company identifier.
        isin_value = pick(row,"instrumentID","isin","ISIN")
        market_value = pick(row,"flowTitle","market","marketName")
        instrument_type_value = pick(row,"instrumentType","type")
        isin = str(isin_value).strip() if isin_value not in (None, "") else None
        market = str(market_value).strip() if market_value not in (None, "") else None
        instrument_type = str(instrument_type_value).strip() if instrument_type_value not in (None, "") else None
        status_value = pick(row,"status","statusTitle","instrumentState","state")
        status = str(status_value).strip() if status_value not in (None, "") else "unknown"
        active_value = pick(row,"active","isActive","traded")
        if isinstance(active_value, str):
            active = int(active_value.strip().lower() in {"1", "true", "yes", "y", "active", "on"}) if active_value.strip() else None
        elif active_value is not None:
            active = int(bool(active_value))
        else:
            state_code = str(pick(row, "cEtaval", default="") or "").strip().upper()
            if state_code == "A":
                active = 1
            elif state_code in {"AS", "M", "MS", "AG", "MG"}:
                active = 0
            else:
                status_text = status.strip().lower()
                if any(x in status_text for x in ("ممنوع", "تعلیق", "متوقف", "غیرفعال", "منقضی", "محاق", "suspend", "inactive", "halt")):
                    active = 0
                elif any(x in status_text for x in ("مجاز", "فعال", "active", "permitted")):
                    active = 1
                else:
                    active = None
        with closing(self.db.connect()) as c, c:
            c.execute("""INSERT INTO instruments(instrument_id,symbol,name,isin,market,instrument_type,status,active,source_id,source_updated_at,fetched_at,raw_json)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(instrument_id) DO UPDATE SET
            symbol=excluded.symbol,
            name=CASE WHEN trim(excluded.name)='' THEN instruments.name ELSE excluded.name END,
            isin=COALESCE(excluded.isin,instruments.isin),
            market=COALESCE(excluded.market,instruments.market),
            instrument_type=COALESCE(excluded.instrument_type,instruments.instrument_type),
            status=CASE WHEN lower(trim(excluded.status))='unknown' THEN instruments.status ELSE excluded.status END,
            active=COALESCE(excluded.active,instruments.active),
            source_id=excluded.source_id,
            source_updated_at=COALESCE(excluded.source_updated_at,instruments.source_updated_at),
            fetched_at=excluded.fetched_at,
            raw_json=excluded.raw_json""",
            (code,symbol,name,isin,market,instrument_type,status,active,source_id,pick(row,"lastDate","updatedAt"),now_iso(),canonical(row)))
        return True, code

    def _persist_market_watch_observation(self, instrument_id: str, row: dict) -> bool:
        """Persist the exact raw market-watch row; its source date is unavailable."""
        payload = canonical(row)
        payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        with closing(self.db.connect()) as conn, conn:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO market_observations
                (observation_id, instrument_id, observation_type, observed_at,
                 fetched_at, source_id, currency_unit, payload_json, payload_hash)
                VALUES (?, ?, 'market_watch', NULL, ?, ?, NULL, ?, ?)""",
                (str(uuid.uuid4()), str(instrument_id), now_iso(),
                 TsetmcProvider.SOURCE_ID, payload, payload_hash),
            )
            return cursor.rowcount == 1


    def _persist_market_data_records(self, dataset_type: str, records: list[tuple[str, dict]]) -> dict:
        """Store source-backed quote/market-watch payloads with conservative normalization."""
        import math
        if dataset_type not in {"market_watch", "quote"}:
            raise ValueError("Only market_watch and quote datasets are supported")
        source_id = TsetmcProvider.SOURCE_ID
        field_map = {
            "open_price": ("pf", "priceFirst", "pFirst", "open"),
            "high_price": ("pmx", "priceMax", "high"),
            "low_price": ("pmn", "priceMin", "low"),
            "close_price": ("pcl", "pClosing", "closingPrice", "close"),
            "last_price": ("pdv", "pDrCotVal", "last", "lastPrice"),
            "previous_close": ("py", "priceYesterday", "yClose", "pYesterday"),
            "volume": ("qtj", "qTotTran5J", "volume"),
            "value": ("qtc", "qTotCap", "value"),
            "trade_count": ("ztt", "zTotTran", "tradeCount"),
        }
        started = now_iso()
        inserted = duplicates = rejected = 0
        with closing(self.db.connect()) as conn, conn:
            batch = conn.execute(
                """INSERT INTO market_data_batches
                   (source_id,dataset_type,started_at,status,metadata_json)
                   VALUES(?,?,?,'running',?)""",
                (source_id, dataset_type, started,
                 canonical({"normalization_version": "tsetmc_quote_alias_v2",
                            "observation_time_inferred": False, "units_verified": False})),
            ).lastrowid
            for index, pair in enumerate(records):
                try:
                    instrument_id, raw = pair
                    if not isinstance(raw, dict):
                        raise TypeError("source payload is not an object")
                    instrument = conn.execute(
                        "SELECT symbol FROM instruments WHERE instrument_id=?", (str(instrument_id),)
                    ).fetchone()
                    if instrument is None:
                        raise ValueError("instrument is not registered")
                    normalized_values = {}
                    invalid_fields = []
                    for field, aliases in field_map.items():
                        value = pick(raw, *aliases)
                        if value is None:
                            normalized_values[field] = None
                            continue
                        if isinstance(value, bool):
                            normalized_values[field] = None
                            invalid_fields.append(field)
                            continue
                        try:
                            number = float(value)
                            if not math.isfinite(number) or number < 0:
                                raise ValueError
                            normalized_values[field] = int(number) if number.is_integer() else number
                        except (TypeError, ValueError, OverflowError):
                            normalized_values[field] = None
                            invalid_fields.append(field)
                    recognized = sum(value is not None for value in normalized_values.values())
                    normalized = {
                        "instrument_id": str(instrument_id), "dataset_type": dataset_type,
                        "source_time_raw": pick(raw, "hEven", "time", "timestamp"),
                        **normalized_values, "price_unit": None, "volume_unit": None,
                        "currency": None, "adjustment_status": "unknown",
                        "normalization_version": "tsetmc_quote_alias_v2",
                        "units_verified": False, "observation_time_inferred": False,
                    }
                    quality = "unverified" if recognized and not invalid_fields else "raw_only" if not recognized else "incomplete"
                    raw_json, normalized_json = canonical(raw), canonical(normalized)
                    content_hash = digest({"source_id": source_id, "dataset_type": dataset_type,
                                           "instrument_id": str(instrument_id), "raw": raw})
                    cursor = conn.execute(
                        """INSERT OR IGNORE INTO market_data_records
                           (instrument_id,symbol,dataset_type,observation_time,received_at,
                            source_id,source_record_id,raw_json,normalized_json,content_hash,
                            quality_status,adjustment_status,unit_metadata_json,batch_id)
                           VALUES(?,?,?,NULL,?,?,?,?,?,?,?,?,?,?)""",
                        (str(instrument_id), instrument["symbol"], dataset_type, now_iso(),
                         source_id, None, raw_json, normalized_json, content_hash, quality,
                         "unknown", canonical({"price_unit": None, "volume_unit": None,
                                                "currency": None, "verified": False}), batch),
                    )
                    if cursor.rowcount:
                        inserted += 1
                        if invalid_fields or not recognized:
                            conn.execute(
                                """INSERT INTO market_data_quality_issues
                                   (record_id,batch_id,instrument_id,issue_code,severity,
                                    field_name,details_json,detected_at)
                                   VALUES(?,?,?,?,'warning',NULL,?,?)""",
                                (cursor.lastrowid, batch, str(instrument_id),
                                 "QUOTE_FIELDS_UNAVAILABLE_OR_INVALID",
                                 canonical({"invalid_fields": invalid_fields,
                                            "recognized_numeric_fields": recognized}), now_iso()),
                            )
                    else:
                        duplicates += 1
                except Exception as exc:
                    rejected += 1
                    conn.execute(
                        """INSERT INTO market_data_quality_issues
                           (record_id,batch_id,instrument_id,issue_code,severity,
                            field_name,details_json,detected_at)
                           VALUES(NULL,?,?, 'MARKET_DATA_RECORD_REJECTED','error',NULL,?,?)""",
                        (batch, str(pair[0]) if isinstance(pair, (tuple,list)) and pair else None,
                         canonical({"row_index": index, "error_type": type(exc).__name__,
                                    "error": str(exc)}), now_iso()),
                    )
            conn.execute(
                """UPDATE market_data_batches SET completed_at=?,record_count=?,
                   inserted_count=?,duplicate_count=?,rejected_count=?,status=? WHERE batch_id=?""",
                (now_iso(), len(records), inserted, duplicates, rejected,
                 "partial" if rejected else "completed", batch),
            )
        return {"batch_id": batch, "seen": len(records), "inserted": inserted,
                "duplicates": duplicates, "rejected": rejected,
                "status": "partial" if rejected else "completed",
                "units_verified": False, "observation_time_inferred": False}

    def _persist_daily_history_records(self, instrument_id: str, rows: list):
        """Persist source-native daily bars without guessing calendar or timezone."""
        import math

        source_id = TsetmcProvider.SOURCE_ID
        with closing(self.db.connect()) as conn, conn:
            table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_history_records'"
            ).fetchone()
            if not table:
                raise RuntimeError(
                    "market_history_records is missing; apply database migration 0030 first"
                )
            instrument = conn.execute(
                "SELECT symbol FROM instruments WHERE instrument_id=?",
                (str(instrument_id),),
            ).fetchone()
            if not instrument:
                raise ValueError("Instrument is not registered in the central database")

            started = now_iso()
            metadata = {
                "provider": source_id,
                "dataset": "daily_history",
                "source_date_semantics": "source-native raw date; calendar not inferred",
                "timezone_inference": False,
                "normalization_version": "tsetmc_daily_history_v1",
            }
            batch_cursor = conn.execute(
                """INSERT INTO market_data_batches
                   (source_id,dataset_type,started_at,status,metadata_json)
                   VALUES(?, 'daily_history', ?, 'running', ?)""",
                (source_id, started, canonical(metadata)),
            )
            batch_id = batch_cursor.lastrowid
            inserted = duplicates = rejected = incomplete = 0

            field_map = {
                "open_price": ("priceFirst", "pFirst", "open"),
                "high_price": ("priceMax", "pMax", "high"),
                "low_price": ("priceMin", "pMin", "low"),
                "close_price": ("pClosing", "closingPrice", "close"),
                "last_price": ("last", "pDrCotVal", "lastPrice"),
                "previous_close": ("priceYesterday", "yClose", "pYesterday"),
                "volume": ("qTotTran5J", "volume"),
                "value": ("qTotCap", "value"),
                "trade_count": ("zTotTran", "tradeCount"),
            }

            for index, raw in enumerate(rows):
                if not isinstance(raw, dict):
                    rejected += 1
                    conn.execute(
                        """INSERT INTO market_data_quality_issues
                           (record_id,batch_id,instrument_id,issue_code,severity,
                            field_name,details_json,detected_at)
                           VALUES(NULL,?,?, 'INVALID_DAILY_HISTORY_ROW','error',
                                  NULL,?,?)""",
                        (batch_id, str(instrument_id),
                         canonical({"row_index": index, "type": type(raw).__name__}),
                         now_iso()),
                    )
                    continue

                source_date_value = pick(raw, "dEven", "date", "dateValue")
                source_date_raw = (
                    str(source_date_value).strip()
                    if source_date_value is not None else None
                )
                date_valid = bool(
                    source_date_raw
                    and len(source_date_raw) == 8
                    and source_date_raw.isdigit()
                )

                normalized_values = {}
                invalid_fields = []
                for output, keys in field_map.items():
                    value = pick(raw, *keys)
                    if value is None:
                        normalized_values[output] = None
                        continue
                    if isinstance(value, bool):
                        normalized_values[output] = None
                        invalid_fields.append(output)
                        continue
                    try:
                        number = float(value)
                        if not math.isfinite(number) or number < 0:
                            raise ValueError
                        normalized_values[output] = (
                            int(number) if number.is_integer() else number
                        )
                    except (TypeError, ValueError, OverflowError):
                        normalized_values[output] = None
                        invalid_fields.append(output)

                required = ("open_price", "high_price", "low_price", "close_price", "volume")
                missing_fields = [
                    name for name in required if normalized_values[name] is None
                ]
                ohlc_values = [
                    normalized_values[name]
                    for name in ("open_price", "high_price", "low_price", "close_price")
                ]
                ohlc_inconsistent = False
                if all(value is not None for value in ohlc_values):
                    open_price, high_price, low_price, close_price = ohlc_values
                    ohlc_inconsistent = (
                        min(ohlc_values) <= 0
                        or high_price < max(open_price, low_price, close_price)
                        or low_price > min(open_price, high_price, close_price)
                    )
                if ohlc_inconsistent:
                    invalid_fields.append("ohlc_consistency")
                quality_status = (
                    "valid"
                    if date_valid and not missing_fields and not invalid_fields
                    else "incomplete"
                )
                if quality_status != "valid":
                    incomplete += 1
                normalized = {
                    "instrument_id": str(instrument_id),
                    "symbol": instrument["symbol"],
                    "source_date_raw": source_date_raw,
                    "source_calendar": None,
                    "observation_time": None,
                    **normalized_values,
                    "adjustment_status": "unknown",
                    "normalization_version": "tsetmc_daily_history_v1",
                }
                raw_json = canonical(raw)
                normalized_json = canonical(normalized)
                content_hash = digest({
                    "source_id": source_id,
                    "dataset_type": "daily_history",
                    "instrument_id": str(instrument_id),
                    "raw": raw,
                })
                cursor = conn.execute(
                    """INSERT OR IGNORE INTO market_history_records
                       (instrument_id,symbol,source_id,source_record_id,
                        source_date_raw,source_calendar,open_price,high_price,
                        low_price,close_price,last_price,previous_close,volume,value,
                        trade_count,price_unit,volume_unit,currency,
                        adjustment_status,raw_json,normalized_json,
                        content_hash,quality_status,batch_id,fetched_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        str(instrument_id), instrument["symbol"], source_id,
                        f"{instrument_id}:{source_date_raw}" if source_date_raw else None,
                        source_date_raw, None,
                        normalized_values["open_price"], normalized_values["high_price"],
                        normalized_values["low_price"], normalized_values["close_price"],
                        normalized_values["last_price"], normalized_values["previous_close"], normalized_values["volume"],
                        normalized_values["value"], normalized_values["trade_count"],
                        None, None, None, "unknown", raw_json, normalized_json,
                        content_hash, quality_status, batch_id, now_iso(),
                    ),
                )
                if cursor.rowcount == 0:
                    duplicates += 1
                    continue
                inserted += 1
                record_id = cursor.lastrowid

                issues = []
                if not date_valid:
                    issues.append((
                        "SOURCE_DATE_MISSING_OR_INVALID", "source_date_raw",
                        {"source_date_raw": source_date_raw},
                    ))
                if missing_fields:
                    issues.append((
                        "DAILY_BAR_FIELDS_MISSING", "normalized_json",
                        {"missing_fields": missing_fields},
                    ))
                if invalid_fields:
                    issues.append((
                        "DAILY_BAR_FIELDS_INVALID", "normalized_json",
                        {"invalid_fields": invalid_fields},
                    ))
                if ohlc_inconsistent:
                    issues.append((
                        "DAILY_BAR_OHLC_INCONSISTENT", "normalized_json",
                        {
                            "open_price": normalized_values["open_price"],
                            "high_price": normalized_values["high_price"],
                            "low_price": normalized_values["low_price"],
                            "close_price": normalized_values["close_price"],
                        },
                    ))
                for code, field, details in issues:
                    conn.execute(
                        """INSERT INTO market_data_quality_issues
                           (record_id,batch_id,instrument_id,issue_code,severity,
                            field_name,details_json,detected_at)
                           VALUES(?,?,?,?, 'warning',?,?,?)""",
                        (record_id, batch_id, str(instrument_id), code,
                         field, canonical(details), now_iso()),
                    )

            status = "partial" if rejected or incomplete else "completed"
            conn.execute(
                """UPDATE market_data_batches
                   SET completed_at=?,record_count=?,inserted_count=?,
                       duplicate_count=?,rejected_count=?,status=?
                   WHERE batch_id=?""",
                (now_iso(), len(rows), inserted, duplicates, rejected, status, batch_id),
            )

        return {
            "batch_id": batch_id,
            "seen": len(rows),
            "inserted": inserted,
            "duplicates": duplicates,
            "rejected": rejected,
            "incomplete": incomplete,
            "status": status,
            "source_calendar_inferred": False,
            "timezone_inferred": False,
        }


    def get_daily_history(
        self, instrument_id: str, start_date: str | None = None,
        end_date: str | None = None, limit: int = 1000,
    ) -> dict:
        """Read stored daily bars using untouched source-native date keys."""
        if not 1 <= int(limit) <= 10000:
            raise ValueError("limit must be between 1 and 10000")
        for label, value in (("start_date", start_date), ("end_date", end_date)):
            if value is not None and (len(str(value)) != 8 or not str(value).isdigit()):
                raise ValueError(f"{label} must be an 8-digit source-native date")
        clauses = ["instrument_id = ?"]
        params = [str(instrument_id)]
        if start_date is not None:
            clauses.append("source_date_raw >= ?")
            params.append(str(start_date))
        if end_date is not None:
            clauses.append("source_date_raw <= ?")
            params.append(str(end_date))
        params.append(int(limit))
        with closing(self.db.connect()) as conn:
            rows = conn.execute(
                """SELECT history_id, instrument_id, symbol, source_id,
                          source_record_id, source_date_raw, source_calendar,
                          open_price, high_price, low_price, close_price,
                          last_price, previous_close, volume, value, trade_count,
                          price_unit, volume_unit, currency, adjustment_status,
                          raw_json, normalized_json, quality_status, batch_id, fetched_at
                   FROM market_history_records
                   WHERE """ + " AND ".join(clauses) + """
                   ORDER BY source_date_raw DESC, history_id DESC LIMIT ?""",
                tuple(params),
            ).fetchall()
        records = []
        for row in rows:
            item = dict(row)
            item["raw"] = json.loads(item.pop("raw_json"))
            item["normalized"] = json.loads(item.pop("normalized_json"))
            records.append(item)
        return {
            "instrument_id": str(instrument_id),
            "records": records,
            "count": len(records),
            "source_date_semantics": "source-native; no calendar conversion",
            "calendar_inferred": False,
        }

    def collect_market_watch(self):
        source_id = TsetmcProvider.SOURCE_ID
        rid = self._run_start(source_id, "market_watch")
        try:
            rows = self.tsetmc.market_watch()
            if not isinstance(rows, list):
                raise TypeError("Market-watch response must be a list")

            saved = duplicates = 0
            observations_saved = observations_duplicates = 0
            errors = []
            market_data_rows = []
            seen_codes = set()

            for row in rows:
                if not isinstance(row, dict):
                    errors.append("non_object_row")
                    continue

                code = str(pick(
                    row, "insCode", "inscode", "instrumentId", "instrumentID",
                    "instrument_id", "insID", "insId", "id", default=""
                )).strip()

                if not code:
                    ok, result = self._upsert_instrument(row, source_id)
                    if not ok:
                        errors.append(result)
                    continue

                if code in seen_codes:
                    duplicates += 1
                    continue
                seen_codes.add(code)

                with closing(self.db.connect()) as c:
                    exists = c.execute(
                        "SELECT 1 FROM instruments WHERE instrument_id=?",
                        (code,)
                    ).fetchone()

                ok, result = self._upsert_instrument(row, source_id)
                if ok:
                    market_data_rows.append((code, row))
                    if exists:
                        duplicates += 1
                    else:
                        saved += 1
                    if self._persist_market_watch_observation(code, row):
                        observations_saved += 1
                    else:
                        observations_duplicates += 1
                else:
                    errors.append(result)

            market_data_persistence = self._persist_market_data_records(
                "market_watch", market_data_rows
            ) if market_data_rows else {"seen": 0, "inserted": 0, "duplicates": 0, "rejected": 0, "status": "empty"}
            if market_data_persistence["rejected"]:
                errors.append({"type": "market_data_persistence", "rejected": market_data_persistence["rejected"]})
            status = "partial" if errors else "success"
            self._run_finish(
                rid, status, len(rows), saved, duplicates, errors
            )
            return {
                "run_id": rid,
                "market_data_persistence": market_data_persistence,
                "seen": len(rows),
                "saved": saved,
                "duplicates": duplicates,
                "observations_saved": observations_saved,
                "observations_duplicates": observations_duplicates,
                "errors": errors,
                "raw_response_type": type(getattr(self.tsetmc, "last_market_watch_raw", None)).__name__,
                "raw_response_keys": sorted(getattr(self.tsetmc, "last_market_watch_raw", {}).keys()) if isinstance(getattr(self.tsetmc, "last_market_watch_raw", None), dict) else [],
            }
        except Exception as exc:
            self._run_finish(rid, "failed", 0, 0, 0, [str(exc)])
            raise

    def search_symbols(self, query: str):
        rows = self.tsetmc.search_instruments(query)
        saved=0; errors=[]
        for row in rows:
            if isinstance(row,dict):
                ok,detail=self._upsert_instrument(row,TsetmcProvider.SOURCE_ID)
                if ok: saved+=1
                else: errors.append(detail)
        return {"results":rows,"saved_to_central_database":saved,"errors":errors}

    @staticmethod
    def _normalize_client_type_observation(payload: dict) -> dict:
        """Normalize known TSETMC individual/legal buyer/seller fields only."""
        import math
        aliases = {
            "buy_individual_volume": ("buy_I_Volume",),
            "buy_legal_volume": ("buy_N_Volume",),
            "buy_individual_value": ("buy_I_Value",),
            "buy_legal_value": ("buy_N_Value",),
            "buy_individual_count": ("buy_I_Count",),
            "buy_legal_count": ("buy_N_Count",),
            "sell_individual_volume": ("sell_I_Volume",),
            "sell_legal_volume": ("sell_N_Volume",),
            "sell_individual_value": ("sell_I_Value",),
            "sell_legal_value": ("sell_N_Value",),
            "sell_individual_count": ("sell_I_Count",),
            "sell_legal_count": ("sell_N_Count",),
        }
        normalized, invalid = {}, []
        for output, keys in aliases.items():
            value = pick(payload, *keys)
            if value is None:
                normalized[output] = None
                continue
            if isinstance(value, bool):
                normalized[output] = None
                invalid.append(output)
                continue
            try:
                number = float(value)
                if not math.isfinite(number) or number < 0:
                    raise ValueError
                normalized[output] = int(number) if number.is_integer() else number
            except (TypeError, ValueError, OverflowError):
                normalized[output] = None
                invalid.append(output)
        recognized = sum(value is not None for value in normalized.values())
        return {
            **normalized,
            "quality_status": "incomplete" if invalid else "normalized" if recognized else "raw_only",
            "invalid_fields": invalid,
            "recognized_fields": recognized,
            "currency": None, "value_unit": None, "volume_unit": None,
            "units_verified": False,
            "normalization_version": "tsetmc_client_type_v1",
        }

    def _persist_participant_observation(self, instrument_id: str,
                                         observation_type: str, payload: Any) -> dict:
        """Persist raw client-type/shareholder rows; unknown shareholder schema stays raw."""
        if observation_type not in {"client_type", "shareholders"}:
            raise ValueError("Unsupported participant observation type")
        items = payload if isinstance(payload, list) else [payload]
        saved = duplicates = rejected = 0
        with closing(self.db.connect()) as conn, conn:
            for item in items:
                if item is None:
                    continue
                try:
                    if observation_type == "client_type" and isinstance(item, dict):
                        normalized = self._normalize_client_type_observation(item)
                    else:
                        normalized = {
                            "quality_status": "raw_only",
                            "normalization_version": "raw_only_v1",
                            "reason": "shareholder_fields_not_yet_verified",
                            "units_verified": False,
                        }
                    payload_hash = digest({
                        "source_id": TsetmcProvider.SOURCE_ID,
                        "instrument_id": str(instrument_id),
                        "observation_type": observation_type,
                        "raw": item,
                    })
                    cursor = conn.execute(
                        """INSERT OR IGNORE INTO market_observations
                           (observation_id,instrument_id,observation_type,observed_at,
                            fetched_at,source_id,currency_unit,payload_json,payload_hash)
                           VALUES(?,?,?,?,?,?,?,?,?)""",
                        (str(uuid.uuid4()), str(instrument_id), observation_type,
                         pick(item, "dEven", "date", "time") if isinstance(item, dict) else None,
                         now_iso(), TsetmcProvider.SOURCE_ID, None,
                         canonical({"raw": item, "normalized": normalized}), payload_hash),
                    )
                    if cursor.rowcount:
                        saved += 1
                    else:
                        duplicates += 1
                except Exception:
                    rejected += 1
        return {"seen": len([item for item in items if item is not None]),
                "saved": saved, "duplicates": duplicates, "rejected": rejected,
                "status": "partial" if rejected else "success"}

    def collect_symbol_history(self, ins_code: str, top: int = 0):
        """Fetch quote/history/client-type/shareholder data with per-feed outcomes."""
        sid = TsetmcProvider.SOURCE_ID
        rid = self._run_start(sid, "symbol_history")
        seen = saved = duplicates = 0
        errors, source_outcomes, participant_results = [], {}, {}
        daily_history_rows = []
        daily_history_result = {
            "seen": 0, "inserted": 0, "duplicates": 0,
            "rejected": 0, "incomplete": 0, "status": "not_fetched",
        }
        try:
            with closing(self.db.connect()) as conn:
                exists = conn.execute(
                    "SELECT 1 FROM instruments WHERE instrument_id=?", (str(ins_code),)
                ).fetchone()
            if not exists:
                raise ValueError(
                    "Instrument not in central instruments table. "
                    "Run market-watch collection first or add the symbol from a verified search result."
                )

            loaders = (
                ("instrument_info", lambda: self.tsetmc.instrument_info(ins_code)),
                ("quote", lambda: self.tsetmc.quote(ins_code)),
                ("daily_history", lambda: self.tsetmc.daily_history(ins_code, top)),
                ("client_type", lambda: self.tsetmc.client_type(ins_code)),
                ("shareholders", lambda: self.tsetmc.shareholders(ins_code)),
            )
            for kind, loader in loaders:
                try:
                    payload = loader()
                    items = payload if isinstance(payload, list) else [payload]
                    nonempty = [item for item in items if item not in (None, {}, [])]
                    if not nonempty:
                        source_outcomes[kind] = "empty_source_response"
                        errors.append({"type": kind, "status": "empty_source_response"})
                        continue
                    source_outcomes[kind] = "received"
                    if kind == "instrument_info" and isinstance(payload, dict):
                        reported_code = pick(
                            payload, "insCode", "inscode", "instrumentId",
                            "instrumentID", "instrument_id", "insID", "insId", "id",
                        )
                        if reported_code is not None and str(reported_code).strip() != str(ins_code):
                            source_outcomes[kind] = "identity_mismatch"
                            errors.append({
                                "type": "instrument_info_identity",
                                "requested_instrument_id": str(ins_code),
                                "reported_instrument_id": str(reported_code),
                                "status": "source_identity_mismatch",
                            })
                        else:
                            info_row = dict(payload)
                            info_row.setdefault("insCode", str(ins_code))
                            with closing(self.db.connect()) as info_conn:
                                existing_instrument = info_conn.execute(
                                    "SELECT symbol,name FROM instruments WHERE instrument_id=?",
                                    (str(ins_code),),
                                ).fetchone()
                            if existing_instrument:
                                if not pick(info_row, "lva", "lVa", "LVA", "lVal18AFC",
                                            "symbol", "ticker", "Symbol", "shortName",
                                            "shortname", "instrumentName"):
                                    info_row["lVal18AFC"] = existing_instrument["symbol"]
                                if not pick(info_row, "lvc", "lVc", "LVC", "lVal30",
                                            "name", "companyName", "longName"):
                                    info_row["lVal30"] = existing_instrument["name"]
                            updated, detail = self._upsert_instrument(info_row, sid)
                            if not updated:
                                errors.append({
                                    "type": "instrument_info_identity_persistence",
                                    "instrument_id": str(ins_code),
                                    "status": detail,
                                })
                    if kind == "daily_history":
                        daily_history_rows = nonempty
                    if kind == "quote" and isinstance(payload, dict):
                        quote_result = self._persist_market_data_records(
                            "quote", [(str(ins_code), payload)]
                        )
                        if quote_result["rejected"]:
                            errors.append({"type": "quote_persistence", "result": quote_result})
                    if kind in {"client_type", "shareholders"}:
                        participant_results[kind] = self._persist_participant_observation(
                            str(ins_code), kind, payload
                        )
                        if participant_results[kind]["rejected"]:
                            errors.append({"type": kind + "_persistence",
                                           "result": participant_results[kind]})
                        continue
                    for item in nonempty:
                        seen += 1
                        with closing(self.db.connect()) as conn, conn:
                            cursor = conn.execute(
                                """INSERT OR IGNORE INTO market_observations
                                   (observation_id,instrument_id,observation_type,observed_at,
                                    fetched_at,source_id,currency_unit,payload_json,payload_hash)
                                   VALUES(?,?,?,?,?,?,?,?,?)""",
                                (str(uuid.uuid4()), str(ins_code), kind,
                                 pick(item, "dEven", "date", "time") if isinstance(item, dict) else None,
                                 now_iso(), sid, None, canonical(item), digest(item)),
                            )
                            if cursor.rowcount:
                                saved += 1
                            else:
                                duplicates += 1
                except Exception as exc:
                    source_outcomes[kind] = "failed"
                    errors.append({"type": kind, "error": str(exc)})

            if daily_history_rows:
                try:
                    daily_history_result = self._persist_daily_history_records(
                        str(ins_code), daily_history_rows
                    )
                    if daily_history_result["rejected"] or daily_history_result["incomplete"]:
                        errors.append({"type": "daily_history_quality",
                                       "rejected": daily_history_result["rejected"],
                                       "incomplete": daily_history_result["incomplete"]})
                except Exception as exc:
                    errors.append({"type": "daily_history_persistence", "error": str(exc)})
            elif source_outcomes.get("daily_history") != "failed":
                daily_history_result = {
                    "seen": 0, "inserted": 0, "duplicates": 0,
                    "rejected": 0, "incomplete": 0, "status": "empty_source_response",
                }

            status = "partial" if errors else "success"
            self._run_finish(rid, status, seen, saved, duplicates, errors)
            return {
                "run_id": rid, "seen": seen, "saved": saved, "duplicates": duplicates,
                "source_outcomes": source_outcomes,
                "participant_persistence": participant_results,
                "daily_history": daily_history_result, "errors": errors, "status": status,
            }
        except Exception as exc:
            self._run_finish(rid, "failed", seen, saved, duplicates, [str(exc)])
            raise

    def _resolve_codal_document_identity(self, doc, source_id, document_hash):
        """Resolve only exact source identifiers; never infer identity from a symbol/name."""
        metadata = {}
        behzad = doc.get("_behzad_ai") if isinstance(doc, dict) else None
        if isinstance(behzad, dict) and isinstance(behzad.get("metadata"), dict):
            metadata = behzad["metadata"]

        company_code = pick(metadata, "company_code")
        if company_code is None:
            company_code = pick(doc, "companyCode", "CompanyCode", "company_code", "NscCode")
        company_code = str(company_code).strip() if company_code is not None else ""
        if not company_code:
            company_code = None

        supplied_instrument_id = pick(
            metadata, "instrument_id"
        ) or pick(doc, "instrument_id", "insCode", "InsCode", "instrumentId", "InstrumentID")
        instrument_id = str(supplied_instrument_id).strip() if supplied_instrument_id is not None else None
        if instrument_id == "":
            instrument_id = None

        instrument_row = None
        if instrument_id is not None:
            with closing(self.db.connect()) as conn:
                instrument_row = conn.execute(
                    "SELECT instrument_id, symbol, name, source_id FROM instruments WHERE instrument_id=?",
                    (instrument_id,),
                ).fetchone()
            if instrument_row is None:
                instrument_id = None

        company_id = ("CODAL:" + company_code) if company_code else None
        evidence = {
            "source_id": source_id,
            "source_namespace": "codal_company_code",
            "company_code": company_code,
            "supplied_instrument_id": str(supplied_instrument_id) if supplied_instrument_id is not None else None,
            "instrument_id_matched_central_registry": bool(instrument_row),
            "document_url": pick(metadata, "url") or pick(doc, "url", "Url", "letterUrl"),
            "document_content_hash": document_hash,
            "resolution_rule": "exact_external_ids_only_no_symbol_or_name_matching",
        }

        if company_id or instrument_id:
            from src.core.instrument_identity import InstrumentIdentityService
            identity = InstrumentIdentityService(self.db.path)
            if company_id:
                with closing(self.db.connect()) as conn:
                    company_exists = conn.execute(
                        "SELECT 1 FROM company_identity_registry WHERE company_id=?", (company_id,)
                    ).fetchone()
                if not company_exists:
                    identity.register_company(
                        company_id, canonical_name=pick(metadata, "company_name"),
                        country_code="IR", identity_status="provisional", evidence=evidence,
                    )
            if instrument_id and instrument_row:
                if identity.get_instrument(instrument_id) is None:
                    identity.register_instrument(
                        instrument_id,
                        canonical_symbol=instrument_row["symbol"],
                        canonical_name=instrument_row["name"],
                        country_code="IR", identity_status="provisional", evidence=evidence,
                    )
                identity.add_instrument_alias(
                    instrument_id, "tsetmc_instrument_id", instrument_id, evidence=evidence
                )
            if company_id and instrument_id:
                identity.link_company(
                    instrument_id, company_id, relationship_type="issuer",
                    evidence=evidence,
                )

        if company_id and instrument_id:
            status = "provisional"
        elif company_id or instrument_id:
            status = "provisional"
        else:
            status = "unresolved"
        return company_id, instrument_id, status, evidence

    def store_documents(self, source_id: str, documents: list[dict], document_type: str):
        saved=duplicates=0
        for doc in documents:
            h=digest(doc); did=str(uuid.uuid4())
            company_id, instrument_id, identity_status, identity_evidence = (
                self._resolve_codal_document_identity(doc, source_id, h)
                if source_id == CodalSearchProvider.SOURCE_ID
                else (None, None, "unresolved", {"rule": "non_codal_document"})
            )
            symbol = pick(doc,"symbol","Symbol","ticker")
            if instrument_id is not None and not symbol:
                with closing(self.db.connect()) as conn:
                    found = conn.execute("SELECT symbol FROM instruments WHERE instrument_id=?", (instrument_id,)).fetchone()
                if found:
                    symbol = found["symbol"]
            with closing(self.db.connect()) as c, c:
                cur=c.execute("""INSERT OR IGNORE INTO company_documents(
                    document_id,instrument_id,company_id,identity_resolution_status,
                    identity_evidence_json,symbol,document_type,title,published_at,url,
                    source_id,fetched_at,raw_json,content_hash)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(
                    did,instrument_id,company_id,identity_status,canonical(identity_evidence),
                    symbol,document_type,str(pick(doc,"title","Title","letterTitle",default="")),
                    pick(doc,"published_at","PublishDateTime","date"),
                    pick(doc,"url","Url","letterUrl"),source_id,now_iso(),canonical(doc),h
                ))
                if cur.rowcount: saved+=1
                else: duplicates+=1
        return {"seen":len(documents),"saved":saved,"duplicates":duplicates}

    def backfill_codal_document_identities(self):
        """Backfill exact Codal IDs from preserved raw records; symbol/name matching is forbidden."""
        with closing(self.db.connect()) as conn:
            rows = conn.execute(
                "SELECT document_id, instrument_id, symbol, raw_json, content_hash "
                "FROM company_documents WHERE source_id=? ORDER BY document_id",
                (CodalSearchProvider.SOURCE_ID,),
            ).fetchall()
        updated = unresolved = 0
        for row in rows:
            try:
                doc = json.loads(row["raw_json"] or "{}")
                if not isinstance(doc, dict):
                    unresolved += 1
                    continue
                if row["instrument_id"] and not pick(doc, "instrument_id", "insCode", "InsCode", "instrumentId", "InstrumentID"):
                    doc["instrument_id"] = row["instrument_id"]
                company_id, instrument_id, status, evidence = self._resolve_codal_document_identity(
                    doc, CodalSearchProvider.SOURCE_ID, row["content_hash"]
                )
                instrument_id = row["instrument_id"] or instrument_id
                symbol = row["symbol"]
                if instrument_id and not symbol:
                    with closing(self.db.connect()) as conn:
                        found = conn.execute("SELECT symbol FROM instruments WHERE instrument_id=?", (instrument_id,)).fetchone()
                    if found:
                        symbol = found["symbol"]
                with closing(self.db.connect()) as conn, conn:
                    conn.execute(
                        "UPDATE company_documents SET company_id=COALESCE(company_id, ?), "
                        "instrument_id=COALESCE(instrument_id, ?), symbol=COALESCE(symbol, ?), "
                        "identity_resolution_status=?, identity_evidence_json=? WHERE document_id=?",
                        (company_id, instrument_id, symbol, status, canonical(evidence), row["document_id"]),
                    )
                if status == "unresolved":
                    unresolved += 1
                else:
                    updated += 1
            except Exception:
                unresolved += 1
        return {"scanned": len(rows), "linked_or_provisional": updated, "unresolved": unresolved}

    def _persist_codal_market_events(self, documents, source_id):
        """Persist source-reported corporate events without inventing dates or values.

        Events are keyed only by source-native instrument/company identifiers.
        Publication timestamps remain exactly as supplied by Codal metadata.
        """
        import hashlib

        event_categories = {
            "capital_increase": "capital_increase",
            "dividend": "dividend",
            "assembly": "assembly",
            "material_disclosure": "material_disclosure",
        }
        inserted = duplicates = skipped = 0
        skipped_reasons = {}

        with closing(self.db.connect()) as conn, conn:
            for document in documents:
                ai = document.get("_behzad_ai", {})
                metadata = ai.get("metadata", {})
                categories = ai.get("classification", [])
                event_types = sorted({
                    event_categories[item]
                    for item in categories
                    if item in event_categories
                })
                if not event_types:
                    continue

                instrument_id = metadata.get("instrument_id")
                company_code = metadata.get("company_code")
                if instrument_id:
                    subject_key = "instrument:" + str(instrument_id)
                elif company_code:
                    subject_key = "codal_company_code:" + str(company_code)
                else:
                    skipped += len(event_types)
                    skipped_reasons["source_identity_missing"] = (
                        skipped_reasons.get("source_identity_missing", 0)
                        + len(event_types)
                    )
                    continue

                published_at = metadata.get("published_at")
                if published_at is None or not str(published_at).strip():
                    skipped += len(event_types)
                    skipped_reasons["publication_timestamp_missing"] = (
                        skipped_reasons.get("publication_timestamp_missing", 0)
                        + len(event_types)
                    )
                    continue

                title = str(document.get("title") or "").strip()
                if not title:
                    skipped += len(event_types)
                    skipped_reasons["event_title_missing"] = (
                        skipped_reasons.get("event_title_missing", 0)
                        + len(event_types)
                    )
                    continue

                for event_type in event_types:
                    source_document_key = (
                        metadata.get("letter_code")
                        or metadata.get("url")
                        or digest(document)
                    )
                    event_id = hashlib.sha256(
                        (source_id + "|" + str(source_document_key) + "|" + event_type)
                        .encode("utf-8")
                    ).hexdigest()
                    payload = {
                        "source_document_key": str(source_document_key),
                        "source_metadata": metadata,
                        "source_classification": categories,
                        "source_document": document,
                        "timestamp_preserved_as_reported": True,
                        "values_inferred": False,
                    }
                    payload_json = canonical(payload)
                    cur = conn.execute(
                        """
                        INSERT OR IGNORE INTO market_events(
                            event_id, subject_key, event_type, event_timestamp,
                            title, source, source_quality, expected_value,
                            actual_value, payload_json, payload_hash, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, ?)
                        """,
                        (
                            event_id, subject_key, event_type, str(published_at),
                            title, source_id, "unverified_source_metadata",
                            payload_json, digest(payload), now_iso(),
                        ),
                    )
                    if cur.rowcount:
                        inserted += 1
                    else:
                        duplicates += 1

        return {
            "inserted": inserted,
            "duplicates": duplicates,
            "skipped": skipped,
            "skipped_reasons": skipped_reasons,
            "synthetic_values_used": False,
            "timestamps_inferred": False,
        }

    def collect_codal_search(self, params: dict, document_type: str = "codal_disclosure"):
        sid=CodalSearchProvider.SOURCE_ID; rid=self._run_start(sid,"codal_search")
        try:
            result=self.codal.search(params)
            rows=[]
            if isinstance(result,list): rows=result
            elif isinstance(result,dict):
                for key in ("Letters","letters","items","data","Items"):
                    if isinstance(result.get(key),list): rows=result[key]; break
            normalized_rows = [
                normalize_codal_document(row)
                for row in rows
                if isinstance(row, dict)
            ]
            invalid_rows = len(rows) - len(normalized_rows)
            stored = self.store_documents(
                sid, normalized_rows, document_type
            )
            event_persistence = self._persist_codal_market_events(
                normalized_rows, sid
            )

            extraction_results = []
            extraction_errors = []

            from src.core.codal_financial_extractor import extract_and_persist
            import hashlib

            for row in normalized_rows:
                ai = row.get("_behzad_ai", {})
                categories = ai.get("classification", [])

                if not any(
                    x in categories
                    for x in ("financial_statement", "quarterly_report")
                ):
                    continue

                url = pick(row, "url", "Url", "letterUrl", "LetterUrl")

                if not url:
                    extraction_errors.append({
                        "document": row.get("title"),
                        "error": "document_url_missing",
                    })
                    continue

                try:
                    detail = fetch_codal_document_detail(
                        self.codal,
                        urljoin("https://www.codal.ir/", str(url)),
                    )
                    fetched = detail["raw_record"]
                    meta = ai.get("metadata", {})
                    # TracingNo/letter_code is the preferred stable disclosure ID.
                    # CompanyCode alone identifies an issuer, not an individual letter.
                    letter_code = pick(meta, "letter_code")
                    document_id = str(
                        letter_code or hashlib.sha256(
                            str(detail["url"]).encode("utf-8")
                        ).hexdigest()
                    )

                    instrument_id = meta.get("instrument_id")
                    if instrument_id is not None:
                        with closing(self.db.connect()) as db_conn:
                            known = db_conn.execute(
                                "SELECT 1 FROM instruments WHERE instrument_id=?",
                                (str(instrument_id),),
                            ).fetchone()
                        if not known:
                            instrument_id = None

                    extracted = extract_and_persist(
                        fetched["html"],
                        document_id,
                        self.db.path,
                        {
                            "company_id": ("CODAL:" + str(meta.get("company_code"))) if meta.get("company_code") else None,
                            "instrument_id": instrument_id,
                            "title": row.get("title"),
                            "source_url": detail["url"],
                            "source_encoding": fetched.get("fetch_metadata", {}).get("encoding"),
                        },
                    )

                    # Attach the fetched HTML, attachment hashes, extraction outcomes,
                    # and errors to the already stored source document. The raw source
                    # document remains the authority; no financial units are inferred.
                    enriched_document = dict(row)
                    enriched_document["_behzad_ai"] = {
                        **ai,
                        "document_detail": {
                            "url": detail["url"],
                            "fetch_metadata": detail["fetch_metadata"],
                            "raw_html": fetched["html"],
                            "raw_html_sha256": extracted["source_hash"],
                            "financial_tables": detail["financial_tables"],
                            "financial_metadata": detail["financial_metadata"],
                            "attachment_links": detail["links"],
                            "attachment_extractions": detail["attachment_extractions"],
                            "attachment_errors": detail["attachment_errors"],
                            "raw_html_preserved": True,
                        },
                    }
                    document_hash = digest(row)
                    with closing(self.db.connect()) as db_conn, db_conn:
                        stored_document = db_conn.execute(
                            "SELECT document_id FROM company_documents "
                            "WHERE source_id=? AND content_hash=?",
                            (sid, document_hash),
                        ).fetchone()
                        if stored_document:
                            db_conn.execute(
                                "UPDATE company_documents SET raw_json=? WHERE document_id=?",
                                (canonical(enriched_document), stored_document["document_id"]),
                            )

                    if detail["attachment_errors"]:
                        extraction_errors.extend({
                            "document": row.get("title"),
                            "attachment_error": item,
                        } for item in detail["attachment_errors"])

                    extraction_results.append({
                        "document_id": document_id,
                        "table_count": extracted["table_count"],
                        "source_hash": extracted["source_hash"],
                        "attachment_count": detail["attachment_count"],
                        "attachment_extractions": len(detail["attachment_extractions"]),
                        "attachment_errors": len(detail["attachment_errors"]),
                    })

                except Exception as exc:
                    extraction_errors.append({
                        "document": row.get("title"),
                        "error": str(exc),
                    })

            errors = (
                (
                    [{"error": "non_object_codal_record", "count": invalid_rows}]
                    if invalid_rows else []
                )
                + extraction_errors
            )

            status = "partial" if errors else "success"
            self._run_finish(
                rid, status, len(rows), stored["saved"],
                stored["duplicates"], errors
            )
            return {
                "response_keys": list(result.keys()) if isinstance(result, dict) else [],
                "classified": len(normalized_rows),
                "unclassified": sum(
                    "unclassified" in row["_behzad_ai"]["classification"]
                    for row in normalized_rows
                ),
                "invalid_records": invalid_rows,
                "financial_extractions": extraction_results,
                "financial_extraction_errors": extraction_errors,
                "event_persistence": event_persistence,
                "status": status,
                **stored
            }
        except Exception as exc:
            self._run_finish(rid,"failed",0,0,0,[str(exc)]); raise

    def collect_rss_feed(self, url: str, category: str):
        if category not in ("company_news","industry_news","economic_news","global_news"):
            raise ValueError("Unsupported feed category")
        sid="operator_rss_"+category; rid=self._run_start(sid,"rss_"+category)
        try:
            rows=self.rss.fetch(url); stored=self.store_documents(sid,rows,category)
            self._run_finish(rid,"success",stored["seen"],stored["saved"],stored["duplicates"],[])
            return stored
        except Exception as exc:
            self._run_finish(rid,"failed",0,0,0,[str(exc)]); raise

    def register_rss_source(self, category: str, url: str):
        if category not in ("company_news","industry_news","economic_news","global_news"):
            raise ValueError("Unsupported feed category")
        sid="operator_rss_"+category
        with closing(self.db.connect()) as c, c:
            c.execute("INSERT INTO data_sources(source_id,display_name,source_type,base_url,trust_level,enabled,notes,created_at,updated_at) VALUES(?,?,?,?,?,1,?,?,?) ON CONFLICT(source_id) DO UPDATE SET base_url=excluded.base_url,enabled=1,updated_at=excluded.updated_at",(sid,"Operator configured RSS: "+category,category,url,"operator_configured","URL supplied by operator; publisher authenticity and terms must be reviewed.",now_iso(),now_iso()))
        return sid

    def quality_report(self, stale_minutes: int = 60):
        if not isinstance(stale_minutes, (int, float)) or stale_minutes < 0:
            raise ValueError("stale_minutes must be a non-negative number")

        now = datetime.now(timezone.utc)
        detected_at = now_iso()
        issues = []

        with closing(self.db.connect()) as c, c:
            instruments = c.execute(
                """
                SELECT instrument_id, symbol, status, active, fetched_at, source_id
                FROM instruments
                """
            ).fetchall()

            for row in instruments:
                instrument_id = row["instrument_id"]
                source_id = row["source_id"]

                if not row["symbol"]:
                    issues.append((
                        "instrument", instrument_id, "missing_symbol",
                        "error", {}, source_id
                    ))

                try:
                    fetched = datetime.fromisoformat(row["fetched_at"])
                    if fetched.tzinfo is None:
                        fetched = fetched.replace(tzinfo=timezone.utc)
                    age = now - fetched.astimezone(timezone.utc)
                except (TypeError, ValueError, OverflowError):
                    age = timedelta(days=99999)

                if age > timedelta(minutes=stale_minutes):
                    issues.append((
                        "instrument", instrument_id, "stale_instrument",
                        "warning",
                        {"age_seconds": int(age.total_seconds())}, source_id
                    ))

                if row["active"] is None:
                    issues.append((
                        "instrument", instrument_id,
                        "activity_status_unknown", "warning",
                        {"status": row["status"]}, source_id
                    ))

            active_rows = c.execute(
                """
                SELECT issue_id, entity_type, entity_key, issue_code
                FROM data_quality_issues
                WHERE issue_code IN (
                    'stale_instrument',
                    'activity_status_unknown',
                    'missing_symbol'
                )
                AND resolved_at IS NULL
                """
            ).fetchall()

            active_index = {
                (r["entity_type"], r["entity_key"], r["issue_code"]): r["issue_id"]
                for r in active_rows
            }

            current_keys = set()

            for entity, key, code, severity, details, source_id in issues:
                key = str(key)
                identity = (entity, key, code)
                current_keys.add(identity)
                details_json = canonical(details)

                existing_id = active_index.get(identity)

                if existing_id:
                    c.execute(
                        """
                        UPDATE data_quality_issues
                        SET source_id=?, severity=?, details_json=?, detected_at=?
                        WHERE issue_id=? AND resolved_at IS NULL
                        """,
                        (source_id, severity, details_json, detected_at, existing_id)
                    )
                else:
                    c.execute(
                        """
                        INSERT INTO data_quality_issues(
                            issue_id, source_id, entity_type, entity_key, issue_code,
                            severity, details_json, detected_at
                        )
                        VALUES(?,?,?,?,?,?,?,?)
                        """,
                        (
                            str(uuid.uuid4()), source_id, entity, key, code,
                            severity, details_json, detected_at
                        )
                    )

            for identity, issue_id in active_index.items():
                if identity not in current_keys:
                    c.execute(
                        """
                        UPDATE data_quality_issues
                        SET resolved_at=?
                        WHERE issue_id=? AND resolved_at IS NULL
                        """,
                        (detected_at, issue_id)
                    )

            counts = c.execute(
                """
                SELECT issue_code, severity, COUNT(*) AS count
                FROM data_quality_issues
                WHERE resolved_at IS NULL
                GROUP BY issue_code, severity
                ORDER BY severity, issue_code
                """
            ).fetchall()

            instrument_count = c.execute(
                "SELECT COUNT(*) FROM instruments"
            ).fetchone()[0]
            observation_count = c.execute(
                "SELECT COUNT(*) FROM market_observations"
            ).fetchone()[0]
            document_count = c.execute(
                "SELECT COUNT(*) FROM company_documents"
            ).fetchone()[0]

            history_count = c.execute(
                "SELECT COUNT(*) FROM data_quality_issues"
            ).fetchone()[0]
            resolved_count = c.execute(
                """
                SELECT COUNT(*) FROM data_quality_issues
                WHERE resolved_at IS NOT NULL
                """
            ).fetchone()[0]

        return {
            "instruments": instrument_count,
            "observations": observation_count,
            "documents": document_count,
            "issues": [dict(row) for row in counts],
            "issue_history_records": history_count,
            "resolved_issue_records": resolved_count,
            "stale_threshold_minutes": stale_minutes,
        }

    def database_quality_snapshot(self):
        """Read-only DB-11 coverage snapshot; never mutates issue records."""
        snapshot = {
            "read_only": True, "synthetic_data_used": False,
            "tables": {}, "market_history": {}, "market_data_records": {},
            "codal_extraction": {},
            "identity": {}, "observations": {}, "ingestion": {},
        }
        with closing(self.db.connect_readonly()) as conn:
            names = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}

            def count_table(table):
                if table not in names:
                    return None
                return int(conn.execute('SELECT COUNT(*) FROM "' + table + '"').fetchone()[0])

            for table in (
                "instruments", "instrument_identity_registry",
                "instrument_identity_aliases", "company_identity_registry",
                "instrument_company_links", "market_observations",
                "market_data_records", "market_history_records",
                "market_data_batches", "data_sources", "ingestion_runs",
                "company_documents", "codal_extracted_statements",
                "codal_extracted_statement_rows", "canonical_financial_concepts",
                "codal_financial_concept_map", "financial_statements",
                "financial_statement_rows", "market_events",
                "event_reactions", "data_quality_issues",
            ):
                count = count_table(table)
                if count is not None:
                    snapshot["tables"][table] = count

            if "codal_extracted_statements" in names:
                statement_status = conn.execute(
                    "SELECT extraction_status,COUNT(*) AS n "
                    "FROM codal_extracted_statements GROUP BY extraction_status"
                ).fetchall()
                statement_row_count = (
                    int(conn.execute(
                        "SELECT COUNT(*) FROM codal_extracted_statement_rows"
                    ).fetchone()[0])
                    if "codal_extracted_statement_rows" in names else 0
                )
                snapshot["codal_extraction"]["statements"] = {
                    "total": int(conn.execute(
                        "SELECT COUNT(*) FROM codal_extracted_statements"
                    ).fetchone()[0]),
                    "status_counts": {
                        row["extraction_status"]: int(row["n"])
                        for row in statement_status
                    },
                    "missing_reporting_date": int(conn.execute(
                        "SELECT COUNT(*) FROM codal_extracted_statements "
                        "WHERE reporting_date IS NULL OR TRIM(reporting_date)=''"
                    ).fetchone()[0]),
                    "missing_unit_label": int(conn.execute(
                        "SELECT COUNT(*) FROM codal_extracted_statements "
                        "WHERE unit_label IS NULL OR TRIM(unit_label)=''"
                    ).fetchone()[0]),
                    "rows": statement_row_count,
                }
            if "codal_extracted_statement_rows" in names:
                columns = {
                    row["name"] for row in conn.execute(
                        "PRAGMA table_info(codal_extracted_statement_rows)"
                    ).fetchall()
                }
                if "canonical_mapping_status" in columns:
                    mappings = conn.execute(
                        "SELECT canonical_mapping_status,COUNT(*) AS n "
                        "FROM codal_extracted_statement_rows "
                        "GROUP BY canonical_mapping_status"
                    ).fetchall()
                    snapshot["codal_extraction"]["canonical_mapping_status_counts"] = {
                        row["canonical_mapping_status"]: int(row["n"])
                        for row in mappings
                    }
                if "canonical_concept_id" in columns:
                    snapshot["codal_extraction"]["canonical_mapped_rows"] = int(
                        conn.execute(
                            "SELECT COUNT(*) FROM codal_extracted_statement_rows "
                            "WHERE canonical_concept_id IS NOT NULL"
                        ).fetchone()[0]
                    )
            if "canonical_financial_concepts" in names:
                snapshot["codal_extraction"]["canonical_concepts"] = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM canonical_financial_concepts"
                    ).fetchone()[0]
                )
            if "codal_financial_concept_map" in names:
                mapping_status = conn.execute(
                    "SELECT mapping_status,COUNT(*) AS n "
                    "FROM codal_financial_concept_map GROUP BY mapping_status"
                ).fetchall()
                snapshot["codal_extraction"]["label_mappings"] = {
                    "total": int(conn.execute(
                        "SELECT COUNT(*) FROM codal_financial_concept_map"
                    ).fetchone()[0]),
                    "status_counts": {
                        row["mapping_status"]: int(row["n"])
                        for row in mapping_status
                    },
                }

            if "market_history_records" in names:
                row = conn.execute("""
                    SELECT COUNT(*) AS total,
                           COUNT(DISTINCT instrument_id) AS instruments,
                           SUM(CASE WHEN source_date_raw IS NULL OR TRIM(source_date_raw)='' THEN 1 ELSE 0 END) AS missing_source_date,
                           SUM(CASE WHEN open_price IS NULL OR high_price IS NULL OR low_price IS NULL OR close_price IS NULL OR volume IS NULL THEN 1 ELSE 0 END) AS missing_required_ohlcv,
                           SUM(CASE WHEN price_unit IS NULL OR currency IS NULL OR volume_unit IS NULL THEN 1 ELSE 0 END) AS unknown_units
                    FROM market_history_records
                """).fetchone()
                quality = conn.execute("""
                    SELECT quality_status, COUNT(*) AS count
                    FROM market_history_records GROUP BY quality_status ORDER BY quality_status
                """).fetchall()
                snapshot["market_history"] = {
                    "records": int(row["total"] or 0),
                    "instruments_with_history": int(row["instruments"] or 0),
                    "missing_source_date": int(row["missing_source_date"] or 0),
                    "missing_required_ohlcv": int(row["missing_required_ohlcv"] or 0),
                    "unknown_units": int(row["unknown_units"] or 0),
                    "quality_status_counts": {r["quality_status"]: int(r["count"]) for r in quality},
                }

            if "market_history_ingestion_state" in names:
                source_totals = conn.execute("""
                    SELECT source_id, COUNT(*) AS instrument_count
                    FROM instruments GROUP BY source_id
                """).fetchall()
                source_counts = {
                    row["source_id"]: int(row["instrument_count"])
                    for row in source_totals
                }
                checkpoint_rows = conn.execute("""
                    SELECT source_id, fetch_profile, status,
                           COUNT(*) AS instrument_count,
                           SUM(attempt_count) AS attempts,
                           SUM(records_received) AS records_received,
                           SUM(records_inserted) AS records_inserted,
                           SUM(records_duplicates) AS records_duplicates,
                           SUM(records_rejected) AS records_rejected,
                           MIN(source_date_min) AS source_date_min,
                           MAX(source_date_max) AS source_date_max
                    FROM market_history_ingestion_state
                    GROUP BY source_id, fetch_profile, status
                    ORDER BY source_id, fetch_profile, status
                """).fetchall()
                sources = {}
                for row in checkpoint_rows:
                    source_id = row["source_id"]
                    profile = row["fetch_profile"]
                    source = sources.setdefault(source_id, {
                        "eligible_instruments": source_counts.get(source_id, 0),
                        "profiles": {},
                    })
                    item = source["profiles"].setdefault(profile, {
                        "tracked_instruments": 0,
                        "completed_instruments": 0,
                        "pending_instruments": 0,
                        "attempts": 0,
                        "records_received": 0,
                        "records_inserted": 0,
                        "records_duplicates": 0,
                        "records_rejected": 0,
                        "status_counts": {},
                        "source_date_raw_min": None,
                        "source_date_raw_max": None,
                    })
                    count = int(row["instrument_count"] or 0)
                    item["tracked_instruments"] += count
                    item["status_counts"][row["status"]] = count
                    if row["status"] == "completed":
                        item["completed_instruments"] += count
                    for key in ("attempts", "records_received", "records_inserted",
                                "records_duplicates", "records_rejected"):
                        item[key] += int(row[key] or 0)
                    if row["source_date_min"] is not None:
                        current = item["source_date_raw_min"]
                        item["source_date_raw_min"] = min(current, row["source_date_min"]) if current else row["source_date_min"]
                    if row["source_date_max"] is not None:
                        current = item["source_date_raw_max"]
                        item["source_date_raw_max"] = max(current, row["source_date_max"]) if current else row["source_date_max"]
                for source in sources.values():
                    for item in source["profiles"].values():
                        item["pending_instruments"] = max(
                            0, source["eligible_instruments"] - item["completed_instruments"]
                        )
                snapshot["history_ingestion"] = {
                    "checkpoint_table_available": True,
                    "sources": sources,
                }

            if "market_data_records" in names:
                row = conn.execute("""
                    SELECT COUNT(*) AS total,
                           SUM(CASE WHEN observation_time IS NULL OR TRIM(observation_time)='' THEN 1 ELSE 0 END) AS missing_observation_time,
                           SUM(CASE WHEN raw_json IS NULL OR TRIM(raw_json) IN ('','{}','[]') THEN 1 ELSE 0 END) AS empty_raw_payload,
                           SUM(CASE WHEN normalized_json IS NULL OR TRIM(normalized_json) IN ('','{}','[]') THEN 1 ELSE 0 END) AS empty_normalized_payload
                    FROM market_data_records
                """).fetchone()
                quality = conn.execute("""
                    SELECT quality_status, COUNT(*) AS count
                    FROM market_data_records GROUP BY quality_status ORDER BY quality_status
                """).fetchall()
                snapshot["market_data_records"] = {
                    "records": int(row["total"] or 0),
                    "missing_observation_time": int(row["missing_observation_time"] or 0),
                    "empty_raw_payload": int(row["empty_raw_payload"] or 0),
                    "empty_normalized_payload": int(row["empty_normalized_payload"] or 0),
                    "quality_status_counts": {r["quality_status"]: int(r["count"]) for r in quality},
                }

            if "instrument_identity_registry" in names:
                row = conn.execute("""
                    SELECT COUNT(*) AS total,
                           SUM(CASE WHEN identity_status='verified' THEN 1 ELSE 0 END) AS verified,
                           SUM(CASE WHEN identity_status IS NULL OR identity_status<>'verified' THEN 1 ELSE 0 END) AS provisional
                    FROM instrument_identity_registry
                """).fetchone()
                snapshot["identity"] = {
                    "registry_records": int(row["total"] or 0),
                    "verified_records": int(row["verified"] or 0),
                    "provisional_or_unverified_records": int(row["provisional"] or 0),
                }

            if "market_observations" in names:
                row = conn.execute("""
                    SELECT COUNT(*) AS total,
                           SUM(CASE WHEN observed_at IS NULL OR TRIM(observed_at)='' THEN 1 ELSE 0 END) AS missing_observed_at,
                           SUM(CASE WHEN currency_unit IS NULL OR TRIM(currency_unit)='' THEN 1 ELSE 0 END) AS unknown_currency_unit
                    FROM market_observations
                """).fetchone()
                snapshot["observations"] = {
                    "records": int(row["total"] or 0),
                    "missing_observed_at": int(row["missing_observed_at"] or 0),
                    "unknown_currency_unit": int(row["unknown_currency_unit"] or 0),
                }

            if "ingestion_runs" in names:
                rows = conn.execute("""
                    SELECT status, COUNT(*) AS count FROM ingestion_runs
                    GROUP BY status ORDER BY status
                """).fetchall()
                snapshot["ingestion"]["run_status_counts"] = {
                    r["status"]: int(r["count"]) for r in rows
                }
            foreign_key_violations = len(conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall())

        health = self.db.read_only_integrity_check()
        snapshot["physical_integrity"] = {
            "ok": bool(health.get("ok")),
            "integrity": health.get("integrity"),
            "foreign_key_violations": foreign_key_violations,
            "migration_count": health.get("migration_count"),
        }
        snapshot["acceptance"] = (
            "PASS_PHYSICAL_INTEGRITY_ONLY"
            if snapshot["physical_integrity"]["ok"]
            and snapshot["physical_integrity"]["foreign_key_violations"] == 0
            else "FAIL_PHYSICAL_INTEGRITY"
        )
        return snapshot

    def audit_observation_contract(
        self, instrument_id, observation_type, payload,
        source_id=None
    ):
        from src.data.contracts import validate_observation
        import hashlib

        result = validate_observation(observation_type, payload)
        payload_text = canonical(payload)
        payload_hash = hashlib.sha256(
            payload_text.encode("utf-8")
        ).hexdigest()

        audit_id = str(uuid.uuid4())
        with closing(self.db.connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO data_contract_audits(
                    audit_id, source_id, instrument_id,
                    observation_type, payload_hash, valid,
                    issues_json, audited_at
                )
                VALUES(?,?,?,?,?,?,?,?)
                """,
                (
                    audit_id, source_id,
                    str(instrument_id) if instrument_id else None,
                    str(observation_type), payload_hash,
                    int(bool(result["valid"])),
                    canonical(result["issues"]), now_iso(),
                ),
            )

        return {
            "audit_id": audit_id,
            "payload_hash": payload_hash,
            **result,
        }


def fetch_codal_document_detail(provider, url):
    """Fetch and extract a Codal document without inventing missing fields."""
    if not hasattr(provider, "fetch_document_html"):
        raise TypeError("Provider must support fetch_document_html")

    fetched = provider.fetch_document_html(url)
    if not isinstance(fetched, dict):
        raise TypeError("Invalid Codal fetch response")

    html = fetched.get("html")
    final_url = fetched.get("url")

    if not isinstance(html, str) or not html.strip():
        raise ValueError("Codal response contains no HTML")
    if not isinstance(final_url, str) or not final_url.startswith("https://"):
        raise ValueError("Codal response contains an invalid final URL")

    raw_record = {
        "url": final_url,
        "html": html,
        "source": "codal",
        "fetch_metadata": {
            "http_status": fetched.get("http_status"),
            "encoding": fetched.get("encoding"),
            "content_bytes": fetched.get("content_bytes"),
        },
    }

    extracted = extract_codal_content({"html": html})
    financial_tables = extract_codal_financial_tables(html)
    financial_metadata = build_codal_financial_metadata(
        html, financial_tables
    )

    financial_table_validation = (
        validate_codal_financial_table_extraction(financial_tables)
    )

    enriched_financial_tables = enrich_codal_financial_tables(
        financial_tables
    )
    identity = validate_codal_instrument_identity(raw_record)


    links = extract_codal_links(html, final_url)
    attachment_results = []
    attachment_errors = []
    attachment_provider = getattr(provider, "fetch_document_attachment", None)
    if callable(attachment_provider):
        from urllib.parse import urlsplit
        from src.data.codal_attachments import extract_attachment
        candidates = [x for x in links if urlsplit(x["url"]).path.lower().endswith((".pdf", ".xlsx", ".xls")) or "downloadfile.aspx" in urlsplit(x["url"]).path.lower()][:10]
        for attachment_link in candidates:
            try:
                downloaded = attachment_provider(attachment_link["url"])
                import hashlib
                from pathlib import Path
                content_hash = hashlib.sha256(downloaded["content"]).hexdigest()
                raw_dir = Path(__file__).resolve().parents[2] / "data" / "raw" / "codal_attachments"
                raw_dir.mkdir(parents=True, exist_ok=True)
                raw_path = raw_dir / (content_hash + "." + downloaded["kind"])
                if not raw_path.exists():
                    raw_path.write_bytes(downloaded["content"])
                extracted_attachment = extract_attachment(downloaded)
                attachment_results.append({
                    "url": downloaded["url"], "format": downloaded["kind"],
                    "content_bytes": downloaded["content_bytes"],
                    "sha256": content_hash,
                    "raw_path": str(raw_path.relative_to(Path(__file__).resolve().parents[2])),
                    "extraction": extracted_attachment,
                    "raw_content_retained": True,
                })
            except Exception as exc:
                attachment_errors.append({"url": attachment_link["url"], "error": str(exc)})
    normalized = normalize_codal_document(raw_record)

    if not isinstance(normalized, dict):
        raise TypeError("Codal normalization returned an invalid result")

    return {
        "url": final_url,
        "source": "codal",
        "content": extracted,
        "financial_tables": financial_tables,
        "financial_metadata": financial_metadata,
        "enriched_financial_tables": enriched_financial_tables,
        "instrument_identity": identity,
        "financial_table_validation": financial_table_validation,
        "links": links,
        "attachment_count": len(links),
        "attachment_extractions": attachment_results,
        "attachment_errors": attachment_errors,
        "metadata": normalized.get("_behzad_ai", {}),
        "raw_record": raw_record,
        "fetch_metadata": raw_record["fetch_metadata"],
    }

def fetch_and_store_codal_document_detail(
    service, provider, url, instrument_id=None
):
    """Fetch, extract and persist a Codal document through the existing store."""
    import inspect

    detail = fetch_codal_document_detail(provider, url)

    record = dict(detail["raw_record"])
    record["_behzad_ai"] = {
        "document_type": "codal_detail",
        "extracted_content": detail["content"],
        "financial_tables": detail.get("financial_tables", {}),
        "financial_metadata": detail.get("financial_metadata", {}),
        "enriched_financial_tables": detail.get(
            "enriched_financial_tables", {}
        ),
        "instrument_identity": detail.get("instrument_identity", {}),
        "financial_table_validation": detail.get(
            "financial_table_validation", {}
        ),
        "attachments": detail["links"],
        "attachment_extractions": detail.get("attachment_extractions", []),
        "attachment_errors": detail.get("attachment_errors", []),
        "attachment_count": detail["attachment_count"],
        "metadata": detail["metadata"],
        "fetch_metadata": detail["fetch_metadata"],
        "raw_record_preserved": True,
    }

    store = getattr(service, "store_documents", None)
    if not callable(store):
        raise TypeError("Service has no callable store_documents method")

    signature = inspect.signature(store)
    parameters = signature.parameters

    aliases = {
        "source_id": getattr(provider, "SOURCE_ID", "codal_search_unofficial"),
        "source": getattr(provider, "SOURCE_ID", "codal_search_unofficial"),
        "source_name": getattr(provider, "SOURCE_ID", "codal_search_unofficial"),
        "documents": [record],
        "records": [record],
        "items": [record],
        "data": [record],
        "document_type": "codal_detail",
        "doc_type": "codal_detail",
        "type": "codal_detail",
        "instrument_id": instrument_id,
    }

    kwargs = {}
    positional = []
    has_var_keyword = False

    for name, parameter in parameters.items():
        if name == "self":
            continue

        if parameter.kind == inspect.Parameter.VAR_KEYWORD:
            has_var_keyword = True
            continue

        if parameter.kind == inspect.Parameter.VAR_POSITIONAL:
            continue

        if name in aliases:
            value = aliases[name]
            if value is None and name == "instrument_id":
                continue

            if parameter.kind == inspect.Parameter.POSITIONAL_ONLY:
                positional.append(value)
            else:
                kwargs[name] = value
        elif parameter.default is inspect.Parameter.empty:
            raise TypeError(
                "Unsupported required store_documents parameter: " + name
            )

    if has_var_keyword:
        for name in ("source_id", "documents", "document_type"):
            if name not in kwargs and name not in parameters:
                kwargs[name] = aliases[name]

    stored = store(*positional, **kwargs)

    return {
        "url": detail["url"],
        "source": detail["source"],
        "attachment_count": detail["attachment_count"],
        "stored": True,
        "storage_result": stored,
        "metadata": detail["metadata"],
    }

def extract_codal_financial_tables(html):
    """
    Extract HTML tables without inventing financial values,
    converting units, or assuming accounting-period semantics.
    """
    from html.parser import HTMLParser
    import re

    class TableParser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tables = []
            self.current_table = None
            self.current_row = None
            self.current_cell = None
            self.cell_tag = None
            self.ignore_depth = 0

        def handle_starttag(self, tag, attrs):
            tag = tag.lower()

            if tag in ("script", "style"):
                self.ignore_depth += 1
                return

            if self.ignore_depth:
                return

            if tag == "table":
                if self.current_table is None:
                    self.current_table = []

            elif tag == "tr" and self.current_table is not None:
                self.current_row = []

            elif tag in ("td", "th") and self.current_row is not None:
                self.current_cell = []
                self.cell_tag = tag

            elif tag == "br" and self.current_cell is not None:
                self.current_cell.append(" ")

        def handle_endtag(self, tag):
            tag = tag.lower()

            if tag in ("script", "style") and self.ignore_depth:
                self.ignore_depth -= 1
                return

            if self.ignore_depth:
                return

            if tag in ("td", "th") and self.current_cell is not None:
                value = re.sub(
                    r"\s+", " ", "".join(self.current_cell)
                ).strip()
                self.current_row.append({
                    "text": value,
                    "kind": self.cell_tag,
                })
                self.current_cell = None
                self.cell_tag = None

            elif tag == "tr" and self.current_row is not None:
                if self.current_table is not None:
                    if self.current_row:
                        self.current_table.append(self.current_row)
                self.current_row = None

            elif tag == "table" and self.current_table is not None:
                if self.current_table:
                    self.tables.append(self.current_table)
                self.current_table = None

        def handle_data(self, data):
            if self.ignore_depth:
                return
            if self.current_cell is not None:
                self.current_cell.append(data)

    parser = TableParser()
    parser.feed(str(html or ""))
    parser.close()

    output = []

    for table_index, rows in enumerate(parser.tables):
        normalized_rows = []

        for row_index, row in enumerate(rows):
            cells = [
                {
                    "text": cell["text"],
                    "kind": cell["kind"],
                    "raw_value": cell["text"],
                }
                for cell in row
            ]

            normalized_rows.append({
                "row_index": row_index,
                "cells": cells,
            })

        output.append({
            "table_index": table_index,
            "row_count": len(normalized_rows),
            "rows": normalized_rows,
            "extraction_method": "html_table_structure",
        })

    return {
        "tables": output,
        "table_count": len(output),
        "source_format": "html",
        "values_converted": False,
        "units_inferred": False,
        "periods_inferred": False,
    }


def validate_codal_financial_table_extraction(result):
    """Validate extracted table structure without interpreting its values."""
    if not isinstance(result, dict):
        raise TypeError("Table extraction result must be a dictionary")

    tables = result.get("tables")
    if not isinstance(tables, list):
        raise ValueError("Tables must be a list")

    if result.get("table_count") != len(tables):
        raise ValueError("Table count mismatch")

    for table in tables:
        if not isinstance(table, dict):
            raise ValueError("Invalid table record")

        rows = table.get("rows")
        if not isinstance(rows, list):
            raise ValueError("Invalid table rows")

        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Invalid table row")

            cells = row.get("cells")
            if not isinstance(cells, list):
                raise ValueError("Invalid table cells")

            for cell in cells:
                if not isinstance(cell, dict):
                    raise ValueError("Invalid table cell")
                if not isinstance(cell.get("text"), str):
                    raise ValueError("Invalid cell text")
                if cell.get("raw_value") != cell.get("text"):
                    raise ValueError("Raw value was modified")

    if result.get("values_converted") is not False:
        raise ValueError("Unexpected value conversion")

    if result.get("units_inferred") is not False:
        raise ValueError("Unexpected unit inference")

    if result.get("periods_inferred") is not False:
        raise ValueError("Unexpected period inference")

    return {
        "valid": True,
        "table_count": len(tables),
        "row_count": sum(len(t["rows"]) for t in tables),
    }

def classify_codal_financial_statement(title, table_text=""):
    """Classify only when explicit textual evidence supports a category."""
    text = (str(title or "") + " " + str(table_text or "")).strip()
    normalized = text.replace("\u200c", " ")

    rules = [
        (
            "cash_flow",
            ("جریان وجوه نقد", "جریان نقدی", "صورت جریان وجوه"),
        ),
        (
            "income_statement",
            ("صورت سود و زیان", "سود و زیان جامع", "صورت عملکرد مالی"),
        ),
        (
            "balance_sheet",
            ("صورت وضعیت مالی", "ترازنامه"),
        ),
        (
            "changes_in_equity",
            ("تغییرات در حقوق مالکانه", "تغییرات حقوق صاحبان سهام"),
        ),
    ]

    matches = []
    for category, phrases in rules:
        if any(phrase in normalized for phrase in phrases):
            matches.append(category)

    if len(matches) == 1:
        return {
            "category": matches[0],
            "classification_status": "classified",
            "evidence": "explicit_title_or_table_text",
        }

    if len(matches) > 1:
        return {
            "category": None,
            "classification_status": "ambiguous",
            "evidence": "multiple_category_matches",
        }

    return {
        "category": None,
        "classification_status": "unclassified",
        "evidence": None,
    }


def extract_codal_explicit_units(text):
    """Return only units explicitly present in source text."""
    import re

    value = str(text or "")
    patterns = [
        ("rial", r"ریال"),
        ("thousand_rial", r"هزار\s*ریال"),
        ("million_rial", r"میلیون\s*ریال"),
        ("billion_rial", r"میلیارد\s*ریال"),
        ("share", r"سهم"),
        ("percent", r"درصد|٪|%"),
    ]

    found = []
    for unit, pattern in patterns:
        if re.search(pattern, value):
            found.append({
                "unit": unit,
                "evidence": re.search(pattern, value).group(0),
                "source_text": value,
            })

    unique = []
    seen = set()
    for item in found:
        if item["unit"] not in seen:
            seen.add(item["unit"])
            unique.append(item)

    return {
        "units": unique,
        "unit_count": len(unique),
        "unit_status": "explicit" if unique else "not_specified",
        "conversion_performed": False,
    }


def extract_codal_explicit_period(text):
    """Extract explicit reporting-period phrases; do not infer dates."""
    import re

    value = str(text or "")
    patterns = [
        r"سه\s*ماهه",
        r"شش\s*ماهه",
        r"نه\s*ماهه",
        r"دوازده\s*ماهه",
        r"یک\s*ماهه",
        r"سالانه",
        r"میان\s*دوره\s*ای",
    ]

    matches = []
    for pattern in patterns:
        for match in re.finditer(pattern, value):
            phrase = re.sub(r"\s+", " ", match.group(0)).strip()
            if phrase not in matches:
                matches.append(phrase)

    if len(matches) == 1:
        return {
            "period_label": matches[0],
            "period_status": "explicit",
            "source_text": value,
        }

    if len(matches) > 1:
        return {
            "period_label": None,
            "period_status": "ambiguous",
            "candidates": matches,
            "source_text": value,
        }

    return {
        "period_label": None,
        "period_status": "not_specified",
        "source_text": value,
    }


def enrich_codal_financial_tables(tables, document_title=None):
    """Add conservative classifications and explicit metadata to extracted tables."""
    if not isinstance(tables, dict):
        raise TypeError("Financial tables must be a dictionary")

    raw_tables = tables.get("tables")
    if not isinstance(raw_tables, list):
        raise ValueError("Financial tables list is missing")

    enriched = []

    for table in raw_tables:
        rows = table.get("rows", [])
        all_text = " ".join(
            cell.get("text", "")
            for row in rows
            for cell in row.get("cells", [])
        )

        classification = classify_codal_financial_statement(
            document_title, all_text
        )
        units = extract_codal_explicit_units(
            str(document_title or "") + " " + all_text
        )
        period = extract_codal_explicit_period(
            str(document_title or "") + " " + all_text
        )

        enriched.append({
            **table,
            "financial_statement": classification,
            "explicit_units": units,
            "explicit_period": period,
            "raw_rows_preserved": True,
        })

    return {
        **tables,
        "tables": enriched,
        "semantic_enrichment": True,
        "values_converted": False,
        "units_inferred": False,
        "periods_inferred": False,
    }


def validate_codal_instrument_identity(record, instrument_id=None):
    """Validate identity linkage without creating or guessing an instrument."""
    if not isinstance(record, dict):
        raise TypeError("Codal record must be a dictionary")

    candidate = instrument_id
    if candidate is None:
        candidate = record.get("instrument_id")

    if candidate is None or str(candidate).strip() == "":
        return {
            "identity_status": "unlinked",
            "instrument_id": None,
            "reason": "stable_instrument_id_not_available",
        }

    return {
        "identity_status": "linked",
        "instrument_id": str(candidate).strip(),
        "reason": None,
    }

def extract_codal_explicit_dates(text):
    """Extract dates explicitly present in source text without calendar conversion."""
    import re

    value = str(text or "")
    digit = r"[0-9۰-۹٠-٩]"
    year = rf"(?:13|14|20){digit}{{2}}"
    month = rf"{digit}{{1,2}}"
    day = rf"{digit}{{1,2}}"
    pattern = re.compile(
        rf"(?<!{digit}){year}[./-]{month}[./-]{day}(?!{digit})"
    )

    found = []
    seen = set()

    for match in pattern.finditer(value):
        raw = match.group(0)
        if raw not in seen:
            seen.add(raw)
            found.append(raw)

    return {
        "dates": [
            {
                "raw_value": raw,
                "calendar": None,
                "normalized_date": None,
                "source": "explicit_text",
            }
            for raw in found
        ],
        "date_count": len(found),
        "calendar_inferred": False,
        "date_conversion_performed": False,
    }


def extract_codal_financial_line_items(tables):
    """Extract raw financial rows while preserving labels and source values."""
    if not isinstance(tables, dict):
        raise TypeError("Tables must be a dictionary")

    raw_tables = tables.get("tables")
    if not isinstance(raw_tables, list):
        raise ValueError("Tables must contain a list")

    output = []

    for table in raw_tables:
        if not isinstance(table, dict):
            continue

        table_index = table.get("table_index")
        rows = table.get("rows", [])

        if not isinstance(rows, list):
            continue

        for row in rows:
            if not isinstance(row, dict):
                continue

            cells = row.get("cells", [])
            if not isinstance(cells, list) or len(cells) < 2:
                continue

            normalized_cells = []
            for cell in cells:
                if not isinstance(cell, dict):
                    continue

                raw = cell.get("raw_value", cell.get("text", ""))
                text_value = cell.get("text", "")

                normalized_cells.append({
                    "raw_value": raw if isinstance(raw, str) else str(raw),
                    "text": text_value if isinstance(text_value, str) else str(text_value),
                })

            if len(normalized_cells) < 2:
                continue

            label = normalized_cells[0]["raw_value"]
            values = [
                {
                    "column_index": index,
                    "raw_value": cell["raw_value"],
                    "text": cell["text"],
                }
                for index, cell in enumerate(normalized_cells[1:], start=1)
            ]

            if not str(label).strip() and not any(
                str(item["raw_value"]).strip() for item in values
            ):
                continue

            output.append({
                "table_index": table_index,
                "row_index": row.get("row_index"),
                "label_raw": label,
                "values": values,
                "source_preserved": True,
                "numeric_conversion_performed": False,
            })

    return {
        "items": output,
        "item_count": len(output),
        "source_values_preserved": True,
        "numeric_conversion_performed": False,
    }


def validate_codal_line_items(result):
    """Validate line-item structure and preservation of raw source values."""
    if not isinstance(result, dict):
        raise TypeError("Line item result must be a dictionary")

    items = result.get("items")
    if not isinstance(items, list):
        raise ValueError("Line items must be a list")

    if result.get("item_count") != len(items):
        raise ValueError("Line item count mismatch")

    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid line item")

        if not isinstance(item.get("label_raw"), str):
            raise ValueError("Invalid raw line item label")

        if item.get("source_preserved") is not True:
            raise ValueError("Source preservation flag missing")

        if item.get("numeric_conversion_performed") is not False:
            raise ValueError("Unexpected numeric conversion")

        values = item.get("values")
        if not isinstance(values, list):
            raise ValueError("Invalid line item values")

        for value in values:
            if not isinstance(value, dict):
                raise ValueError("Invalid line item value")

            if not isinstance(value.get("raw_value"), str):
                raise ValueError("Raw value must remain text")

            if not isinstance(value.get("text"), str):
                raise ValueError("Cell text must remain text")

    return {
        "valid": True,
        "item_count": len(items),
    }


def build_codal_financial_metadata(html, tables):
    """Build metadata from raw HTML and visible text without guessing."""
    if not isinstance(html, str):
        raise TypeError("HTML must be text")

    if not isinstance(tables, dict):
        raise TypeError("Financial tables must be a dictionary")

    raw_dates = extract_codal_explicit_dates(html)

    visible = extract_codal_content({"html": html})
    visible_text = visible.get("text", "") if isinstance(visible, dict) else ""

    visible_dates = extract_codal_explicit_dates(visible_text)

    merged_dates = []
    seen_dates = set()

    for item in raw_dates["dates"] + visible_dates["dates"]:
        raw = item["raw_value"]
        if raw not in seen_dates:
            seen_dates.add(raw)
            merged_dates.append(item)

    dates = {
        "dates": merged_dates,
        "date_count": len(merged_dates),
        "calendar_inferred": False,
        "date_conversion_performed": False,
    }

    line_items = extract_codal_financial_line_items(tables)
    validation = validate_codal_line_items(line_items)

    return {
        "explicit_dates": dates,
        "line_items": line_items,
        "line_item_validation": validation,
        "visible_text_extracted": bool(visible_text),
        "source_html_preserved": True,
        "date_calendar_inferred": False,
        "numeric_conversion_performed": False,
    }
