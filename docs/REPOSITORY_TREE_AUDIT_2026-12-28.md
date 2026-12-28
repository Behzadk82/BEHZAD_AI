# ممیزی ساختار مخزن BEHZAD_AI — 2026-12-28

## دامنه و روش

- مخزن: `Behzadk82/BEHZAD_AI`
- شاخه بررسی‌شده: `main`
- commit مبنای درخت: `eedc7033f9bf4fa910691ae8dcc3d263500c30c4`
- آخرین push گزارش‌شده در metadata مخزن: 2026-12-27 11:01:21 UTC.
- درخت recursive کامل بود: `truncated=false`، تعداد 1,964 entry شامل 1,595 فایل و 369 directory.
- این ممیزی GitHub-tree و فایل‌های کنترلی منتخب است؛ جایگزین خواندن ALL_SOURCE، اجرای تست روی Termux یا بررسی SQLite عملیاتی نیست.

## نمای کلی موجودی

| شاخص | مقدار مشاهده‌شده |
|---|---:|
| کل entry در Git tree | 1,964 |
| فایل | 1,595 |
| پوشه | 369 |
| فایل Python | 616 |
| فایل Markdown | 224 |
| فایل JSON | 149 |
| فایل SQL | 66 |
| فایل TXT | 103 |
| فایل ZIP | 7 |
| فایل bytecode .pyc | 289 |

Top-level شامل `src/`، `database/`، `tests/`، `docs/`، `PROJECT_CONTROL/`، `scripts/`، `reports/`، `frontend/`، `deployment/`، `tools/`، `server/` و تعداد زیادی پوشه PACKAGE_* و فایل‌های installer/diagnostic است.

## وضعیت درخت src

پوشه‌های اصلی موجود در `src/` شامل:
`ai_ecosystem`, `analyst_knowledge`, `backtest`, `backtesting`, `behavioral_finance`, `core`, `data`, `derivatives`, `finance_bundle`, `fundamentals`, `indicators`, `macro`, `market_intelligence`, `market_sentiment`, `observability`, `paper_trading`, `portfolio`, `quant_ai_sentiment`, `quantitative`, `reporting`, `risk`, `security`, `strategy`, `technical_analysis`, `valuation`.

### شکاف‌های قابل مشاهده نسبت به target tree

- `src/crypto/`: در درخت فعلی وجود ندارد.
- `src/entity_intelligence/`: وجود ندارد؛ کد هویت فعلی در `src/core/instrument_identity.py` و پوشه‌های ممیزی/بسته‌ها پراکنده است. پیش از ساخت ماژول جدید باید معادل‌ها و importها بررسی شوند.
- `src/metric_catalog/`: وجود ندارد؛ رجیستری‌ها و catalogهای فعلی باید در ALL_SOURCE بررسی شوند.
- `src/document_intelligence/`: وجود ندارد؛ بخشی از کد Codal در `src/core/codal_*.py` و `src/data/` است. ایجاد ماژول موازی بدون تحلیل ممنوع.
- `src/api/`: درخت src آن را ندارد؛ API موجود در ساختارهای دیگر/سرویس Stage 08 باید تعیین محل و قرارداد پایدار شود.
- `src/market_intelligence/` موجود است؛ زیرپوشه‌های industry/events/microstructure باید از نظر وجود واقعی و محتوای اجرایی جداگانه بررسی شوند.
- هر یک از این موارد GAP ساختاری است، نه مجوز ایجاد پوشه خالی یا انتقال فایل خودکار.

## پایگاه داده و migrationها

در `database/schema/` فایل‌های migration از `0001_core.sql` تا `0034_market_data_contract_registry.sql` مشاهده شدند. وجود فایل schema اثبات اجرای آن روی SQLite گوشی نیست. قبل از هر migration باید:
1. مسیر عملیاتی فعلی از اجرای read-only روی دستگاه تأیید شود.
2. WAL/SHM/journal بررسی شود.
3. backup قابل‌بازیابی ساخته و صحت آن بررسی شود.
4. migration checksum و ترتیب نسخه‌ها بررسی شود.
5. روی نسخه آزمایشی اجرا و diff گزارش شود.
6. اجرای واقعی فقط با مجوز و ثبت evidence صورت گیرد.

در این ممیزی هیچ SQLite باز یا تغییر داده نشد.

## آلودگی و بدهی ساختاری مشاهده‌شده

- 289 فایل `.pyc` در Git tracked هستند؛ وجود آن‌ها با `.gitignore` فعلی که __pycache__/ و *.py[cod] را نادیده می‌گیرد ناسازگار است، چون ignore مانع حذف فایل‌های از قبل track شده نمی‌شود.
- تعداد زیادی مسیر `__pycache__/` در ریشه، src، packageها و tests وجود دارد.
- فایل‌های installer متعدد در ریشه و داخل PACKAGE_* موجودند.
- نسخه‌های متعدد PACKAGE_08 و نسخه‌های V2 برای PACKAGE_12 و PACKAGE_13 وجود دارند.
- دو مسیر `src/backtest/` و `src/backtesting/` هم‌زمان وجود دارند.
- ریشه شامل ZIPهای بسته، snapshotها، diagnosticها، manifestها و فایل‌های منفرد اجرایی است.
- مسیرهای `.pre_*` و نسخه‌های پیش از تکمیل Stage 08 در Git وجود دارند.
- `scripts/` شامل ابزارهای مرحله‌ای/diagnostic متعددی است؛ انتقال یا حذف آن‌ها بدون traceability ممنوع.

هیچ فایل یا پوشه‌ای در این ممیزی حذف، جابه‌جا یا بازنویسی نشده است.

## کنترل پروژه و 240 وظیفه

- `PROJECT_CONTROL/240_TASK_CAPABILITY_EVIDENCE_CROSSWALK_20261227.md` و فایل JSON متناظر در مخزن موجودند و 240 ردیف crosswalk را ادعا/ثبت می‌کنند.
- `PROJECT_CONTROL/MASTER_TASK_LIST.md` فعلی عمدتاً شناسه‌های CORE/DB/TEST و وضعیت‌های دامنه‌ای را نمایش می‌دهد و به‌تنهایی متن canonical نام‌گذاری‌شده 240 وظیفه را در ابتدای فایل نشان نمی‌دهد.
- فایل‌های `MASTER_TASK_LIST_11_15.md` و `MASTER_TASK_LIST_16_19.md` نیز وجود دارند.
- `RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md` وجود دارد اما عنوان candidate نشان می‌دهد canonical بودن آن هنوز باید با تاریخچه و منبع مادر تطبیق داده شود.
- بنابراین 240 وظیفه حذف یا بازشماری نشده‌اند؛ ولی **مرجع واحد canonical در ساختار فعلی نیازمند تطبیق مستند** است. هیچ‌یک از crosswalkها نباید جایگزین فهرست مادر تلقی شوند.

## شاخه‌ها، PRها و CI

- مخزن private است و اتصال GitHub در این نشست امکان خواندن metadata و فایل‌ها را داشت.
- تعداد زیادی شاخه agent/automation/control/integration/recovery وجود دارد؛ شاخه‌های متعدد به معنی ادغام شدن آن‌ها در main نیست.
- PRهای باز مهم در زمان ممیزی: #63 (Stage 01–02 acceptance gate)، #62 (240-task governance و bridge pagination)، #61 (ادغام تغییرات bridge)، #44 (Termux audit/Stage 08 profiler)، #36 و #35 (syncهای گوشی)، #4 (DB-04 reprocessing).
- آخرین CIهای فهرست‌شده در 27 دسامبر برای `agent/stage01-acceptance-gate` نتیجه success دارند؛ این نتیجه فقط به SHA همان branch تعلق دارد و PASS بودن main یا پذیرش Termux را به‌تنهایی اثبات نمی‌کند.
- main در metadata فعلی روی `eedc7033f9bf4fa910691ae8dcc3d263500c30c4` قرار دارد.

## اختلافات حاکمیتی که باید قبل از بازآرایی حل شوند

1. **مرحله 13:** سند جدید D-001 می‌گوید رمزارز؛ اسناد قبلی مخزن Stage 13 را مدیریت ریسک رزروشده می‌دانند. RISK-GEN با وظایف 118–124 باید مستقل حفظ شود. تا تصویب تصمیم واحد، Stage 13 را تغییر ندهید.
2. **تعداد بسته‌ها:** D-002 می‌گوید 23؛ باید با شمارش واقعی artifactهای اجرایی/ZIP و manifestها تطبیق داده شود.
3. **فهرست 240 وظیفه:** crosswalk 240 ردیفی موجود است، اما canonical source و متن کامل وظایف باید از candidate/history/ALL_SOURCE تطبیق داده شود.
4. **API:** درخت هدف `src/api/` می‌خواهد، اما مسیر فعلی src فاقد این پوشه است؛ نباید API موجود را بدون بررسی به مسیر جدید منتقل کرد.
5. **پایگاه داده:** مسیر `database/behzad_ai.sqlite3` در اسناد به‌عنوان پیش‌فرض ذکر شده، اما مسیر عملیاتی گوشی هنوز باید با گزارش read-only تازه تأیید شود.
6. **ALL_SOURCE:** در دسترس جست‌وجوی فایل‌های این نشست نبود؛ موج 0 کامل نشده است.

## اقدامات انجام‌شده در این شاخه

- ثبت سند معماری `docs/MASTER_SPEC.md` بر اساس متن ارائه‌شده.
- ثبت این گزارش موجودی و شکاف‌ها.
- بدون تغییر `main`، SQLite، migrationها، داده خام، فایل‌های source و فهرست canonical 240 وظیفه.
- شاخه این تغییرات: `agent/master-spec-alignment-20261228`.

## گام‌های بعدی مجاز

1. ALL_SOURCE را در همین گفتگو/کتابخانه در دسترس قرار دهید تا موج 0 به‌صورت کامل انجام شود.
2. canonical master list را با crosswalk 240 ردیفی و فایل recovery/history تطبیق دهید؛ نام/شماره/ترتیب هیچ وظیفه‌ای تغییر نکند.
3. تصمیم تعارض Stage 13 را در DECISIONS ثبت کنید.
4. بعد از گزارش dependency/import/test، طرح archive و جابه‌جایی فایل‌ها را به‌صورت dry-run و manifest ارائه کنید.
5. سپس پوشه‌های GAP را فقط در قالب تغییرات دارای کد، تست، مستند و acceptance criteria بسازید؛ پوشه خالی ایجاد نکنید.
