"""Provider adapters. TSETMC endpoints are undocumented/unofficial and may change."""
from __future__ import annotations
from urllib.parse import quote
from .http import JsonHttpClient

class TsetmcProvider:
    SOURCE_ID = "tsetmc_cdn_unofficial"
    BASE_URL = "https://cdn.tsetmc.com/api"
    def __init__(self, client: JsonHttpClient | None = None, base_url: str = BASE_URL):
        self.client, self.base_url = client or JsonHttpClient(), base_url.rstrip("/")
    def _get(self, path): return self.client.get_json(self.base_url + "/" + path.lstrip("/"))
    def search_instruments(self, query: str):
        data = self._get("Instrument/GetInstrumentSearch/" + quote(query, safe=""))
        return data.get("instrumentSearch", []) if isinstance(data, dict) else data
    def market_watch(self):
        """Fetch and normalize market-watch rows across known response envelopes.

        The endpoint is undocumented. Preserve the raw payload for diagnostics;
        only rows with both a stable instrument code and a symbol are returned.
        """
        data = self.client.get_json(
            self.base_url + "/ClosingPrice/GetMarketWatch",
            params={"market": 0, "paperTypes[]": [1,2,3,4,5,6,7,8,9],
                    "withBestLimits": "false", "hEven": 0, "RefID": 0},
        )
        self.last_market_watch_raw = data
        return self._market_watch_rows(data)

    @staticmethod
    def _market_watch_rows(payload):
        code_keys = ("insCode", "inscode", "instrumentId", "instrumentID",
                     "instrument_id", "insID", "insId", "id")
        symbol_keys = ("lVal18AFC", "symbol", "ticker", "Symbol",
                       "shortName", "shortname", "instrumentName")
        containers = {"marketwatch", "marketWatch", "market_watch", "items",
                      "data", "result", "results", "rows", "instruments",
                      "instrumentList", "closingPriceInfo", "closingPrices"}
        found, seen = [], set()
        def walk(value, depth=0):
            if depth > 12:
                return
            if isinstance(value, dict):
                keys = set(value)
                has_code = any(k in keys and value[k] not in (None, "") for k in code_keys)
                has_symbol = any(k in keys and value[k] not in (None, "") for k in symbol_keys)
                if has_code and has_symbol:
                    marker = str(next(value[k] for k in code_keys if k in value and value[k] not in (None, "")))
                    if marker not in seen:
                        seen.add(marker); found.append(value)
                    return
                for key, child in value.items():
                    if isinstance(child, (dict, list)):
                        walk(child, depth + 1)
            elif isinstance(value, list):
                for child in value:
                    walk(child, depth + 1)
        walk(payload)
        return found
    def instrument_info(self, ins_code: str):
        data = self._get(f"Instrument/GetInstrumentInfo/{quote(str(ins_code), safe='')}")
        return data.get("instrumentInfo", data) if isinstance(data, dict) else data
    def quote(self, ins_code: str):
        data = self._get(f"ClosingPrice/GetClosingPriceInfo/{quote(str(ins_code), safe='')}")
        return data.get("closingPriceInfo", data) if isinstance(data, dict) else data
    def daily_history(self, ins_code: str, top: int = 0):
        data = self._get(f"ClosingPrice/GetClosingPriceDailyList/{quote(str(ins_code), safe='')}/{int(top)}")
        return data.get("closingPriceDaily", []) if isinstance(data, dict) else data
    def client_type(self, ins_code: str):
        data = self._get(f"ClientType/GetClientType/{quote(str(ins_code), safe='')}/1/0")
        return data.get("clientType", data) if isinstance(data, dict) else data
    def shareholders(self, ins_code: str):
        data = self._get(f"Shareholder/GetInstrumentShareHolderLast/{quote(str(ins_code), safe='')}")
        return data.get("instrumentShareholder", data) if isinstance(data, dict) else data

class CodalSearchProvider:
    """Configurable Codal search adapter; API is not officially documented."""
    SOURCE_ID = "codal_search_unofficial"
    BASE_URL = "https://search.codal.ir/api/search/v2/q"
    def __init__(self, client: JsonHttpClient | None = None, endpoint: str = BASE_URL):
        self.client, self.endpoint = client or JsonHttpClient(), endpoint
    def search(self, params: dict):
        return self.client.get_json(self.endpoint, params=params)

    def fetch_document_html(self, url: str, max_bytes: int = 8388608,
                            timeout: int = 20) -> dict:
        """Fetch a Codal HTML document with host and size restrictions."""
        import urllib.request
        from urllib.parse import urlsplit

        allowed_hosts = {
            "codal.ir",
            "www.codal.ir",
            "search.codal.ir",
        }

        def validate_url(value):
            parsed = urlsplit(str(value))
            host = (parsed.hostname or "").lower()
            if parsed.scheme != "https" or host not in allowed_hosts:
                raise ValueError("URL is not an allowed HTTPS Codal URL")
            if parsed.username or parsed.password:
                raise ValueError("Credentials in URL are not allowed")
            return parsed

        validate_url(url)

        class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                validate_url(newurl)
                return super().redirect_request(
                    req, fp, code, msg, headers, newurl
                )

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "BEHZAD_AI/1.0",
                "Accept": "text/html,application/xhtml+xml",
            },
            method="GET",
        )

        opener = urllib.request.build_opener(SafeRedirectHandler())

        with opener.open(request, timeout=timeout) as response:
            final_url = response.geturl()
            validate_url(final_url)

            status = getattr(response, "status", 200)
            if status < 200 or status >= 300:
                raise RuntimeError("Codal HTTP status: " + str(status))

            content = response.read(max_bytes + 1)
            if len(content) > max_bytes:
                raise ValueError("Codal document exceeds maximum size")

            headers = getattr(response, "headers", None)
            charset = None
            if headers is not None:
                try:
                    charset = headers.get_content_charset()
                except Exception:
                    charset = None

        encoding = charset or "utf-8-sig"
        try:
            html = content.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            try:
                html = content.decode("windows-1256")
                encoding = "windows-1256"
            except UnicodeDecodeError:
                html = content.decode("utf-8", errors="replace")
                encoding = "utf-8-replace"

        return {
            "url": final_url,
            "html": html,
            "encoding": encoding,
            "http_status": status,
            "content_bytes": len(content),
            "source": "codal",
        }


class RssJsonFeedProvider:
    """Fetch JSON endpoints configured by operator; RSS parsing is intentionally not implicit."""
    def __init__(self, client: JsonHttpClient | None = None): self.client = client or JsonHttpClient()
    def fetch_json(self, endpoint: str, params: dict | None = None): return self.client.get_json(endpoint, params)

class RssFeedProvider:
    """Minimal RSS 2.0 / Atom parser using the Python standard library."""
    def __init__(self, client: JsonHttpClient | None = None): self.client = client or JsonHttpClient()
    def fetch(self, url: str):
        from urllib.request import Request, urlopen
        from urllib.parse import urlsplit
        import xml.etree.ElementTree as ET
        parsed=urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("RSS feed URL must be an absolute HTTP(S) URL")
        req=Request(url,headers={"User-Agent":self.client.user_agent,"Accept":"application/rss+xml,application/atom+xml,application/xml,text/xml,*/*"})
        with urlopen(req,timeout=self.client.timeout) as response: raw=response.read()
        root=ET.fromstring(raw); rows=[]
        def val(node,*names):
            for child in list(node):
                tag=child.tag.split("}")[-1].lower()
                if tag in names: return (child.text or "").strip()
            return ""
        for node in root.iter():
            tag=node.tag.split("}")[-1].lower()
            if tag not in ("item","entry"): continue
            link=val(node,"link")
            if not link:
                for child in list(node):
                    if child.tag.split("}")[-1].lower()=="link": link=child.attrib.get("href",""); break
            rows.append({"title":val(node,"title"),"url":link,"published_at":val(node,"pubdate","published","updated"),"summary":val(node,"description","summary","content")})
        return rows
