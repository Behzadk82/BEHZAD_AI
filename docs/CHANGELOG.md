# تغییرات

## 2026-12-16 — تکمیل مسیر ذخیره داده جاری و سخت‌گیری تاریخچه
- افزودن ذخیره payload خام market-watch و quote در `market_data_records` همراه با نگاشت محافظه‌کارانه فیلدهای canonical.
- نگه‌داشتن زمان مشاهده، واحد قیمت/حجم و ارز در حالت unknown تا زمان وجود قرارداد معتبر؛ عدم ساخت timestamp یا unit مصنوعی.
- جلوگیری از پذیرش تاریخچه ناقص: batch دارای OHLCV ناقص یا مقدار عددی نامعتبر، partial می‌ماند و checkpoint تکمیل نمی‌شود.
- محدودکردن دریافت DB-05 به ابزارهای متعلق به منبع TSETMC.
- CI commit `ef71637c`: Python 3.11/3.12/3.13 هرکدام 548 passed و 3 skipped؛ dashboard/API build و container smoke PASS.
- CI commit `a5cc72e1`: Python 3.11/3.12/3.13 هرکدام 549 passed و 3 skipped؛ API/dashboard image، Compose validation و container smoke PASS.
- اجرای نسخه‌های جدید روی SQLite گوشی هنوز انجام نشده است؛ پذیرش داده زنده و دانلود کامل تاریخچه باز است.


## 2026-12-16 — پذیرش پایلوت عملیاتی DB-02/DB-05
- اجرای موفق DB-02 روی SQLite اصلی: 4,655 ابزار بررسی، 283 رکورد رجیستری جدید و 566 alias TSETMC ثبت شد؛ هیچ ابهام یا تعارضی گزارش نشد.
- اجرای پایلوت DB-05 روی 5 ابزار: 3,133 رکورد تاریخچه درج شد؛ صفر duplicate، rejected یا ingestion error.
- پشتیبان پیش از تغییر تأیید شد؛ SQLite integrity=ok، foreign-key violations=0 و 31 migration ثبت‌شده.
- DB-05 فقط پایلوت عملیاتی محسوب می‌شود؛ پوشش کامل نمادها و اعتبارسنجی تاریخی هنوز باز است.
- گزارش محلی: `DB02_DB05_OPERATIONAL_SYNC_20261216T083419Z.json`؛ محتوای SQLite گوشی به GitHub منتقل نشده است.


## ZIP 01 — 1.0.0
- ایجاد هسته مرکزی و تنظیمات.
- ایجاد درگاه واحد SQLite.
- ایجاد مهاجرت نسخه‌دار و کنترل checksum.
- ایجاد جداول پایه metadata و audit.
- افزودن health check و هماهنگ‌کننده مرکزی.
- افزودن پشتیبان‌گیری SQLite.
- افزودن آزمون‌های واحد و اسکریپت نصب Termux.

## 2026-12-16 — پایدارسازی هسته و مسیر داده
- اجرای migration و ثبت ledger در یک تراکنش اتمیک؛ شکست migration اکنون DDL و ledger همان migration را rollback می‌کند.
- افزودن آزمون rollback migration ناموفق.
- اصلاح وضعیت استخراج PDF نامعتبر: اعتبارسنجی امضای PDF پیش از بررسی وجود pypdf.
- جلوگیری از تنزل identity تأییدشده به provisional در refresh و جلوگیری از پاک‌شدن فیلدهای شناخته‌شده با مقادیر NULL.
- افزودن آزمون حفظ هویت و provenance تأییدشده.
- ذخیره payload خام هر market-watch در market_observations با observation_type=market_watch؛ observed_at عمداً NULL می‌ماند چون endpoint تاریخ معتبر ارائه نمی‌کند.
- افزودن آزمون idempotency ذخیره market-watch.
- فعال‌سازی CI برای Python 3.11/3.12/3.13 و تغییر concurrency به صف‌بندی اجراها به‌جای لغو اجرای فعال.
- تأیید CI برای commit کد c4c7efc4097817011d52dbd4973f4c2d25af58d0: هر سه نسخه Python موفق؛ 529 passed و 3 skipped در Python 3.13.
- اصلاح اتصال quality issue در MarketDataService تا فقط به رکورد واقعاً درج‌شده متصل شود؛ رکورد تکراری دیگر هشدار ناقص را به رکورد بعدی منتقل نمی‌کند.
- تفکیک duplicate واقعی از سایر خطاهای constraint دیتابیس؛ خطای constraint اکنون rejected/error ثبت می‌شود، نه duplicate.
- افزودن آزمون‌های رگرسیون برای هر دو مورد.
- CI نهایی commit 9942b1c007ad6e87a4229bdad72afc76d2489b31: Python 3.11، 3.12 و 3.13 همگی PASS؛ هر نسخه 531 passed و 3 skipped.
- اتصال dashboard اصلی React به endpoint پایدار `/models` و `/health`؛ نمایش هشدارهای آخرین رکوردهای ml_monitoring از SQLite مرکزی.
- جایگزینی Docker entrypoint حافظه‌ای با API پایدار مبتنی بر SQLite مرکزی؛ mount مجزای database و model artifacts، بدون بسته‌بندی DB خصوصی در image.
- افزودن Nginx dashboard container و proxy هم‌مبدأ به API؛ حل DNS سرویس Docker در runtime و اعتبارسنجی پیکربندی Nginx هنگام build.
- CI نهایی commit fa4e707862093daa7b917dd8a5f8b832d7bc94b2: Python 3.11/3.12/3.13 هرکدام 533 passed و 3 skipped؛ React build، API image، dashboard image، nginx -t و Docker Compose config همگی PASS.
- استقرار روی سرور واقعی و آزمون با فایل SQLite اصلی هنوز AWAITING_INFRASTRUCTURE است؛ دریافت داده واقعی و آموزش مدل Stage 08 همچنان AWAITING_SOURCE است.
- اجرای end-to-end Docker Compose در GitHub Actions با SQLite موقت و فقط schema: API health=ok، /models پاسخ داد، dashboard HTML و مسیر proxy شده /models پاسخ موفق داد؛ کانتینرها پس از آزمون پاک‌سازی شدند.
- CI نهایی commit c911ccafcbd1eb3f6d616298cc2fee8cca8fd7ce: Python 3.11/3.12/3.13 هرکدام 533 passed و 3 skipped؛ React build، API/dashboard image، nginx -t، Compose config و container smoke همگی PASS.
- این آزمون هیچ داده بازار مصنوعی تولید نکرد و به SQLite خصوصی گوشی متصل نشد؛ پذیرش منبع واقعی و استقرار روی محیط اصلی همچنان باز است.
- افزودن `reconcile_from_instruments` برای DB-02: dry-run پیش‌فرض، backup اجباری در apply، درج هویت provisional از ردیف‌های واقعی instruments، alias شناسه TSETMC، alias نماد فقط در صورت یکتا بودن، و عدم ایجاد issuer/company links یا حدس نوع/بازار/واحد.
- محافظت از تمام فیلدها و evidence هویت verified در برابر refresh با داده provisional؛ افزودن آزمون‌های regression برای ابزار و شرکت.
- افزودن `scripts/db02_reconcile_instrument_identity.py` برای اجرای کنترل‌شده و تولید گزارش JSON؛ اجرای apply روی SQLite اصلی هنوز انجام نشده است.
- CI نهایی commit d8cb4066beeaa3937250fe0c40508585ee734266: Python 3.11/3.12/3.13 هرکدام 535 passed و 3 skipped؛ React build، API/dashboard image، Compose config و container smoke همگی PASS.

- اصلاح DB-02: reconciliation فقط رکوردهایی را وارد رجیستری provisional می‌کند که source_id آن‌ها در فهرست منابع TSETMC مجاز باشد؛ رکورد سایر منابع در گزارش skipped شمرده می‌شود. fixture تست نیز با قرارداد کامل data_sources سازگار شد.
- افزودن migration 0030 برای مدیریت جداول دریافت بازار در نصب تازه و ایجاد `market_history_records` برای تاریخچه روزانه ساخت‌یافته.
- اتصال `DataService.collect_symbol_history` به ذخیره روزانه OHLCV؛ حفظ تاریخ منبع به شکل خام، بدون حدس تقویم/منطقه زمانی؛ نگهداری raw و normalized payload و hash؛ dedup idempotent و ثبت هشدار برای تاریخ/فیلدهای ناقص.
- آزمون یکپارچه موجود `test_history_and_duplicate_detection` گسترش یافت؛ تست جدید جداگانه یا ممیزی تکراری اضافه نشد.
- CI commit 267f11776156ad3969c5b19e745df8964f106501: Python 3.11/3.12/3.13 هرکدام 536 passed و 3 skipped؛ API image و dashboard build نیز PASS. این CI از SQLite موقت استفاده می‌کند و جایگزین پذیرش روی SQLite گوشی یا دریافت واقعی تاریخچه نیست.


## DB-05 — تفکیک قیمت آخرین معامله و بازیابی تاریخچه
- Migration 0031 ستون `last_price` را بدون تغییر migration اعمال‌شده 0030 اضافه می‌کند.
- `last`/`pDrCotVal` در `last_price` ذخیره می‌شوند؛ `pClosing` فقط برای `close_price` استفاده می‌شود.
- `DataService.get_daily_history()` تاریخچه ذخیره‌شده را با فیلتر تاریخ خام منبع و سقف تعداد رکورد بازیابی می‌کند.
- آزمون یکپارچه موجود توسعه یافت تا تفاوت قیمت پایانی و آخرین معامله و بازیابی تاریخچه را بررسی کند.


## DB-02/DB-05 — ورودی یکپارچه اجرای محلی
- اسکریپت `scripts/db02_db05_operational_sync.py` با dry-run پیش‌فرض افزوده شد.
- در حالت apply، ابتدا backup SQLite، سپس migrationهای معوق، ثبت منابع، تطبیق هویت TSETMC و دریافت تاریخچه روزانه برای ابزارهای فاقد تاریخچه اجرا می‌شود.
- نتیجه، خطاهای هر نماد، تعداد رکوردهای ذخیره‌شده، سلامت SQLite و FK check در یک گزارش JSON ثبت می‌شود.
- هیچ تقویم، timezone، نوع ابزار یا واحدی حدس زده نمی‌شود؛ اجرای واقعی همچنان نیازمند Termux و SQLite اصلی است.
