"""Declarative catalog for research data sources; no source is auto-approved."""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit
import math


class SourceCatalogError(ValueError):
    pass


@dataclass(frozen=True)
class SourceDefinition:
    source_id: str
    display_name: str
    official_status: str
    policy_status: str
    supported_domains: tuple[str, ...]
    base_urls: tuple[str, ...]
    declared_timezone: str | None
    freshness_sla_hours: float | None
    max_requests_per_cycle: int
    min_interval_seconds: float
    max_response_bytes: int
    max_records_per_cycle: int

    def as_dict(self):
        return {
            "source_id": self.source_id,
            "display_name": self.display_name,
            "official_status": self.official_status,
            "policy_status": self.policy_status,
            "supported_domains": list(self.supported_domains),
            "base_urls": list(self.base_urls),
            "declared_timezone": self.declared_timezone,
            "freshness_sla_hours": self.freshness_sla_hours,
            "max_requests_per_cycle": self.max_requests_per_cycle,
            "min_interval_seconds": self.min_interval_seconds,
            "max_response_bytes": self.max_response_bytes,
            "max_records_per_cycle": self.max_records_per_cycle,
        }


def validate_source_definition(definition):
    if isinstance(definition, SourceDefinition):
        values = definition.as_dict()
    elif isinstance(definition, dict):
        values = dict(definition)
    else:
        raise SourceCatalogError("source definition must be a mapping or SourceDefinition")
    for key in ("source_id", "display_name"):
        if not isinstance(values.get(key), str) or not values[key].strip():
            raise SourceCatalogError(f"{key} is required")
    if values.get("official_status") not in {"official", "unofficial", "unknown"}:
        raise SourceCatalogError("official_status must be official, unofficial or unknown")
    if values.get("policy_status") not in {"awaiting_review", "approved", "blocked"}:
        raise SourceCatalogError("policy_status must be awaiting_review, approved or blocked")
    domains = values.get("supported_domains")
    if not isinstance(domains, (list, tuple)) or not domains or any(
        not isinstance(item, str) or not item.strip() for item in domains
    ):
        raise SourceCatalogError("supported_domains must be a non-empty list of strings")
    urls = values.get("base_urls")
    if not isinstance(urls, (list, tuple)) or not urls:
        raise SourceCatalogError("base_urls must be a non-empty list")
    for url in urls:
        parsed = urlsplit(str(url))
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise SourceCatalogError("base_urls must be clean absolute HTTPS URLs")
    for key, minimum in (
        ("max_requests_per_cycle", 1),
        ("max_response_bytes", 1),
        ("max_records_per_cycle", 1),
    ):
        value = values.get(key)
        if (
            isinstance(value, bool) or not isinstance(value, int) or value < minimum
            or (key == "max_response_bytes" and value > 64 * 1024 * 1024)
        ):
            raise SourceCatalogError(f"{key} must be a positive integer within the supported safety limit")
    interval = values.get("min_interval_seconds")
    if isinstance(interval, bool) or not isinstance(interval, (int, float)) or not math.isfinite(float(interval)) or interval < 0:
        raise SourceCatalogError("min_interval_seconds must be non-negative")
    sla = values.get("freshness_sla_hours")
    if sla is not None and (
        isinstance(sla, bool) or not isinstance(sla, (int, float))
        or not math.isfinite(float(sla)) or sla <= 0
    ):
        raise SourceCatalogError("freshness_sla_hours must be positive or null")
    return values


def default_source_catalog():
    """Conservative source declarations; none are approved by default."""
    definitions = [
        SourceDefinition(
            source_id="tsetmc_cdn_unofficial",
            display_name="TSETMC CDN",
            official_status="unofficial",
            policy_status="awaiting_review",
            supported_domains=("instrument_reference", "market_quote", "daily_history", "client_type", "shareholders"),
            base_urls=("https://cdn.tsetmc.com",),
            declared_timezone="Asia/Tehran",
            freshness_sla_hours=24.0,
            max_requests_per_cycle=60,
            min_interval_seconds=0.6,
            max_response_bytes=16 * 1024 * 1024,
            max_records_per_cycle=100000,
        ),
        SourceDefinition(
            source_id="codal_search_unofficial",
            display_name="Codal search",
            official_status="unofficial",
            policy_status="awaiting_review",
            supported_domains=("regulatory_disclosure", "financial_statements", "company_reports"),
            base_urls=("https://search.codal.ir", "https://www.codal.ir"),
            declared_timezone="Asia/Tehran",
            freshness_sla_hours=72.0,
            max_requests_per_cycle=40,
            min_interval_seconds=1.0,
            max_response_bytes=20 * 1024 * 1024,
            max_records_per_cycle=50000,
        ),
    ]
    return {item.source_id: item for item in definitions}


__all__ = ["SourceCatalogError", "SourceDefinition", "validate_source_definition", "default_source_catalog"]
