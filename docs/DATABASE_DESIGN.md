# طراحی پایگاه داده مرکزی

## اصل معماری
BEHZAD_AI فقط یک پایگاه داده عملیاتی مرکزی دارد: `database/behzad_ai.sqlite3`. همه موتورهای آینده جدول‌های خود را در همین فایل و از طریق لایه مرکزی ایجاد می‌کنند.

## جداول پایه
| جدول | کاربرد |
|---|---|
| `schema_migrations` | ثبت نسخه و checksum مهاجرت‌ها |
| `app_metadata` | کلید/مقدارهای فراداده برنامه |
| `audit_log` | ثبت رخدادهای عملیاتی و ردپای تغییرات |

## قواعد
1. هر ماژول از درگاه `src.core.database.Database` استفاده می‌کند.
2. ماژول‌ها مجاز به ساخت فایل دیتابیس جداگانه نیستند.
3. تغییر ساختار فقط با migration جدید در `database/schema/` انجام می‌شود.
4. migration اعمال‌شده بازنویسی نمی‌شود؛ checksum مانع تغییر خاموش آن است.
5. کلید خارجی در اتصال‌ها فعال است.
6. پشتیبان‌گیری با SQLite Backup API انجام می‌شود.
7. داده‌های واقعی بازار در این ZIP وارد نمی‌شوند.

## توسعه بعدی
تعریف جداول اختصاصی هر مرحله باید پس از استخراج نیازمندی‌های همان مرحله، تعیین grain، کلیدها، محدودیت‌ها و آزمون پذیرش انجام شود؛ از پیش‌ساخت جدول‌های حدسی خودداری می‌شود.

## لایه دریافت و تاریخچه بازار — Migration 0030

جداول عملیاتی دریافت بازار در همان SQLite مرکزی مدیریت می‌شوند:
- `market_data_batches`: چرخه و شمارنده‌های هر دریافت.
- `market_data_records`: رکوردهای عمومی خام/نرمال‌شده و وضعیت کیفیت.
- `market_data_quality_issues`: خطاها و هشدارهای متصل به batch/record.
- `market_data_source_status`: آخرین وضعیت هر منبع.
- `market_history_records`: تاریخچه روزانه ساخت‌یافته با OHLCV، حجم، ارزش، تعداد معاملات، payload خام، payload نرمال‌شده و hash تکرارناپذیری.

تاریخ TSETMC در `source_date_raw` بدون تبدیل تقویم نگهداری می‌شود؛ `source_calendar` تا زمان اثبات مستقل NULL می‌ماند. `observation_time` نیز از تاریخ روزانه یا منطقه زمانی حدس زده نمی‌شود. رکورد ناقص حفظ می‌شود اما با `quality_status=incomplete` علامت می‌خورد. درج مجدد همان payload idempotent است.

Migration 0031 adds `last_price` separately from `close_price`: TSETMC `last`/`pDrCotVal` populate the last-traded-price field, while `pClosing` remains the closing-price field. `DataService.get_daily_history()` retrieves stored bars with optional source-native date bounds; it does not convert the source calendar.

## پایش پوشش تاریخچه روزانه — DB-05

صرف وجود یک یا چند رکورد در `market_history_records` به معنی دریافت کامل تاریخچه نیست. Migration 0032 جدول `market_history_ingestion_state` را اضافه می‌کند تا برای هر ابزار، منبع و پروفایل، وضعیت دریافت، تعداد تلاش، شمارنده‌های رکورد و بازه تاریخ خام منبع ثبت شود.

اسکریپت `scripts/db02_db05_operational_sync.py` ابزارهای فاقد checkpoint کامل را انتخاب می‌کند؛ بنابراین ابزارهایی که قبلاً فقط تاریخچه جزئی داشته‌اند نیز وارد دریافت می‌شوند. اجرای نیمه‌تمام قابل ادامه است و درج مجدد payloadهای یکسان به‌صورت idempotent انجام می‌شود.

checkpoint فقط وقتی `completed` می‌شود که پاسخ غیرخالی باشد، همه ردیف‌ها تاریخ خام ۸ رقمی معتبر داشته باشند و هیچ ردیفی رد نشده باشد. این وضعیت صرفاً تکمیل دریافت پاسخ منبع را نشان می‌دهد، نه کامل بودن تقویم معاملاتی، صحت واحدها، تعدیل قیمت یا نبود شکاف تاریخی. تاریخ خام حفظ می‌شود و تحلیل شکاف روزهای معاملاتی تا اتصال تقویم معتبر `AWAITING_VERIFIED_CALENDAR` است.


## رجیستری هویت ابزار و ناشر — Migration 0033

جداول `instrument_identity_registry`، `instrument_identity_aliases`، `company_identity_registry`، `instrument_company_links` و `identity_resolution_audit` اکنون تحت مالکیت migration مرکزی 0033 هستند. ساخت مستقیم جدول از داخل سرویس هویت حذف شده است؛ `InstrumentIdentityService` فقط از `Database` مرکزی اتصال می‌گیرد و در صورت اعمال‌نشدن migration، خطای صریح می‌دهد. دستور `CREATE TABLE IF NOT EXISTS` داده‌های رجیستری موجود را حفظ می‌کند.


## قرارداد هویت ابزار و ناشر در TSETMC

- `insCode` شناسه پایدار ابزار در TSETMC است و کلید ارتباط درخواست‌های ابزارمحور خواهد بود.
- `instrumentID` شناسه ISIN خود ابزار است و فقط همین فیلد (یا فیلد ISIN صریح و هم‌معنی) در ستون `instruments.isin` و فضای نام `tsetmc_isin` قرار می‌گیرد.
- `cIsin` شناسه جداگانه ناشر/شرکت است؛ به‌عنوان ISIN ابزار ثبت نمی‌شود. در صورت وجود هم‌زمان `cIsin` و `lSoc30`، رجیستری شرکت و رابطه `issuer` به‌صورت `provisional` و با شواهد منبع ثبت می‌شود.
- `flow` برای بازار/تابلو و `yVal` برای طبقه دارایی منبع هستند. نگاشت نوع ابزار فقط با مقدار صریح یا فرهنگ منبعِ منطبق انجام می‌شود؛ کدهای مبهم یا فاقد فرهنگ معتبر NULL باقی می‌مانند. فرهنگ `PaperType` به‌تنهایی فرهنگ `yVal` محسوب نمی‌شود.
- وضعیت جاری از `MarketData/GetInstrumentState/{insCode}/{date}` با فیلدهای `cEtaval` و `cEtavalTitle` دریافت می‌شود؛ در صورت خالی بودن، وضعیت تعبیه‌شده در `ClosingPrice/GetClosingPriceInfo/{insCode}` بررسی می‌شود.
- رکوردهای رجیستری و پیوند ناشر تا زمان تطبیق مستقل و کامل، `provisional` هستند و به‌عنوان هویت تأییدشده گزارش نمی‌شوند.

مراجع فنی بازمهندسی‌شده برای نام فیلدها و قرارداد endpoint (غیررسمی و نیازمند پایش تغییرات TSETMC):
- https://github.com/5j9/tsetmc/blob/main/tsetmc/instruments.py
- https://github.com/amirziveh/tsetmc-skill/blob/master/references/data-schemas.md
- https://github.com/amirziveh/tsetmc-skill/blob/master/references/tsetmc-api-endpoints.md

## سخت‌گیری پذیرش کیفیت تاریخچه

پاسخ غیرخالی و تاریخ ۸ رقمی به‌تنهایی برای تکمیل دریافت کافی نیست. هر bar دارای OHLCV ناقص یا فیلد عددی نامعتبر با `quality_status=incomplete` باقی می‌ماند؛ batch آن `partial` است و checkpoint ابزار تکمیل نمی‌شود. گزارش عملیاتی شمارنده `incomplete` را جدا از `rejected` ثبت می‌کند. بنابراین وجود داده ذخیره‌شده با پذیرش کیفیت اشتباه گرفته نمی‌شود.


## ذخیره canonical داده جاری — DB-03/DB-04

داده‌های market-watch و quote علاوه بر payload خام `market_observations` در `market_data_records` نیز ذخیره می‌شوند. aliasهای TSETMC برای قیمت پایانی، آخرین معامله، باز/بیشینه/کمینه، حجم، ارزش و تعداد معاملات به فیلدهای canonical نگاشت می‌شوند. زمان مشاهده، واحد قیمت/حجم و ارز بدون قرارداد منبع معتبر حدس زده نمی‌شوند؛ payload خام و وضعیت `unverified` یا `raw_only` حفظ می‌شود. درج تکراری بر اساس hash محتوا idempotent است.


دریافت تاریخچه DB-05 فقط ابزارهایی را هدف می‌گیرد که `source_id=tsetmc_cdn_unofficial` دارند؛ ابزارهای متعلق به providerهای دیگر به endpoint نامرتبط TSETMC ارسال نمی‌شوند و در مخرج پوشش TSETMC نیز شمرده نمی‌شوند.


## DB-06 — حقیقی/حقوقی و سهامداران (پیشرفت کد)

- مسیر دریافت `client_type` و `shareholders` اکنون علاوه بر raw observation، گزارش persistence مجزا دارد.
- فیلدهای شناخته‌شده خرید/فروش حقیقی و حقوقی از payload منبع TSETMC به projection نسخه‌دار تبدیل می‌شوند؛ payload خام بدون حذف حفظ می‌شود.
- واحد حجم، واحد ارزش و ارز عمداً نامشخص می‌مانند؛ تبدیل پولی یا محاسبه جریان پول حقیقی تا تأیید واحدها انجام نمی‌شود.
- رکوردهای سهامداران فعلاً با وضعیت `raw_only` ذخیره می‌شوند؛ نام سهامدار، تعداد/درصد مالکیت و تاریخ اعتبار تا تأیید معنای کلیدهای منبع به‌صورت canonical ادعا نمی‌شوند.
- پاسخ خالی یا خطای هر feed در `source_outcomes` ثبت و اجرای نماد `partial` می‌شود؛ پاسخ خالی دیگر موفقیت کاذب نیست.
- این تغییر کد و آزمون fixture است، نه اثبات پوشش زنده DB-06. پذیرش عملیاتی همچنان به دریافت واقعی و کنترل هویت/تاریخ/واحد نیاز دارد.


## DB-07 — یکپارچه‌سازی سند و پیوست کدال
- `collect_codal_search` اکنون از `fetch_codal_document_detail` استفاده می‌کند؛ دریافت HTML، استخراج جدول‌ها و metadata، کشف پیوندها و تلاش برای دریافت PDF/XLS/XLSX در همان جریان انجام می‌شود.
- بایت خام پیوست با SHA-256 در `data/raw/codal_attachments` نگهداری می‌شود؛ نوع فایل بر اساس signature باینری بررسی می‌شود، نه صرفاً پسوند.
- HTML کامل دریافت‌شده، SHA-256 آن، نتیجه استخراج و خطای هر پیوست در metadata همان `company_documents.raw_json` ذخیره می‌شود؛ بایت خام PDF/XLS/XLSX نیز در مسیر hash-addressed نگهداری می‌شود.
- شناسه سند استخراجی از `TracingNo/letter_code` استفاده می‌کند و در نبود آن از hash URL نهایی؛ `CompanyCode` به‌تنهایی شناسه نامه نیست.
- استخراج PDF فاقد text layer یا وابستگی لازم و فایل XLS قدیمی با وضعیت dependency/limitation گزارش می‌شود؛ هیچ مقدار مالی یا واحدی از این وضعیت‌ها حدس زده نمی‌شود.
- آزمون regression برای پیوند metadata پیوست اضافه شده است. تا پایان CI و اجرای زنده روی Codal، DB-07 همچنان IN_PROGRESS است.

### DB-11 read-only quality snapshot

The data service exposes `database_quality_snapshot()` and the CLI command
`quality-snapshot`. It reports table coverage, history completeness, missing
source-native dates/timestamps, unknown units, identity verification state,
ingestion outcomes, SQLite integrity and foreign-key violations. It does not
create or resolve quality issues and does not change source data.

Its acceptance value is deliberately limited to
`PASS_PHYSICAL_INTEGRITY_ONLY`; this does not certify source authenticity,
market coverage, historical completeness, or semantic correctness.

## DB-10 — ایمن‌سازی دریافت RSS/Atom

- دریافت RSS/Atom همچنان محدود به اندازه پاسخ و تعداد آیتم است و هویت ناشر تا زمان تأیید اپراتور `operator_configured` باقی می‌ماند.
- پیش از اتصال، URL از نظر scheme، credential، hostname محلی و IPهای غیرعمومی بررسی می‌شود؛ همه پاسخ‌های DNS باید IP عمومی باشند.
- redirectها با handler اختصاصی اعتبارسنجی می‌شوند تا redirect به loopback، شبکه خصوصی، link-local یا آدرس رزروشده رد شود.
- این کنترل، ریسک SSRF را کاهش می‌دهد؛ به‌تنهایی تضمین اتصال به IP pin‌شده در برابر DNS rebinding نیست. برای منابع خبری باید allowlist دامنه‌های تأییدشده و محدودیت شبکه خروجی نیز در استقرار اعمال شود.
- تست‌های امنیت URL/DNS در `tests/test_rss_provider_security.py` اضافه شده‌اند. CI run `49804942216` هنگام ثبت این تغییرات در حال اجرا بود.

## پایش وضعیت دریافت تاریخچه — DB-05

گزارش `history_checkpoint_coverage` اکنون در حالت dry-run نیز وضعیت checkpointها را به تفکیک منبع و پروفایل نمایش می‌دهد: تعداد ابزارهای واجد شرایط، تکمیل‌شده، باقی‌مانده، درصد تکمیل و شمار وضعیت‌ها. شروع مجدد یک ابزار، `completed_at` قبلی را پاک می‌کند تا checkpoint قدیمی باعث حذف اشتباه آن از صف دریافت نشود. تست regression این رفتار را پوشش می‌دهد.

CI run `49809113351` (run 175) برای commit `29a68a1a23567c67e858e0158d0ed644e0d16cbe` با موفقیت کامل پایان یافت: در Python 3.11/3.12/3.13 هرکدام 572 passed و 3 skipped؛ build API، build dashboard، Compose validation و container smoke tests نیز PASS. این نتیجه صحت کد را تأیید می‌کند، نه اتمام دریافت تاریخچه روی SQLite گوشی یا پذیرش پوشش داده بازار.


## DB-11 — پوشش استخراج صورت‌های مالی کدال

گزارش read-only کیفیت پایگاه داده اکنون جداول `codal_extracted_statements`، `codal_extracted_statement_rows`، `canonical_financial_concepts` و `codal_financial_concept_map` را نیز پوشش می‌دهد. snapshot تعداد صورت‌ها و ردیف‌های استخراج‌شده، وضعیت استخراج، تاریخ گزارش و واحدهای نامشخص، وضعیت نگاشت برچسب‌ها و تعداد نگاشت‌های canonical تأییدشده را گزارش می‌کند. این بخش فقط خواندنی است و هیچ نگاشت یا داده مالی را تغییر نمی‌دهد. آزمون regression پوشش این جداول خالی و شاخص‌های نگاشت را بررسی می‌کند.


## بسته پنج‌بخشی هم‌زمان — 2026-12-25

برای جلوگیری از چند مسیر مستقل ذخیره‌سازی، `MarketDataContractService` اکنون از `src.core.database.Database` استفاده می‌کند. ساخت شیء سرویس دیگر فایل SQLite ایجاد نمی‌کند و هیچ DDL اجرا نمی‌کند. مالکیت schema به migration chain منتقل شده است.

Migration افزایشی `0034_market_data_contract_registry.sql` سه ساختار source registry، canonical contract records و audit log را تعریف می‌کند. این migration در این تغییر فقط به مخزن اضافه شده است؛ اجرای آن روی SQLite عملیاتی مجاز یا انجام نشده است. پیش از هر اجرای واقعی باید مسیر DB تأیید، backup قابل‌بازیابی تهیه، dry-run و گزارش اختلاف بررسی و مجوز اجرا اخذ شود.

بررسی instrument ID ابتدا به رجیستری پایدار `instrument_identity_registry` مراجعه می‌کند و برای سازگاری عقب‌رو، در صورت نبود نتیجه از جدول `instruments` استفاده می‌کند. شناسه ناشناخته به‌صورت خودکار ساخته نمی‌شود.

در ارزیابی AI/ML، تابع `chronological_holdout(..., gap=N)` ردیف‌های مرزی را از train و test کنار می‌گذارد و شاخص‌های gap را جداگانه برمی‌گرداند. این قابلیت جایگزین انتخاب هدف معتبر، کنترل زمان انتشار/مشاهده یا ارزیابی walk-forward نیست؛ آموزش همچنان تا پذیرش منبع واقعی و target صریح مسدود است.
