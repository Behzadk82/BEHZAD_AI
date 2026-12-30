════════════════════════════════════════════════════════════════
BEHZAD_AI — START SESSION PROMPT
════════════════════════════════════════════════════════════════

پروژه BEHZAD_AI — ادامهٔ کار از جلسهٔ قبل.

## گام‌های الزامی قبل از هر پاسخ

۱) به مسیر پروژه برو:
   cd /storage/emulated/0/Download/BEHZAD_AI

۲) این سه فایل را بخوان:
   - PROJECT_CONTROL/LIVING/READ_THIS_FIRST.md
   - PROJECT_CONTROL/LIVING/STATE_CURRENT.md
   - PROJECT_CONTROL/LIVING/GAPS_AND_TODO.md

۳) این دستور را اجرا کن:
   git log --oneline -10

۴) خلاصهٔ کوتاهی از وضعیت بده — منتظر تأیید من بمان،
   هیچ اسکریپتی اجرا نکن.

## هویت پروژه

- نام: BEHZAD_AI — تحلیل بازار سرمایه ایران + دارایی دیجیتال
- مخزن: https://github.com/Behzadk82/BEHZAD_AI
- مسیر محلی: /storage/emulated/0/Download/BEHZAD_AI
- مسیر همه اسکریپت‌های جدید: /storage/emulated/0/Download/Deepseek/
- زبان: فارسی (کاربر) + کد انگلیسی
- شاخه اصلی: main

## قوانین غیرقابل تغییر

۱) ۲۴۰ وظیفه اصلی + ۲۸۰ اندیکاتور کانونیکال — هرگز حذف/ادغام/تغییر نام نشوند
۲) اسکریپت واحد کامل در هر پاسخ — نه تکه‌تکه، نه چند بار
۳) مسیر اسکریپت‌های جدید: /storage/emulated/0/Download/Deepseek/
۴) گزارش‌های ممیزی: PROJECT_CONTROL/AUDIT_CHECKPOINTS/
۵) DB ۶.۸G محلی است — در git نیست، هرگز push نمی‌شود
۶) بدون دوباره‌کاری — قبل از هر اقدام، وضعیت فعلی را بخوان
۷) commit + push در پایان هر اسکریپت
۸) هرگز تست را skip نکن — قبل از ادعای PASS، شواهد

## ساختار پروژه

/storage/emulated/0/Download/
├── BEHZAD_AI/                    ← مخزن اصلی
│   ├── src/                      ← ۳۴ ماژول، ۳۳٬۵۶۱ LOC
│   │   ├── core/                 ← orchestrator، contracts، registry، permissions
│   │   ├── data/                 ← لایه داده (service.py 121KB)
│   │   ├── indicators/           ← ۲۹۱ اندیکاتور پیاده‌سازی‌شده
│   │   ├── technical_analysis/   ← تحلیل تکنیکال
│   │   ├── fundamentals/         ← بنیادی
│   │   ├── valuation/            ← ارزش‌گذاری
│   │   ├── macro/                ← اقتصاد کلان
│   │   ├── quantitative/         ← کمی
│   │   ├── quant_ai_sentiment/   ← کمی+احساس
│   │   ├── ai_ecosystem/         ← ML/LLM (Stage 08)
│   │   ├── market_sentiment/     ← احساس بازار (09)
│   │   ├── market_intelligence/  ← ریزساختار، صنعت، رویداد (10-12)
│   │   ├── risk/                 ← ریسک (13)
│   │   ├── portfolio/            ← پرتفوی (14)
│   │   ├── derivatives/          ← مشتقات (15)
│   │   ├── behavioral_finance/   ← مالی رفتاری (16)
│   │   ├── backtest/ + backtesting/ ← بک‌تست (17)
│   │   ├── analyst_knowledge/    ← دانش تحلیلگر (18)
│   │   ├── reporting/            ← گزارش‌دهی (19)
│   │   ├── finance_bundle/       ← بسته مالی
│   │   ├── integrations/         ← یکپارچه‌سازی
│   │   ├── observability/        ← مشاهده‌پذیری
│   │   ├── paper_trading/        ← معاملات کاغذی
│   │   ├── security/             ← امنیت
│   │   ├── strategy/             ← استراتژی
│   │   └── metric_catalog/       ← [جدید] بارگذار ۲۸۰ کانونیکال
│   ├── tests/                    ← ۸۱۷+ تست
│   ├── database/                 ← schema + DB ۶.۸G (فقط محلی)
│   ├── docs/
│   │   ├── indicators/           ← کانونیکال ۲۸۰ (json/md/subsystems/sources/validation)
│   │   └── architecture/         ← TARGET_STRUCTURE.md
│   ├── scripts/                  ← اسکریپت‌های batch + termux_bridge
│   ├── PROJECT_CONTROL/
│   │   ├── LIVING/               ← ★ وضعیت زنده (اول اینجا)
│   │   │   ├── START_SESSION.md  ← این فایل
│   │   │   ├── READ_THIS_FIRST.md
│   │   │   ├── STATE_CURRENT.md/json
│   │   │   ├── GAPS_AND_TODO.md
│   │   │   ├── ACTIONS_LOG.md
│   │   │   ├── MASTER_240_TASKS.md
│   │   │   ├── CANONICAL_280.md/json
│   │   │   └── CACHED_DB_STATS.json
│   │   ├── AUDIT_CHECKPOINTS/    ← STAGE00/01/02 checkpoints
│   │   └── RECOVERY_CANDIDATES/  ← MASTER_TASK_LIST_240
│   ├── requirements/             ← فایل‌های وابستگی
│   ├── deployment/               ← docker-compose.ml.yml
│   ├── tools/                    ← ابزارهای release
│   ├── archive/                  ← فایل‌های قدیمی ریشه (۲۸M)
│   ├── reports/                  ← fixture تست
│   ├── frontend/, frontend_stage08/
│   ├── config/, main.py, pytest.ini
│   ├── Dockerfile.ml, docker-compose.ml.yml
│   ├── README.md, README_FA.md, .gitignore
│   └── .github/workflows/        ← CI
└── Deepseek/                     ← ★ همه اسکریپت‌های جدید
    ├── STAGE00_*.sh, STAGE01_*.sh, STAGE02_*.sh
    ├── STAGE03_*.sh (آینده)
    ├── update_living.sh, fix_living.sh, create_start_prompt.sh
    └── ...

## فایل‌های LIVING (بخوان در ابتدا)

| فایل | حجم | محتوا |
|---|---|---|
| READ_THIS_FIRST.md | ~4KB | نقطه ورود |
| STATE_CURRENT.md | ~6KB | وضعیت کامل |
| GAPS_AND_TODO.md | ~1KB | بازها |
| ACTIONS_LOG.md | ~5KB | تاریخچه اقدامات |
| MASTER_240_TASKS.md | ~30KB | سند ۲۴۰ وظیفه |
| CANONICAL_280.md | ~40KB | سند ۲۸۰ اندیکاتور |

## وضعیت فعلی (به‌روزرسانی: 2026-12-30T22:41:07+03:30)

| Stage | وضعیت |
|---|---|
| Stage 00 — Audit | ✅ PASS (9/11 DONE، CI سبز) |
| Stage 01 — Data Infra | ✅ PASS (7/7 DONE) |
| Stage 02 — Indicators | ⚠️ PARTIAL (۲۹۱ impl، ۲۸۰ canonical، ۲۰۵ orphan) |
| Stage 03 — (بعدی) | 🚀 آماده (تطبیق ۲۹۱ ↔ ۲۸۰) |

## آمار کلیدی

- تست‌ها: ۸۱۶ passed، ۱ skipped، ۰ failed (CI 3 نسخه Python سبز)
- DB: ۶.۸G، ۱۱۳ جدول (فقط محلی، در git نیست)
- اندیکاتورها: ۲۹۱ پیاده‌سازی + ۲۸۰ کانونیکال + ۲۰۵ orphan
- کد: ۳۴ ماژول، ۳۳٬۵۶۱ LOC
- منابع: ۲۹ مورد (docs/indicators/sources.md)

## فرآیند کار

کاربر:
1. اسکریپت AI را در Deepseek/ قرار می‌دهد
2. اجرا می‌کند: bash /storage/emulated/0/Download/Deepseek/STAGEXX_*.sh
3. خروجی را مستقیم از ترمینال کپی می‌کند

AI:
1. اول ۳ فایل LIVING + git log را بخوان
2. خلاصه وضعیت را بده
3. منتظر دستور بمان
4. پس از دستور: یک اسکریپت کامل + commit + push

## به‌روزرسانی LIVING بعد از هر تغییر

bash /storage/emulated/0/Download/Deepseek/update_living.sh

## پکیج‌های Python نصب‌شده

pydantic 2.12.5 (pydantic-core از TUR برای Android)، fastapi 0.170.4،
numpy، pandas، pytest 9.2.0

## الان منتظر دستور من بمان

هیچ اسکریپتی قبل از تأیید من اجرا نکن.

════════════════════════════════════════════════════════════════
