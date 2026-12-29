# BEHZAD_AI — Stage 00 Audit Checkpoint
تاریخ ثبت: 2026-12-29
وضعیت مرحله: IN_PROGRESS
تصمیم پذیرش: NOT_ACCEPTED
مرجع معماری: `PROJECT_CONTROL/MASTER_REFERENCE/BEHZAD_AI_MASTER_REFERENCE.txt`
شاخه مرجع سند مادر: `agent/canonical-master-reference-20261228`
PR سند مادر: #65
شاخه ممیزی: `agent/master-spec-alignment-20261228`
PR ممیزی: #64

> این فایل یک checkpoint افزایشی برای ثبت وضعیت واقعی ممیزی است؛ نه گزارش PASS، نه جایگزین سند مادر، نه جایگزین فهرست Canonical وظایف و نه مجوز اجرای migration یا تغییر SQLite.

## 1) کنترل نسخه و شواهد GitHub

| مورد | مقدار | وضعیت |
|---|---|---|
| main در زمان بررسی | `eedc7033f9bf4fa910691ae8dcc3d263500c30c4` | مرجع ثبت‌شده قبلی؛ نیازمند refresh در checkpoint بعدی |
| PR #64 | `agent/master-spec-alignment-20261228` | OPEN، ادغام‌نشده |
| HEAD فعلی PR #64 | `8d7d1a519e055a1cc1cad1ea10ec0019be5774d6` | مشاهده مستقیم در 2026-12-29 |
| CI برای HEAD فعلی PR #64 | run `52419993112` | پنج job موفق |
| PR #65 | `agent/canonical-master-reference-20261228` | OPEN، ادغام‌نشده؛ سند مادر در این شاخه |
| CI قدیمی‌تر | run `52417630957` روی commit `eed20d5fc6ea5a4af853b4cf4129196fd5579351` | PASS؛ برای HEAD فعلی PR #64 جایگزین run جدید نیست |

نتیجه run `52419993112`: Python 3.11، 3.12، 3.13، ساخت/Smoke test کانتینر API و Dashboard، و build داشبورد همگی SUCCESS. این شواهد فقط CI هستند؛ پذیرش Termux، SQLite واقعی، منبع زنده یا کل Stage 00 را ثابت نمی‌کنند.

هیچ PR ادغام نشده است. هیچ تغییری در main از این checkpoint انجام نشده است.

## 2) سند مادر — دامنه بررسی

فایل مرجع از شاخه اعلام‌شده دریافت و در چند بازه متوالی GitHub خوانده شد. بخش‌های قابل شناسایی و ثبت‌شده عبارت‌اند از:
- نقشه مراحل اجرایی: مراحل 1 تا 16 و 18 و 19 در متن دیده می‌شوند؛ شماره 17 در توالی استخراج‌شده روشن نیست و باید به‌عنوان تعارض/ابهام بررسی شود.
- بسته‌بندی و ZIPها، تفکیک زیرمجموعه‌ها، قواعد اتصال همه بسته‌ها به ساختار مرکزی و یک SQLite.
- اندیکاتورهای روند، مومنتوم، نوسان، حجم، حمایت/مقاومت، order flow، آماری، چرخه‌ای، ترکیبی و اختصاصی بازار ایران.
- تحلیل تکنیکال و رفتار قیمت؛ بنیادی و صورت‌های مالی؛ ارزش‌گذاری؛ اقتصاد کلان و ارتباط بین‌بازاری؛ کمی/آماری؛ AI/ML؛ احساسات؛ ریزساختار؛ صنعت؛ رویداد؛ ریسک؛ پرتفوی؛ مشتقات؛ مالی رفتاری؛ بک‌تست؛ دانش تحلیلگر و گزارش‌دهی.
- مرحله رمزارز و الگوهای معماری محصولات/ابزارهای داخلی و خارجی.
- شکاف‌های معماری، درخت پیشنهادی، معیارهای پذیرش و طرح اجرایی افزایشی هفت‌مرحله‌ای.
- بخش فهرست وظایف اصلی و تکمیلی و قوانین اجرایی.

این فهرست ثبت دامنه سند است؛ به معنی پذیرش پیاده‌سازی هیچ‌یک از قابلیت‌ها نیست. تطبیق سطر‌به‌سطر تمام ادعاهای سند با تمام کد و آزمون‌ها هنوز کامل نشده است.

## 3) قانون وظایف

### وظایف 1 تا 240
- `PROJECT_CONTROL/MASTER_TASK_LIST.md` در main یک وضعیت‌نامه/کنترل پیشرفت است، نه فهرست Canonical کامل 240 وظیفه. Blob فعلی مشاهده‌شده: `426409cc54c2ba4bed331f29162d4a883dd7f0be`.
- نامزد بازیابی موجود در `PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md` دارای blob `42cbe320ba0962c38b1dc53235ad0e78d284c6c6` است.
- گزارش `RECOVERY_EVIDENCE_20261226.md`، 240 شماره یکتا از 1 تا 240، بدون missing/duplicate را گزارش می‌کند؛ پنج نسخه آرشیوی بررسی‌شده hash یکسان داشته‌اند.
- با این حال، تاریخچه canonical در مسیر اصلی GitHub و منشأ نسخه نهایی هنوز اثبات نشده و تطبیق hash با Termux انجام نشده است.
- نتیجه: فهرست نامزد، ساختاراً معتبر است اما CANONICAL_VERIFIED نیست. هیچ ارتقا، جایگزینی، تغییر عنوان، شماره یا ترتیب مجاز/انجام نشده است.

### وظایف 241 تا 329
- این مجموعه جدا از 240 وظیفه اصلی حفظ می‌شود.
- دامنه‌های قابل مشاهده شامل Entity/Lineage/Source/Metric/Dataset/Experiment/Model registries، اندیکاتورهای تکمیلی، تحلیل تکنیکال، بنیادی/ارزش‌گذاری، کلان/کمی/AI/احساسات، بازار/صنعت/رویداد، ریسک/پرتفوی/مشتقات/رفتاری، بک‌تست/گزارش، رمزارز و کنترل‌هاست.
- تطبیق عنوان‌به‌عنوان، تکرارها، وضعیت کد و شواهد هر یک از 89 مورد هنوز تکمیل نشده است.
- هر قابلیت جدید احتمالی فقط بعد از 329 و پس از بررسی عدم تکرار قابل پیشنهاد است.

## 4) موجودی و دامنه کد

شواهد قبلی PR #64 گزارش کرده‌اند:
- موجودی قبلی: 620 فایل Python در شاخه ممیزی؛ این عدد باید از tree جاری مجدداً محاسبه و با تعداد فایل‌های tracked و غیرtracked تفکیک شود.
- اندیکاتورها: 243 declaration در 19 ماژول، 229 نام یکتا و 13 گروه نام تکراری (14 declaration اضافه). این شمارش با اعداد قدیمی 221/222 یکسان نیست؛ تعریف شمارش و callable/registry reachability باید دوباره مستقل استخراج شود.
- بنیادی: 10 ماژول هسته‌ای و 22 مورد کاتالوگ P04؛ 14 مورد در گزارش قبلی implemented و 8 مورد awaiting source/dependency بوده‌اند.
- تکنیکال: 30 capability ID، هفت الزام پذیرش افزوده و 47 تابع تست در فایل‌های بررسی‌شده گزارش شده‌اند.
- کاتالوگ اقتصاد کلان: 28 شاخص گزارش شده است.
- Stage 08: موجودی 39 فایل Python و 96 تابع تست در فایل‌های Stage08/temporal بررسی‌شده گزارش شده است.
- این شمارش‌ها گزارش‌های دامنه‌دار قبلی‌اند، نه اثبات بررسی کامل همه فایل‌ها یا کل call graph.

گزارش‌های موجود برای ادامه بررسی:
- `docs/REPOSITORY_TREE_AUDIT_2026-12-28.md`
- `docs/STAGE00_DEEP_CODE_AUDIT_2026-12-28.md`
- `PROJECT_CONTROL/RECOVERY_CANDIDATES/RECOVERY_EVIDENCE_20261226.md`
- `PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md`

## 5) یافته‌های فنی که هنوز باید با HEAD جاری بازبینی شوند

1. Database Gateway مرکزی وجود دارد، اما دسترسی‌های مستقیم SQLite و استفاده از اتصال writable برای عملیات موسوم به read-only در ممیزی قبلی شناسایی شده‌اند.
2. مسیرهای مستقیم گزارش‌شده شامل `src/core/codal_financial_extractor.py`، `src/core/instrument_identity.py`، `src/data/service.py`، `src/indicators/mother_engine.py` و `src/indicators/market_calculation.py` هستند؛ وضعیت هرکدام باید با HEAD فعلی و call sites بررسی شود.
3. `src/data/service.py` مسئولیت‌های متعدد ingestion، Codal/TSETMC، history، quality و persistence دارد؛ مرزهای سرویس و جداول `market_observations`، `market_data_records`، `market_history_records` و سایر storageها نیازمند lineage و consumer mapping کامل‌اند.
4. `src/core/market_data_contracts.py` و `src/core/market_data_service.py` باید از نظر قرارداد، ownership، مسیر ذخیره‌سازی و مصرف‌کننده بررسی شوند.
5. Registry اندیکاتورها چند موتور/بسته دارد؛ وجود فایل‌های مستقل به معنی دسترسی از موتور اصلی نیست. باید registry reachability و عددی بودن فرمول‌ها با تست مستقل سنجیده شود.
6. AI/ML: وجود مدل و کد آموزش کافی نیست. Dataset/Feature/Experiment/Model Registry، temporal validation، baseline، Walk-Forward/OOS، leakage، survivorship، calibration، abstain، explainability، drift و rollback هنوز باید به معیار و شواهد واقعی نگاشت شوند.
7. API/Dashboard: build و container smoke در CI موفق‌اند؛ اتصال صفحات به endpointها، قرارداد، داده واقعی، امنیت و RTL همچنان نیازمند بررسی کاربردی است.
8. اسکریپت‌های نصب و migrationها باید از نظر side effect، backup/restore، dry-run، idempotency و مجوز اجرا بررسی شوند. هیچ installer یا migration در این ممیزی اجرا نمی‌شود.
9. فایل‌های `.pyc` tracked در ممیزی قبلی 289 مورد گزارش شده‌اند؛ شمارش جاری و اثر آن بر بسته انتشار باید بازبینی شود.

## 6) پایگاه داده و گوشی

- دیتابیس عملیاتی گوشی در این نشست باز یا خوانده نشده است.
- مسیر و هویت SQLite عملیاتی از Termux در این checkpoint تأیید نشده است.
- اطلاعات قبلی از خروجی‌های کاربر: DB حدود 6.8GB و backup حدود 6.4GB؛ این اعداد inventory قبلی هستند، نه اسکن زنده امروز.
- پل Issue #39: درخواست status با شناسه `status-gpt6-20261229-001` در کامنت 8169274487 ثبت شده؛ در آخرین واکشی کامنت‌ها پاسخ ماشینی متناظر دیده نشد. کامنت `sync_main` کاربر نیز دیده شد، اما هیچ فرمان sync اجرا یا نتیجه آن تأیید نشده است.
- وضعیت تمام آزمون‌های Termux/SQLite در این checkpoint: NOT_RUN.
- ممنوعیت حفظ داده، یک SQLite عملیاتی، backup قابل بازیابی، dry-run و تأیید صریح برای هر تغییر همچنان برقرار است. هیچ migration، write، move، rename، merge یا overwrite انجام نشده است.

## 7) تعارض‌ها و ابهام‌های ثبت‌شده

| موضوع | مشاهده | اقدام ممیزی |
|---|---|---|
| مرحله 13 | در نقشه مراحل، مدیریت ریسک؛ در فهرست تکمیلی، رمزارز با شماره مرحله 13 | ثبت تعارض؛ هیچ شماره‌ای خودسرانه تغییر نمی‌کند |
| مرحله 17 | در توالی متن استخراج‌شده مرحله 16 سپس 18 و 19 دیده می‌شود | منشأ/وجود مرحله 17 بررسی شود |
| تعداد ZIP | بخش‌های مختلف به 22 و 23 بسته اشاره می‌کنند | فهرست واقعی ZIPها و شماره‌گذاری تطبیق شود |
| مرحله 16 | سند آن را ناقص/موارد خوانا توصیف می‌کند | تکمیل از منبع معتبر لازم است |
| فهرست 240 | candidate آرشیوی با main canonical یکسان نیست | canonical promotion مسدود تا شواهد Termux/history |
| 241–329 | عناوین تکمیلی حفظ شده‌اند، اما وضعیت پوشش موردی کامل نیست | crosswalk مستقل لازم است |
| feedهای تخصصی | order book، tick، on-chain و مشتقات وابسته به منبع واقعی‌اند | AWAITING_SOURCE تا اثبات مجوز و کیفیت feed |
| الگوهای محصولات | معماری قابل اقتباس است، نصب وابستگی سنگین الزام نیست | ارزیابی سبک‌وزن و ARM64 لازم است |

## 8) وضعیت پذیرش Stage 00

**Stage 00 = IN_PROGRESS / NOT_ACCEPTED.**

علل عدم پذیرش:
- inventory کامل و جاری فایل‌ها با تفکیک tracked/untracked/ignored هنوز ثبت نشده است.
- تمام فایل‌های مهم و همه فایل‌های Python سطر‌به‌سطر بررسی نشده‌اند.
- call graph کامل، ورودی/خروجی و وابستگی‌ها برای همه ماژول‌ها ثبت نشده‌اند.
- تمام مسیرهای SQLite و تمام schema/index/foreign key/migrationها با یکدیگر تطبیق نهایی نشده‌اند.
- 240 وظیفه با canonical GitHub و کد واقعی تطبیق کامل نشده‌اند.
- crosswalk موردی 241–329 تکمیل نشده است.
- محاسبات تمام اندیکاتورها و دسترسی واقعی آن‌ها از رجیستری مرکزی مستقل آزمون نشده است.
- پوشش کامل 19 مرحله، API/UI، AI/ML، منابع داده، امنیت و Termux/ARM64 اثبات نشده است.
- آزمون زنده Termux و وضعیت عملیاتی SQLite برابر NOT_RUN است.

وجود فایل، capability record، تست CI یا build موفق به‌تنهایی معیار VERIFIED برای قابلیت یا پذیرش Stage 00 نیست.

## 9) محدوده کار بعدی — بدون عبور زودهنگام به Stage 01

1. Refresh کردن branch/head/CI و مقایسه PR #64 با main؛ بررسی هر فایل تغییرکرده و تشخیص اینکه آیا تغییرات Stage 01 از نظر ترتیب با gate Stage00 تعارض دارند. این بررسی به معنی پذیرش Stage01 نیست.
2. تکمیل inventory جاری از Git tree و ثبت شمارش دقیق فایل‌ها، اندازه/خطوط و دسته‌بندی.
3. ادامه ممیزی فایل‌به‌فایل از آخرین نقطه ثبت‌شده در `docs/STAGE00_DEEP_CODE_AUDIT_2026-12-28.md`؛ از شروع دوباره فایل‌های دارای شواهد معتبر خودداری شود.
4. تکمیل call graph برای DataService، Gateway، market data contracts/service، identity، indicator engines و API/dashboard.
5. تکمیل read-only inventory ساختار DB فقط پس از پاسخ معتبر پل Termux یا ارائه خروجی تازه از گوشی؛ هیچ اتصال/اسکریپت ناشناخته‌ای اجرا نشود.
6. تکمیل تطبیق canonical 240 و 241–329 با حفظ کامل شماره/عنوان/ترتیب.
7. تکمیل گزارش هر یک از 19 مرحله و تعارض‌های سند.
8. تهیه گزارش نهایی Stage00 و فهرست NOT_RUN/AWAITING_SOURCE/BLOCKED. تا رفع معیارهای پذیرش، Stage00 PASS نمی‌شود و Stage01 پذیرفته نمی‌شود.

## 10) کنترل تغییرات و ایمنی

- این checkpoint تنها artifact مستندسازی در شاخه ممیزی است.
- main، SQLite عملیاتی، داده‌ها، checkpointهای محلی و تاریخچه کاربر تغییر نکرده‌اند.
- هیچ migration یا installer اجرا نشده است.
- هیچ سفارش مالی واقعی یا اتصال حساب معاملاتی ایجاد نشده است.
- PR #64 و PR #65 باز و ادغام‌نشده باقی می‌مانند.
- در هر checkpoint بعدی، این فایل با append/update شواهد جدید و تاریخ/commit جدید به‌روزرسانی شود؛ وضعیت‌های قبلی بدون ردپای تغییر بازنویسی نشوند.


## افزوده اجرایی 2026-12-29 — اصلاح واقعی Database Gateway

- `src/core/database.py`: متد `Database.execute()` پیش‌تر با `connect()` اتصال قابل‌نوشتن باز می‌کرد، در حالی که قرارداد/توضیح متد آن را برای query خواندنی معرفی می‌کرد. اکنون به `execute_readonly()` واگذار می‌کند و در نتیجه اتصال `mode=ro` و `PRAGMA query_only=ON` استفاده می‌شود.
- `tests/test_stage08_source_readiness.py`: آزمون افزوده شد که SELECT موفق باشد، DELETE با `sqlite3.OperationalError: readonly` رد شود و تعداد رکوردها تغییر نکند.
- commit کد: `d4a5f910c49d8c2007b94c26474b1c2f45895d3c`
- commit آزمون: `41fa38dc3224c13b6d9037fe595f1339c83b00e3`
- این تغییر فقط در شاخه ممیزی است؛ روی SQLite عملیاتی اجرا نشده و داده‌ای تغییر نکرده است.
- نتیجه آزمون: `NOT_RUN` تا دریافت نتیجه CI؛ کد و آزمون در GitHub ثبت شده‌اند، اما هنوز PASS اعلام نمی‌شوند.
- دامنه اثر: تمام مصرف‌کنندگان `Database.execute()` که query خواندنی انجام می‌دهند. جست‌وجوی مصرف‌کنندگان فعلی در مخزن، نمونه‌های مشاهده‌شده را SELECT نشان داد؛ با این حال call graph کامل هنوز در جریان است.
- Stage 00 همچنان `IN_PROGRESS / NOT_ACCEPTED` است.


## افزوده اجرایی دوم 2026-12-29 — حذف یک مسیر مستقیم خواندن SQLite

- `src/indicators/market_calculation.py`: تابع `load_instrument_ohlcv()` دیگر مستقیماً `sqlite3.connect()` باز نمی‌کند؛ خواندن تاریخچه را از `Database.execute_readonly()` انجام می‌دهد.
- `tests/test_market_calculation.py`: آزمون مسیر OHLCV افزوده شد؛ رکورد نمونه را می‌خواند و hash بایت‌های فایل DB را قبل/بعد مقایسه می‌کند.
- commit کد: `8c100e3003cd3c743bf9fae0f133658e6127ec9d`
- commit آزمون: `7e47462c860e74beaeb68c95909c1c5e914de4f5`
- آزمون محلی/CI این تغییر: `NOT_RUN` تا دریافت نتیجه workflow.
- این تغییر روی فایل/دیتابیس عملیاتی کاربر اجرا نشده است؛ فقط مسیر کد مخزن اصلاح شده است.


## افزوده اجرایی سوم 2026-12-29 — اصلاح قرارداد Database Gateway پس از CI

- CI روی commit قبلی `9c21aee8d8279811399add7c5be39ee5f3399b86` در هر سه نسخه Python 3.11/3.12/3.13 شکست خورد: 891 passed، 1 failed، 5 skipped. علت: آزمون `test_history_coverage_excludes_records_from_other_providers` برای UPDATE از `Database.execute()` استفاده می‌کند و تغییر قبلی آن را ناخواسته read-only کرده بود.
- اصلاح: `Database.execute()` دوباره قرارداد عمومی اجرای SQL (خواندن/نوشتن) را از طریق اتصال Gateway حفظ می‌کند؛ برای مسیرهای الزاماً خواندنی باید صریحاً `execute_readonly()` فراخوانی شود.
- آزمون قبلی با آزمونی جایگزین شد که قابلیت CREATE/INSERT/SELECT از `execute()` و رد DELETE از `execute_readonly()` را بررسی می‌کند.
- `MarketDataService.quality_report()` و `get_records()` به `Database.execute_readonly()` منتقل شدند تا SELECTهای سرویس با اتصال فقط‌خواندنی انجام شوند.
- commitهای اصلاح: `70111352a62ab5dd6e8eed0a0d9eb1e82d1bfbba`، `368e3894171206c8a6a373f6dd80853a4e6d4a9a`، `888c23942ea2de69d22e6d092decbb02167a2de1`.
- نتیجه CI برای HEAD اصلاح‌شده هنوز دریافت نشده است؛ PASS اعلام نمی‌شود. دیتابیس عملیاتی و main تغییر نکرده‌اند.


## افزوده اجرایی چهارم 2026-12-29 — هم‌راستاسازی آزمون سرویس با Gateway فقط‌خواندنی

- CI روی commit `888c23942ea2de69d22e6d092decbb02167a2de1` شکست داد: 891 passed، 1 failed. شکست از آزمونی بود که هنوز انتظار داشت `MarketDataService.quality_report()` از `connect()` استفاده کند؛ پس از انتقال صحیح SELECT به `execute_readonly()`، انتظار تست قدیمی منسوخ شده بود.
- آزمون `test_market_data_service_uses_central_database_gateway` به `test_market_data_service_reads_through_readonly_gateway` تغییر کرد و اکنون فراخوانی صریح `execute_readonly()` را می‌سنجد.
- commit اصلاح آزمون: `6d9906773d244a47e80d07a27def8b4b3668fa76`.
- CI برای commit جدید هنوز گزارش نشده است؛ نتیجه PASS ثبت نمی‌شود.
