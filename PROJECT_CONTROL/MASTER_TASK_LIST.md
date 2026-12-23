# فهرست کنترل اصلی — 2026-12-16

## شواهد اجرای SQLite اصلی در 2026-12-16 08:34 UTC

- DB-02: reconciliation روی 4,655 ابزار؛ 283 رجیستری جدید؛ 566 alias درج‌شده؛ بدون تعارض/ابهام؛ backup و سلامت SQLite تأیید.
- DB-05: پایلوت تاریخچه برای 5 ابزار؛ 3,133 رکورد درج‌شده؛ rejected=0، duplicates=0، errors=0؛ integrity=ok و FK violations=0.
- DB-02 از حالت «اجرای محلی باز است» خارج شد، اما پذیرش کامل هویت و لینک issuer/company همچنان باز است.
- DB-05 همچنان IN_PROGRESS است تا پوشش 4,655 ابزار، کیفیت و عمق تاریخچه، تاریخ‌های مفقود و بازیابی داده روی SQLite اصلی بررسی شود.
- منبع شواهد: `PROJECT_CONTROL/DB_AUDITS/DB02_DB05_OPERATIONAL_SYNC_20261216T083419Z.json` (اکنون در GitHub ثبت شده؛ SQLite فقط در آرشیو رمزگذاری‌شده نگهداری می‌شود).

| شناسه | وظیفه | وضعیت |
|---|---|---|
| CORE-001 | ساختار مرکزی پروژه | CODE_VERIFIED |
| CORE-002 | تنظیمات مرکزی پروژه | CODE_VERIFIED |
| DB-001 | پایگاه داده واحد SQLite | CODE_VERIFIED؛ پذیرش محلی مستقل لازم است |
| DB-002 | migration و checksum | CODE_VERIFIED |
| DB-003 | پشتیبان‌گیری و health check | CODE_VERIFIED؛ restore عملیاتی باید جداگانه اثبات شود |
| TEST-001 | آزمون‌های CI | PASS؛ Python 3.11/3.12/3.13؛ 549 passed، 3 skipped در هر نسخه |
| TERMUX-001 | اجرای نهایی روی Termux و SQLite واقعی | AWAITING_DEVICE |
| DB-01 | پذیرش جامع زیرساخت و حفاظت | PARTIALLY_ACCEPTED |
| DB-02 | تطبیق هویت 4,655 ابزار | IN_PROGRESS؛ reconciliation محلی PASS؛ migration 0033 و اتصال سرویس به Database مرکزی در GitHub؛ هویت‌ها provisional و لینک issuer/company و راستی‌آزمایی مستقل باز است |
| DB-03 | دریافت خام، ذخیره، provenance و replay | IN_PROGRESS؛ market-watch و quote اکنون مسیر ذخیره canonical در market_data_records دارند؛ اجرای نسخه جدید روی SQLite اصلی در انتظار sync است |
| DB-04 | داده جاری بازار و صحت‌سنجی | IN_PROGRESS؛ نگاشت محافظه‌کارانه quote/market-watch اضافه شد؛ واحد، ارز و زمان مشاهده عمداً تأییدنشده می‌مانند |
| DB-05 | تاریخچه بازار | IN_PROGRESS؛ پایلوت 5 ابزار/3,133 رکورد؛ migration 0032 checkpoint پایدار و دریافت قابل‌ادامه برای نمادهای دارای تاریخچه جزئی؛ اجرای کامل روی SQLite اصلی هنوز تأیید نشده است |
| DB-06 | حقیقی/حقوقی و سهامداران | CODE_TESTED؛ دریافت خام و projection محدود client_type؛ CI سه نسخه و کانتینرها PASS؛ پذیرش منبع زنده، واحدها و canonical ownership باز است |
| DB-07 | اسناد کدال | CODE_IN_PROGRESS؛ جستجو/استخراج HTML و پیوند پیوست PDF/XLS/XLSX به ingestion متصل شد؛ CI این تغییر در انتظار است؛ اجرای منبع واقعی باز است |
| DB-08 | صورت‌های مالی ساختاریافته | IN_PROGRESS |
| DB-09 | رویدادها، شاخص‌ها و مرجع | IN_PROGRESS |
| DB-10 | اخبار، مشتقات و داده تخصصی | AWAITING_SOURCE برحسب feed |
| DB-11 | کیفیت و آزمون جامع | IN_PROGRESS |
| STAGE-08 | AI/ML | IN_PROGRESS؛ 549 آزمون، dashboard/API build و container smoke PASS؛ پذیرش منبع و استقرار واقعی باز |
| STAGE-13 | مدیریت ریسک | RESERVED_FOR_FINAL_PHASE |
| CRYPTO-001 | فاز رمزارز مبتنی بر CMC | NOT_STARTED؛ پس از پذیرش بازار ایران |

## کنترل‌های غیرقابل‌مذاکره
- داده مصنوعی بازار ممنوع؛ داده فاقد منبع واقعی با AWAITING_SOURCE مشخص شود.
- شناسه ابزار، شرکت، ISIN، واحد و زمان مشاهده بدون شواهد معتبر ساخته نشود.
- SQLite فعلی حفظ شود؛ قبل از هر migration محلی backup گرفته شود.
- جدول یا فایل خالی به‌تنهایی معیار تکمیل نیست.
- تکمیل هر یک از 19 مرحله نیازمند تست واحد، یکپارچه، داده واقعی، ثبت provenance و آزمون عملیاتی است.
- ترتیب اجرای 11 بسته DB و 19 مرحله اصلی مطابق سند مادر حفظ شود.


## تغییرات کد تأییدشده در GitHub — 2026-12-16

- DB-05: migration 0032 و checkpoint مستقل هر ابزار/منبع/پروفایل endpoint؛ تاریخچه جزئی دیگر به‌اشتباه تکمیل فرض نمی‌شود؛ اجرای قطع‌شده قابل ادامه است. پارامتر top در پروفایل checkpoint ثبت می‌شود و ردیف‌های malformed حذف خاموش نمی‌شوند.
- DB-02: migration 0033 مالکیت جداول هویت را به زنجیره migration مرکزی منتقل کرد؛ سرویس هویت از درگاه Database استفاده می‌کند و schema ad hoc نمی‌سازد.
- GitHub Actions روی Python 3.11/3.12/3.13: در هر نسخه 546 passed و 3 skipped؛ build داشبورد و API، اعتبارسنجی Compose و smoke test کانتینرها PASS.
- این تغییرات هنوز روی SQLite گوشی اعمال نشده‌اند؛ وضعیت اجرای محلی AWAITING_DEVICE است. داده گوشی دست‌نخورده باقی می‌ماند تا پس از تثبیت کد، همگام‌سازی کنترل‌شده انجام شود.


## پیشرفت کد داده جاری — 2026-12-16

- Commit `ef71637c6ce7d3ef2e8b6dc9810761cbc8f23c7a`: ذخیره payload خام و نگاشت canonical داده market-watch و quote در `market_data_records`؛ زمان مشاهده و واحد/ارز بدون شواهد حدس زده نمی‌شوند؛ hash محتوا از درج تکراری جلوگیری می‌کند.
- آزمون CI این commit: Python 3.11/3.12/3.13 هرکدام 548 passed و 3 skipped؛ build داشبورد و API و smoke test کانتینرها PASS.
- Commit بعدی `a5cc72e1` دریافت تاریخچه را به ابزارهای متعلق به منبع TSETMC محدود کرد؛ اجرای CI این commit در زمان ثبت این وضعیت در انتظار نتیجه است.
- تغییرات GitHub هنوز روی SQLite گوشی اجرا نشده‌اند؛ داده محلی دست‌نخورده است.


## نتیجه نهایی CI برای اصلاحات داده جاری — 2026-12-16

Commit `a5cc72e1edfcebd33e7d434206ceaebf60e62e60`: Python 3.11/3.12/3.13 هرکدام 549 passed و 3 skipped؛ API image، dashboard image، Compose validation و container smoke test همگی PASS. دریافت تاریخچه DB-05 فقط ابزارهای منبع TSETMC را هدف می‌گیرد.


## DB-06 — پیشرفت کد در GitHub
- `src/data/service.py`: دریافت client_type و shareholders اکنون نتیجه persistence مستقل دارد؛ payload خام در market_observations حفظ می‌شود.
- کلیدهای خرید/فروش حقیقی و حقوقی با normalization نسخه‌دار استخراج می‌شوند؛ واحد حجم/ارزش و ارز unknown باقی می‌ماند.
- shareholder payload فعلاً raw_only است؛ canonical owner identity، تعداد/درصد و تاریخ اعتبار تا بررسی کلیدهای واقعی منبع ساخته نمی‌شود.
- پاسخ خالی یا خطای feed باعث وضعیت partial می‌شود، نه success کاذب.
- آزمون‌های regression برای provenance، projection و empty-feed اضافه شدند؛ پذیرش CI این commit هنوز باید ثبت شود.


## DB-06/DB-07 — تغییرات اخیر GitHub
- DB-06 commit `53524743`: دریافت client_type/shareholders و کنترل پاسخ خالی در کد. GitHub Actions run 125 با موفقیت کامل در Python 3.11/3.12/3.13، ساخت API/dashboard و smoke test کانتینرها PASS شد.
- DB-07 commit `11c21fa2`: مسیر جستجوی Codal اکنون از همان fetch/extraction pipeline سند استفاده می‌کند؛ پیوندهای PDF/XLS/XLSX قابل دریافت، hash و extraction هستند و نتیجه/خطای پیوست در raw_json همان سند ذخیره می‌شود.
- شناسه استخراج سند از TracingNo/letter_code استفاده می‌کند؛ CompanyCode به‌تنهایی دیگر به‌عنوان شناسه یک نامه استفاده نمی‌شود.
- آزمون regression برای نگهداری metadata پیوست اضافه شده است؛ CI این تغییر هنوز در حال اجراست.
- هیچ‌یک از این موارد جایگزین پذیرش عملیاتی با اسناد واقعی کدال نیست.

## همگام‌سازی خودکار دوطرفه — 2026-12-16

- Commit `1cd78fe13705be26b35141e739e9950fde8c9890`: قفل تک‌نمونه‌ای flock به همگام‌ساز افزوده شد تا دو poller هم‌زمان روی فایل‌های پروژه عملیات نکنند.
- Commit `42d7687c5a85f4ae49591074a9c788606dba2b4c`: قرارداد انتقال دوطرفه و محدودیت‌های واقعی Termux/GitHub مستند شد.
- Commit `1c5a40165bd28b7a7c70bb6ae8f9647d7f8f594b`: آزمون قفل هم‌زمانی به تست‌های موجود همگام‌ساز افزوده شد؛ تست‌های امنیت انتقال و SQLite backup قبلی حفظ شده‌اند.
- چرخه Termux هر ۵ دقیقه remote را دریافت و تغییرات محلی را push می‌کند؛ snapshot کامل رمزگذاری‌شده شامل SQLite و backupهاست. فایل plaintext دیتابیس به Git عادی وارد نمی‌شود.
- اجرای GitHub Actions برای commit آزمون `1c5a40165bd28b7a7c70bb6ae8f9647d7f8f594b` با شناسه `49804018427` ایجاد شده و در زمان ثبت این وضعیت هنوز نتیجه نهایی نداشت.
- محدودیت: گوشی خاموش/آفلاین از GitHub فرمان بیدارباش دریافت نمی‌کند؛ pull در اولین چرخه پس از آنلاین شدن انجام می‌شود. SQLite دو مسیر replication هم‌زمان نیست؛ snapshot رمزگذاری‌شده انتقال نسخه سازگار است.

## DB-05 و اجرای تاریخچه کامل

- اجرای کامل تاریخچه در Termux با PID `9631` شروع شده است؛ گزارش نهایی/لاگ پایان هنوز در این گفتگو دریافت نشده و DB-05 پوشش کامل اعلام نمی‌شود.
- معیار پذیرش همچنان تعداد ابزارهای واجد شرایط، checkpoint هر ابزار، رکوردهای ناقص/ردشده، بازه تاریخ منبع و کنترل تقویم معتبر است؛ تعداد رکورد درج‌شده به‌تنهایی کافی نیست.


## به‌روزرسانی وضعیت و تحویل — 2026-12-24

مرجع واحد وضعیت اجرایی و گام بعدی: `PROJECT_CONTROL/CURRENT_EXECUTION_STATE.md`. این فایل پس از بازبینی مستقیم مخزن main در 2026-12-24 ایجاد شد. آخرین commit مشاهده‌شده `6510990764338d37b8fcb5936d04a18d0a4550a8` (2026-12-22) است؛ CI آن موفق است و اصلاح معنای high/low داده TSETMC را شامل می‌شود. commit قبلی `1d37bb63a7f23d1ce1803fd4f6404d7e546fa612` پروفایل read-only تاریخچه روزانه را به Stage 08 افزوده و CI آن نیز موفق است.

این commitها به‌خودی‌خود پذیرش Termux/SQLite گوشی محسوب نمی‌شوند. Stage 08 همچنان IN_PROGRESS است؛ گزارش دستگاهی قبلی 0 observation و SOURCE_ACCEPTANCE=AWAITING_SOURCE / INFRASTRUCTURE_ACCEPTANCE=AWAITING_INFRASTRUCTURE نشان می‌دهد و باید پس از اجرای profiler جدید روی SQLite واقعی به‌روز شود. DB-02، DB-04 و DB-05 نیز طبق شواهد بخش CURRENT_EXECUTION_STATE در وضعیت IN_PROGRESS باقی می‌مانند تا اجرای محلی و پوشش واقعی تأیید شود.

اولویت اجرایی پس از Stage 08: همگام‌سازی کنترل‌شده کد در Termux بدون overwrite کردن SQLite، اجرای read-only profiler جدید Stage 08، اجرای dry-run برای DB-04، و استخراج وضعیت checkpoint/پوشش DB-05. جزئیات و ترتیب دقیق در فایل CURRENT_EXECUTION_STATE ثبت شده است. این به‌روزرسانی جایگزین شناسه‌ها یا ترتیب master roadmap نیست.
