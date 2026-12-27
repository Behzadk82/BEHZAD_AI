from datetime import datetime, timezone

REPORT_TYPES = {
    "19.1.1": "گزارش روزانه بازار",
    "19.1.2": "گزارش هفتگی بازار",
    "19.1.3": "گزارش ماهانه بازار",
    "19.1.4": "گزارش فصلی بازار",
    "19.1.5": "گزارش سالانه بازار",
    "19.2.1": "گزارش بنیادی شرکت‌ها",
    "19.2.2": "گزارش تکنیکال نمادها",
    "19.2.3": "گزارش صنایع",
    "19.2.4": "گزارش اقتصاد کلان",
    "19.2.5": "گزارش ارزش‌گذاری",
    "19.2.6": "گزارش ریسک",
    "19.2.7": "گزارش عملکرد مدل‌های AI"
}

def build_report(report_type, title, sections, sources=None, metadata=None):
    if report_type not in REPORT_TYPES:
        raise ValueError("Unsupported report_type")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title required")
    if not isinstance(sections, dict):
        raise TypeError("sections must be dict")
    if sources is not None and not isinstance(sources, list):
        raise TypeError("sources must be list")
    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("metadata must be dict")
    return {
        "reference_id": report_type,
        "report_type": REPORT_TYPES[report_type],
        "title": title.strip(),
        "sections": sections,
        "sources": sources or [],
        "metadata": metadata or {},
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "missing_data_policy": "Missing values remain null; no fabricated data.",
        "verification_status": "NOT_INDEPENDENTLY_VERIFIED"
    }

def validate_report(report):
    if not isinstance(report, dict):
        raise TypeError("report must be dict")
    required = ("reference_id", "report_type", "title", "sections", "sources", "metadata")
    missing = [x for x in required if x not in report]
    if missing:
        raise ValueError(f"Missing fields: {missing}")
    reference_id = report["reference_id"]
    if not isinstance(reference_id, str) or reference_id not in REPORT_TYPES:
        raise ValueError("Unknown report reference")
    if not isinstance(report["title"], str) or not report["title"].strip():
        raise ValueError("report title is required")
    if not isinstance(report["sections"], dict):
        raise TypeError("sections must be dict")
    if not isinstance(report["sources"], list):
        raise TypeError("sources must be list")
    if not isinstance(report["metadata"], dict):
        raise TypeError("metadata must be dict")
    if report["report_type"] != REPORT_TYPES[report["reference_id"]]:
        raise ValueError("report_type does not match report reference")
    return {"valid": True, "section_count": len(report["sections"])}
