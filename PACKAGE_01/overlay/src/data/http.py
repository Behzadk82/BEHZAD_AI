"""Small standard-library HTTP client with bounded retries and clear failures."""
from __future__ import annotations
import json, time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

class SourceError(RuntimeError):
    pass

class JsonHttpClient:
    def __init__(self, timeout: float = 20.0, retries: int = 2, user_agent: str = "BEHZAD_AI/0.2 (data research client)", min_interval: float = 0.6):
        if timeout <= 0 or retries < 0 or min_interval < 0:
            raise ValueError("Invalid HTTP client limits")
        self.timeout, self.retries, self.user_agent, self.min_interval = timeout, retries, user_agent, min_interval
        self._last_request = 0.0

    def get_json(self, url: str, params: dict | None = None):
        if params:
            url += ("&" if "?" in url else "?") + urlencode(params, doseq=True)
        last_error = None
        for attempt in range(self.retries + 1):
            delay = self.min_interval - (time.monotonic() - self._last_request)
            if delay > 0: time.sleep(delay)
            req = Request(url, headers={"User-Agent": self.user_agent, "Accept": "application/json,text/plain,*/*"})
            try:
                with urlopen(req, timeout=self.timeout) as response:
                    self._last_request = time.monotonic()
                    body = response.read()
                try:
                    return json.loads(body.decode("utf-8-sig"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise SourceError(f"Non-JSON response from {url}: {exc}") from exc
            except HTTPError as exc:
                last_error = SourceError(f"HTTP {exc.code} from {url}")
                if exc.code not in (429, 500, 502, 503, 504): raise last_error
            except (URLError, TimeoutError, OSError) as exc:
                last_error = SourceError(f"Network error for {url}: {exc}")
            if attempt < self.retries: time.sleep(min(2 ** attempt, 8))
        raise last_error or SourceError("HTTP request failed")
