# BEHZAD_AI — سند مادری پروژه (MASTER SPEC)

**نسخه:** 1.0  
**تاریخ:** 1405/10/07  
**مخزن مرجع:** https://github.com/Behzadk82/BEHZAD_AI  
**جایگاه:** مرجع معماری و حاکمیت پروژه؛ این سند جایگزین فهرست canonical وظایف 1 تا 240 نیست.

> قاعده حفاظت: دقیقاً 240 وظیفه اصلی باید با نام، شماره و ترتیب canonical حفظ شوند. هیچ وظیفه‌ای حذف، ادغام، خلاصه یا جایگزین نمی‌شود. قابلیت‌های تازه فقط با شناسه‌های مستقل 241 به بعد ثبت می‌شوند. تا زمان تطبیق متن اصلی فهرست مادر با crosswalk، هیچ بازنویسی یا بازشماری فهرست مجاز نیست.

## 1. هدف و مرز

سامانه پژوهشی تحلیل بازار سرمایه ایران و رمزارز، شامل داده، اندیکاتور، تحلیل، AI/ML، بک‌تست، معامله مجازی و گزارش‌دهی است.

مرزهای قطعی:
- هیچ سفارش مالی واقعی ارسال نمی‌شود؛ هر مسیر ارسال سفارش واقعی ممنوع است.
- خروجی‌ها سیگنال پژوهشی‌اند، نه توصیه سرمایه‌گذاری.
- داده ساختگی جایگزین داده واقعی نیست. DOM، Footprint و Bid/Ask بدون فید معتبر واقعی محاسبه نمی‌شوند.
- موفقیت فقط با خروجی و شواهد واقعی اعلام می‌شود؛ آزمون اجرا‌نشده با وضعیت NOT_RUN/NOT_TESTED ثبت می‌شود.
- محیط‌ها سه پروفایل مستقل دارند: Termux، Linux CPU و محیط سنگین/GPU؛ وابستگی‌ها باید با معماری ARM64 و Termux سنجیده شوند.

## 2. قوانین اجرایی

1. یک SQLite عملیاتی، یک Database Gateway در `src/core/database.py` و یک Orchestrator.
2. پایگاه داده موجود حفظ می‌شود. فقط migration افزایشی شماره‌دار، پس از backup قابل‌بازیابی، dry-run، بررسی diff و مجوز اجرا می‌شود.
3. پروژه موازی یا ماژول هم‌نقش ساخته نمی‌شود؛ معادل موجود توسعه می‌یابد.
4. شناسه یکتا حفظ می‌شود؛ تکرار مفهومی بی‌ردپا حذف نمی‌شود و به موارد مرتبط پیوند می‌خورد.
5. هر تغییر: backup، آزمون روی نسخه آزمایشی، diff، commit، ثبت در GitHub و ادغام پس از تأیید.
6. کد یکپارچه و قابل نگهداری؛ اسکریپت‌های پراکنده جدید، `scripts/batch*` و `code1xx` برای توسعه جدید ممنوع.
7. هر ماژول باید تست واحد، تست یکپارچه، مستندات و اتصال به هسته داشته باشد.
8. عامل کدنویسی فقط در محیط ایزوله؛ عملیات حذف یا shell خطرناک نیازمند تأیید است.
9. مدل‌های بدون امتناع/abliterated در مسیر تصمیم‌ساز تحلیل مالی استفاده نمی‌شوند؛ اصل abstain و گزارش عدم‌قطعیت الزامی است.
10. معماری محصولات مرجع اخذ می‌شود، نه وابستگی‌های سنگین آن‌ها؛ Qlib، MLflow، Dune و Nansen الگو هستند، نه الزام نصب.

## 3. تصمیمات معماری ثبت‌شونده

- D-001: مرحله 13 برای رمزارز در انتهای برنامه و در دو ZIP در نظر گرفته شده است؛ این تصمیم با سوابقی که Stage 13 را مدیریت ریسک رزروشده می‌دانند تعارض دارد و تا تصویب تصمیم نهایی، هیچ نگاشت مرحله‌ای یا وضعیت موجود به‌صورت خودکار تغییر نمی‌کند.
- D-002: تعداد بسته‌های اجرایی 23 است (22 بسته اعلامی در نقشه به‌علاوه اصلاح جمع جدول)؛ شمارش واقعی فایل‌های ZIP و payload باید جداگانه گزارش شود.
- D-003: شماره‌های 1 تا 240 ثابت‌اند؛ قابلیت‌های جدید از 241 به بعد.
- D-004: تنها فایل نگهدار تنظیمات `src/core/config.py` است؛ فایل ریشه‌ای config در صورت وجود فقط پس از بررسی ارجاع‌ها و برنامه مهاجرت تعیین تکلیف می‌شود.
- D-005: نام پکیج `__init__.py` است، نه `init.py`.
- D-006: ابتدا وظایف 195 تا 204 (بازرسی موجودی)، سپس اجرای مراحل طبق ترتیب مصوب.
- D-007: PACKAGE_* و فایل‌های loose با manifest و provenance در `archive/` بایگانی می‌شوند؛ حذف بی‌ردپا ممنوع.
- D-008: DOM/Footprint/Bid-Ask فقط با فید واقعی مجاز است.
- D-009: «DB دست‌نخورده» یعنی فقط migration افزایشی با backup قابل‌بازیابی و کنترل rollback.

## 4. معماری هدف — Modular Monolith

```text
BEHZAD_AI/
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
├── database/
│   ├── schema/                 # migrations 0001..N; immutable after apply
│   └── backups/                # خارج از Git
├── src/
│   ├── core/                   # config, database gateway, orchestrator,
│   │                           # contracts, registry, permissions, profiles
│   ├── data/                   # source registry, ingestion, normalization,
│   │                           # validation, provenance, repositories
│   ├── entity_intelligence/    # entity master, resolution, labels,
│   │                           # relationships, profiles (241–243)
│   ├── metric_catalog/         # definitions, registry, validation (247)
│   ├── indicators/
│   ├── technical_analysis/
│   ├── fundamentals/
│   ├── valuation/
│   ├── macro/
│   ├── quantitative/
│   ├── ai_ecosystem/           # datasets, features, models, experiments,
│   │                           # registry, monitoring, explainability
│   ├── market_sentiment/
│   ├── market_intelligence/    # microstructure, industry, events
│   ├── document_intelligence/  # parsers, extraction, reconciliation, provenance
│   ├── crypto/                 # stage 13, final program stage
│   ├── risk/
│   ├── portfolio/
│   ├── derivatives/
│   ├── behavioral_finance/
│   ├── backtesting/
│   ├── analyst_knowledge/
│   ├── reporting/
│   ├── paper_trading/
│   ├── strategy/
│   ├── observability/
│   ├── security/
│   └── api/                    # stable API contract; dashboard/CLI/AI gateway
├── tests/
├── docs/
├── PROJECT_CONTROL/
├── archive/
└── tools/
```

اصل ارتباط: همه ماژول‌ها فقط از Database Gateway به SQLite و از قراردادهای مشترک به یکدیگر متصل می‌شوند. درخت بالا target architecture است؛ نبودن هر پوشه در درخت فعلی به‌عنوان gap ثبت می‌شود، نه اینکه پوشه خالی یا ماژول موازی بدون بررسی ساخته شود.

## 5. نقشه 19 مرحله

| مرحله | حوزه | ماژول هدف | وظایف مرتبط | معیار پذیرش اصلی |
|---|---|---|---|---|
| 01 | زیرساخت داده و کیفیت | `src/data` و `src/core` | 21–45، 213–218 | raw+hash، زمان‌های جدا، پوشش نماد، نرخ رد |
| 02 | موتور اندیکاتورها (~200، 10 دسته) | `src/indicators` | 46–70 و 241+ | فرمول، ورودی، دوره، warm-up، واحد، نسخه و تست عددی |
| 03 | تکنیکال و رفتار قیمت | `src/technical_analysis` | 66، 160 و 241+ | دلیل/شواهد و تعارض سیگنال |
| 04 | بنیادی | `src/fundamentals` | 71–80 | ردیابی نسبت تا قلم صورت مالی، اصلاحیه و نسخه |
| 05 | ارزش‌گذاری | `src/valuation` | 76 و 241+ | DCF/نسبی/NAV/SOTP، مفروضات و حساسیت |
| 06 | اقتصاد کلان | `src/macro` | 241+ | منبع، تاریخ و واحد متغیر |
| 07 | کمی و آماری | `src/quantitative` | 89، 91 و 241+ | ثبت هر اجرای مدل |
| 08 | AI/ML | `src/ai_ecosystem` | 81–100 | fingerprint، split زمانی، leakage، baseline، model card، drift، rollback و abstain |
| 09 | احساسات | `src/market_sentiment` | 241+ | تفکیک منبع/نمونه، bot/bias و NLP فارسی مستند |
| 10 | ریزساختار | `src/market_intelligence/microstructure` | 241+ | فقط داده واقعی دفتر سفارش؛ در غیر این صورت AWAITING_SOURCE |
| 11 | صنعت | `src/market_intelligence/industry` | 79 و 241+ | پیوندهای صنعت/شرکت با منبع |
| 12 | رویدادمحور | `src/market_intelligence/events` | 222–224 و 241+ | زمان‌بندی و event study قابل بازتولید |
| 13 | رمزارز | `src/crypto` | 241+ | داده صرافی/آن‌چین، Metric Catalog و ریسک ویژه |
| RISK-GEN | ریسک عمومی | `src/risk` | 118–124 | VaR/ES/Stress/Scenario و هشدار |
| 14 | پرتفوی | `src/portfolio` | 126–131 و 241+ | مجازی فقط |
| 15 | مشتقات | `src/derivatives` | 241+ | داده و مدل قابل ردیابی |
| 16 | مالی رفتاری | `src/behavioral_finance` | 241+ | متن مرجع کامل و معیار پذیرش |
| 17 | بک‌تست | `src/backtesting` | 101–117 | look-ahead، survivorship، overfit، هزینه و لغزش |
| 18 | دانش تحلیلگر | `src/analyst_knowledge` | 241+ | کنترل کامل بودن و صلاحیت؛ نه موتور محاسباتی |
| 19 | گزارش‌دهی | `src/reporting` | 5، 116، 131، 177–186، 225–228 | فارسی RTL، CSV/Excel/PDF و provenance |

مهندسی عمومی: API (134–141)، داشبورد (142–154)، تست (155–168)، عملیات (169–176)، مستندات (177–186)، انتشار (187–194)، تکمیلی (195–240).

## 6. نگاشت وظایف 1 تا 240

- 1–10: کنترل پروژه → `PROJECT_CONTROL/` و `docs/`
- 11–20: معماری → `src/core/`
- 21–30: پایگاه داده → `database/` و `src/core/`
- 31–45: موتور داده → مرحله 01
- 46–70: اندیکاتورها → مرحله 02
- 71–80: بنیادی/ارزش‌گذاری/مقایسه → مراحل 04، 05 و 11
- 81–100: AI → مرحله 08
- 101–105: استراتژی → `src/strategy/`
- 106–117: بک‌تست → مرحله 17
- 118–124: ریسک → RISK-GEN
- 125–133: معاملات آزمایشی → `src/paper_trading/` و مرحله 14
- 134–141: API → `src/api/`
- 142–154: داشبورد → API و UI
- 155–168: تست و کیفیت → `tests/`
- 169–176: عملیات → `src/observability/`
- 177–186: مستندات → `docs/`
- 187–194: انتشار → `tools/release/`
- 195–240: بازرسی، کیفیت داده، تقویم، خروجی، امنیت و ممیزی؛ وظایف 195–204 ابتدا اجرا می‌شوند.

نام و متن canonical هر 240 وظیفه باید از مرجع GitHub حفظ شود؛ این نگاشت دامنه‌ای جایگزین آن متن نیست.

## 7. شناسه‌های 241 به بعد

| شناسه | عنوان |
|---|---|
| 241 | Entity Master |
| 242 | Entity Resolution + تاریخچه نام |
| 243 | Data Lineage |
| 244 | Source Registry / Adapter |
| 245 | ذخیره پاسخ خام + hash |
| 246 | تفکیک زمان مشاهده/انتشار/دریافت |
| 247 | Metric Catalog نسخه‌دار |
| 248 | Data Catalog + Query Registry |
| 249 | Forecast Assumption Registry |
| 250 | Dataset / Feature Registry (fingerprint) |
| 251 | Experiment Registry |
| 252 | Model Registry + Model Card |
| 253 | Drift + rollback |
| 254 | Explainability + abstain |
| 255 | Alert Engine |
| 256 | Data Quality Dashboard |
| 257 | API Contract |
| 258 | Resource Profiles |
| 259–299 | قابلیت‌های رمزارز مرحله 13؛ دریافت و کنترل داده، بازارها، نمادها، قیمت/حجم، ساختار دارایی و ریسک ویژه |
| 300+ | شکاف‌های باقیمانده مراحل 02،03،05،06،07،09،10،11،12،14،15،16،18 با شناسه، ورودی/خروجی، وابستگی، منبع، محل پیاده‌سازی و آزمون پذیرش |

## 8. Gap Register

- G01: `src/crypto` ناموجود → مرحله 13.
- G02: `entity_intelligence`، `metric_catalog` و `document_intelligence` ناموجود → 241–248.
- G03: `src/api` و داشبورد یکپارچه مطابق target tree نیازمند تعیین تکلیف → 134–154 و 257.
- G04: `src/backtest` و `src/backtesting` هم‌زمان موجودند → بررسی نقش و ادغام کنترل‌شده؛ حذف قبل از تحلیل ممنوع.
- G05: نسخه‌های متعدد PACKAGE_08 و PACKAGE_12/13 → بایگانی با manifest.
- G06: تعارض احتمالی schema 0034 → بررسی schema و schema_pending پیش از هر اصلاح.
- G07: احتمال DB دوم مانند central_database.sqlite3 در بکاپ‌ها → فقط با ممیزی read-only؛ هیچ ادغام خودکار.
- G08: DB/WAL/SHM/PKL و backupها → از Git خارج؛ داده عملیاتی نباید در ZIP کد باشد.
- G09: ریشه شلوغ با ZIP و INSTALL_*.py و فایل‌های مرحله‌ای → archive پس از ثبت manifest.
- G10: نسخه‌های استخراج‌شده کامل پروژه → بررسی hash و provenance؛ حذف بدون تأیید ممنوع.
- G11: .pre_*، .bak، .local-backup، __pycache__ و .pytest_cache → پاکسازی فقط پس از بایگانی/تأیید و بررسی اثر.
- G12: اسکریپت‌های پراکنده batch/code → ادغام یا بایگانی با حفظ شواهد.
- G13: config.py دوگانه و init.py → تنها src/core/config.py و __init__.py پس از بررسی importها.
- G14: مدل‌های pkl بدون Model Card → 252.
- G15: متن مرجع مرحله 16 و بند 8 بخش 3 ناقص است؛ تکمیل از منبع معتبر لازم است.
- G16: PROJECT_CONTROL باید با 240+ و شناسه‌های جدید و وضعیت واقعی هماهنگ شود.

## 9. موج‌های اجرا

0. بازرسی فقط‌خواندنی ALL_SOURCE: توابع/کلاس ناقص، import شکسته، ماژول تکراری و وضعیت تست‌ها؛ ابتدا وظایف 195–204.
1. ثبت سند مادر، DECISIONS و تطبیق MASTER_TASK_LIST (240 اصلی + شناسه‌های جدید) و target tree؛ بدون حذف.
2. پاکسازی/بایگانی G04–G13 با backup و گزارش.
3. هسته: contracts/registry/permissions، Entity Master، Lineage، Source Registry و Metric Catalog (241–248).
4. تکمیل مراحل 01 تا 12 به ترتیب و با تست/مستند/evidence.
5. RISK-GEN، مراحل 14–17 و پرتفوی مجازی.
6. چرخه کامل AI/ML (250–254)، سپس مراحل 18 و 19.
7. API Contract، داشبورد، Alert و Data Quality (134–154، 255–257).
8. مرحله 13 رمزارز (دو ZIP) در انتهای برنامه.
9. آزمون طولانی، امنیت، ممیزی نهایی و انتشار.

هر موج خروجی پذیرش، PASS/FAIL و evidence مستقل دارد.

## 10. معیار پذیرش هر بسته

بسته زمانی پذیرفته می‌شود که شناسه‌ها و مرجع استخراج شده باشند؛ تکرارها ردپا داشته باشند؛ فایل‌ها کامل باشند؛ اتصال به هسته اثبات شود؛ تست واحد و یکپارچه PASS شوند؛ خطاها رفع شوند؛ Termux بررسی شود؛ مستندات و ZIP تولید شوند؛ و وضعیت در کنترل پروژه ثبت شود.

معیارهای ویژه:
- Entity Profile: شناسه پایدار، دو منبع یا یک منبع رسمی، تاریخچه، provenance هر فیلد و حل تعارض.
- Forecast: مفروضات، جدایی داده رسمی/برآورد، سناریو و خطا.
- Alerts: قانون نسخه‌دار، dedup و تاریخچه تحویل.

## 11. ورودی‌های باز

- O1: فایل ALL_SOURCE برای موج 0.
- O2: متن کامل مرحله 16 و بند 8 بخش 3.
- O3: تعریف «منبع رسمی» برای Entity Profile.
- O4: منبع داده بازار/کدال و منبع رمزارز (صرافی/آن‌چین) برای مرحله 13.
- O5: اتصال GitHub به محیط خواندن/نوشتن؛ دسترسی مخزن در این نشست از اتصال GitHub بررسی شده است، اما Termux/SQLite گوشی در دسترس مستقیم نیست.
- O6: تأیید D-002 (23 بسته) و D-007 (بایگانی به جای حذف).

---

## یادداشت تطبیق با مخزن

این سند بر اساس متن ارائه‌شده توسط مالک پروژه ثبت شده است. وضعیت واقعی فایل‌ها، شاخه‌ها، CI و شکاف‌های درخت در `docs/REPOSITORY_TREE_AUDIT_2026-12-28.md` ثبت می‌شود. تا دریافت و خواندن کامل ALL_SOURCE، این سند به‌تنهایی گواهی ممیزی کامل کد یا پذیرش عملیاتی نیست.
