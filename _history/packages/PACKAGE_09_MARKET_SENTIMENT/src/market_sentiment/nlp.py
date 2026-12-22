"""Auditable financial NLP adapter for OpenAI-compatible chat-completions APIs."""
from __future__ import annotations
import hashlib, json, os, urllib.error, urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone

PROMPT_VERSION = "behzad-financial-nlp-v1"
MAX_TEXT_CHARS = 100_000
MAX_RESPONSE_BYTES = 2_000_000

class FinancialNLPError(RuntimeError):
    pass

@dataclass(frozen=True)
class FinancialNLPConfig:
    base_url: str
    api_key: str
    model: str
    provider: str = "openai_compatible"
    timeout_seconds: int = 30

    @classmethod
    def from_environment(cls):
        return cls(
            base_url=os.environ.get("BEHZAD_STAGE09_LLM_BASE_URL", "").strip(),
            api_key=os.environ.get("BEHZAD_STAGE09_LLM_API_KEY", "").strip(),
            model=os.environ.get("BEHZAD_STAGE09_LLM_MODEL", "").strip(),
            provider=os.environ.get("BEHZAD_STAGE09_LLM_PROVIDER", "openai_compatible").strip(),
        )

    def validate(self):
        if not self.base_url.startswith("https://"):
            raise FinancialNLPError("HTTPS_PROVIDER_URL_REQUIRED")
        if not self.api_key or not self.model or not self.provider:
            raise FinancialNLPError("LLM_PROVIDER_CONFIGURATION_INCOMPLETE")
        if not 1 <= int(self.timeout_seconds) <= 120:
            raise FinancialNLPError("INVALID_PROVIDER_TIMEOUT")

class FinancialNLPProvider:
    def __init__(self, config: FinancialNLPConfig | None = None):
        self.config = config or FinancialNLPConfig.from_environment()

    def analyze(self, text: str, *, data_processing_approved: bool = False) -> dict:
        if data_processing_approved is not True:
            raise FinancialNLPError("DATA_PROCESSING_APPROVAL_REQUIRED")
        if not isinstance(text, str) or not text.strip():
            raise FinancialNLPError("NONEMPTY_FINANCIAL_TEXT_REQUIRED")
        if len(text) > MAX_TEXT_CHARS:
            raise FinancialNLPError("INPUT_TEXT_TOO_LARGE")
        self.config.validate()
        prompt = (
            "Analyze the supplied financial text. Return only a JSON object with keys "
            "summary (string), sentiment (positive|negative|neutral|mixed), confidence "
            "(number 0..1), drivers (array of strings), risks (array of strings), "
            "entities (array of objects with type and text). Do not provide investment advice. "
            "Distinguish reported facts from management opinions and uncertainty."
        )
        payload = {
            "model": self.config.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": text},
            ],
        }
        raw_request = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        request_hash = hashlib.sha256(raw_request).hexdigest()
        req = urllib.request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=raw_request,
            headers={"Authorization": "Bearer " + self.config.api_key,
                     "Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_seconds) as response:
                raw_response = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw_response) > MAX_RESPONSE_BYTES:
                raise FinancialNLPError("PROVIDER_RESPONSE_TOO_LARGE")
            envelope = json.loads(raw_response.decode("utf-8"))
            content = envelope["choices"][0]["message"]["content"]
            result = json.loads(content) if isinstance(content, str) else content
        except FinancialNLPError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise FinancialNLPError("PROVIDER_NETWORK_ERROR") from exc
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise FinancialNLPError("INVALID_PROVIDER_RESPONSE") from exc
        if not isinstance(result, dict):
            raise FinancialNLPError("INVALID_ANALYSIS_OBJECT")
        sentiment = result.get("sentiment")
        confidence = result.get("confidence")
        if sentiment not in {"positive", "negative", "neutral", "mixed"}:
            raise FinancialNLPError("INVALID_SENTIMENT_LABEL")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            raise FinancialNLPError("INVALID_CONFIDENCE")
        if not isinstance(result.get("summary"), str):
            raise FinancialNLPError("MISSING_ANALYSIS_SUMMARY")
        for field in ("drivers", "risks", "entities"):
            if not isinstance(result.get(field), list):
                raise FinancialNLPError("INVALID_" + field.upper())
        response_hash = hashlib.sha256(raw_response).hexdigest()
        return {
            "provider": self.config.provider,
            "model": self.config.model,
            "prompt_version": PROMPT_VERSION,
            "request_hash": request_hash,
            "response_hash": response_hash,
            "sentiment": sentiment,
            "confidence": float(confidence),
            "analysis": result,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "data_processing_approved": True,
            "usage": envelope.get("usage"),
        }
