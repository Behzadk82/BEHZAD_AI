import math
KNOWLEDGE_ITEMS = {
    "18.1": [
        "شناخت ساختار بازارهای مالی", "شناخت انواع دارایی‌های مالی",
        "شناخت بورس و فرابورس", "شناخت سازوکار معاملات",
        "شناخت قوانین بازار سرمایه", "شناخت انواع سفارش‌ها",
        "شناخت تابلوخوانی"
    ],
    "18.2": [
        "شناخت تحلیل تکنیکال", "شناخت تحلیل بنیادی",
        "شناخت تحلیل اقتصاد کلان", "شناخت تحلیل آماری",
        "شناخت ارزش‌گذاری", "شناخت مدیریت ریسک",
        "شناخت مدیریت پرتفوی"
    ],
    "18.3": [
        "شناخت روان‌شناسی بازار", "شناخت حسابداری مالی",
        "شناخت اقتصاد صنعتی", "شناخت بازارهای جهانی",
        "شناخت ابزارهای مشتقه", "شناخت روش‌های هوش مصنوعی"
    ]
}

def knowledge_catalog():
    return {
        "stage": 18,
        "sections": {k: list(v) for k, v in KNOWLEDGE_ITEMS.items()},
        "competency_count": sum(len(v) for v in KNOWLEDGE_ITEMS.values()),
        "status": "NOT_ASSESSED"
    }

def assess_knowledge(evidence):
    if not isinstance(evidence, dict):
        raise TypeError("evidence must be dict")
    result = {}
    for section, items in KNOWLEDGE_ITEMS.items():
        result[section] = {}
        for item in items:
            value = evidence.get(item)
            if value is None:
                result[section][item] = {"status": "UNASSESSED", "score": None}
            else:
                if isinstance(value, bool):
                    raise ValueError(f"Invalid score: {item}")
                try:
                    score = float(value)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError(f"Invalid score: {item}") from exc
                if not math.isfinite(score) or not 0 <= score <= 1:
                    raise ValueError(f"Invalid score: {item}")
                result[section][item] = {"status": "ASSESSED", "score": score}
    return result


def assess_competency_evidence(evidence):
    """Assess the 20 catalogued knowledge items only from traceable evidence.

    Each supplied item may contain score, evidence, source, assessed_at, and
    confidence. Missing evidence remains unassessed; no score is inferred.
    """
    if not isinstance(evidence, dict):
        raise TypeError("evidence must be dict")
    output = {}
    for section, items in KNOWLEDGE_ITEMS.items():
        output[section] = {}
        for item in items:
            raw = evidence.get(item)
            if raw is None:
                output[section][item] = {
                    "status": "UNASSESSED", "score": None, "evidence": None,
                    "source": None, "assessed_at": None, "confidence": None,
                }
                continue
            if not isinstance(raw, dict):
                raise TypeError(f"{item} requires an evidence object")
            score = raw.get("score")
            detail = raw.get("evidence")
            source = raw.get("source")
            assessed_at = raw.get("assessed_at")
            confidence = raw.get("confidence")
            missing_text = any(
                not isinstance(value, str) or not value.strip()
                for value in (detail, source, assessed_at)
            )
            if score is None or missing_text:
                output[section][item] = {
                    "status": "INSUFFICIENT_EVIDENCE", "score": None,
                    "evidence": detail, "source": source,
                    "assessed_at": assessed_at, "confidence": confidence,
                }
                continue
            if isinstance(score, bool):
                raise ValueError(f"Invalid score: {item}")
            try:
                score = float(score)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"Invalid score: {item}") from exc
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError(f"Invalid score: {item}")
            if confidence is not None:
                if isinstance(confidence, bool):
                    raise ValueError(f"Invalid confidence: {item}")
                try:
                    confidence = float(confidence)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError(f"Invalid confidence: {item}") from exc
                if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                    raise ValueError(f"Invalid confidence: {item}")
            output[section][item] = {
                "status": "EVIDENCE_ASSESSED", "score": score,
                "evidence": detail, "source": source,
                "assessed_at": str(assessed_at), "confidence": confidence,
            }
    counts = [v for group in output.values() for v in group.values()]
    return {
        "stage": 18, "competency_count": len(counts), "items": output,
        "assessed_count": sum(x["status"] == "EVIDENCE_ASSESSED" for x in counts),
        "unassessed_count": sum(x["status"] != "EVIDENCE_ASSESSED" for x in counts),
        "status": "EVIDENCE_BASED",
    }
