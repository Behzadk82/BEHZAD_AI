# معماری هدف BEHZAD_AI (شاخه درخت پروژه)

**تاریخ:** 2026-12-30

## ساختار پیشنهادی

```
src/
├── core/
│   ├── orchestrator.py
│   ├── contracts.py
│   ├── registry.py
│   └── permissions.py
├── data/
│   ├── source_registry.py
│   ├── ingestion/
│   ├── normalization/
│   ├── validation/
│   ├── provenance/
│   └── repositories/
├── entity_intelligence/
│   ├── entity_master.py
│   ├── entity_resolution.py
│   ├── labels.py
│   ├── relationships.py
│   └── profiles.py
├── metric_catalog/
│   ├── definitions.py
│   ├── registry.py
│   └── validation.py
├── fundamentals/
│   ├── statements.py
│   ├── forecasts.py
│   └── valuation.py
├── document_intelligence/
│   ├── parsers/
│   ├── extraction.py
│   ├── reconciliation.py
│   └── provenance.py
├── market_intelligence/
│   ├── events.py
│   ├── microstructure/
│   └── alerts.py
├── market_sentiment/
│   ├── text_pipeline.py
│   ├── classifiers.py
│   └── evaluation.py
├── ai_ecosystem/
│   ├── datasets/
│   ├── features/
│   ├── models/
│   ├── experiments/
│   ├── registry/
│   ├── monitoring/
│   └── explainability/
├── risk/
├── portfolio/
├── reporting/
└── api/
```

## ماژول‌های جدید (نیازمند ایجاد در Stage 03+)

- `core/permissions.py` — قوانین دسترسی
- `data/source_registry.py` + `data/ingestion/` + `data/normalization/` + `data/validation/` + `data/provenance/` + `data/repositories/`
- `entity_intelligence/` — کامل (جدید)
- `metric_catalog/` — **ایجاد شد (این Stage)**
- `fundamentals/statements.py` + `forecasts.py` + `valuation.py` — بازآرایی از ماژول فعلی
- `document_intelligence/` — کامل (جدید)
- `market_intelligence/alerts.py` — جدید
- `market_sentiment/text_pipeline.py` + `classifiers.py` + `evaluation.py` — بازآرایی
- `ai_ecosystem/registry/` — رجیستری مدل‌ها
- `reporting/` — بازآرایی
- `api/` — **جدید** (لایه API مشترک)

## ماژول‌های موجود (دست نمی‌خورند)

- `src/indicators/` — ۲۹۱ اندیکاتور موجود (Stage 02 audit)
- `src/technical_analysis/` — TA
- `src/quantitative/` — کمی
- `src/quant_ai_sentiment/` — کمی+احساس
- `src/market_sentiment/` — احساس
- `src/market_intelligence/` — ریزساختار/صنعت/رویداد
- `src/risk/` + `src/portfolio/` + `src/derivatives/` + `src/behavioral_finance/`
- `src/analyst_knowledge/` + `src/reporting/` + `src/backtest/` + `src/backtesting/`
- `src/finance_bundle/` + `src/fundamentals/` + `src/valuation/` + `src/macro/`

## نقشه تطبیق — موجود → هدف

| ماژول هدف | وضعیت فعلی |
|---|---|
| `core/orchestrator.py` | ✅ موجود |
| `core/contracts.py` | ✅ موجود |
| `core/registry.py` | ⚠️ جدید (یا معادل در indicators/registry) |
| `core/permissions.py` | ⚠️ جدید |
| `data/source_registry.py` | ⚠️ جدید |
| `data/ingestion/` | ✅ بخشی در data/service.py |
| `data/normalization/` | ✅ بخشی در core/market_data_contracts.py |
| `data/validation/` | ⚠️ جدید |
| `data/provenance/` | ✅ در scripts/db01/ |
| `data/repositories/` | ✅ در data/repositories.py |
| `entity_intelligence/` | ⚠️ جدید (بخشی در core/instrument_identity) |
| `metric_catalog/` | ✅ **ایجاد شد این Stage** |
| `fundamentals/` | ✅ موجود |
| `document_intelligence/` | ⚠️ جدید (بخشی در core/codal_*) |
| `market_intelligence/` | ✅ موجود |
| `market_sentiment/` | ✅ موجود |
| `ai_ecosystem/` | ✅ موجود |
| `risk/` | ✅ موجود |
| `portfolio/` | ✅ موجود |
| `reporting/` | ✅ موجود |
| `api/` | ⚠️ جدید (بخشی در ai_ecosystem/serving) |
