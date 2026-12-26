# وضعیت مراحل — 2026-12-16

## آخرین شواهد عملیاتی DB-02/DB-05

گزارش عملیاتی `DB02_DB05_OPERATIONAL_SYNC_20261216T083419Z.json` (به مخزن منتقل و در همگام‌سازی رمزگذاری‌شده نیز پشتیبان‌گیری شد): DB-02 با 4,655 ابزار، 283 رجیستری جدید و 566 alias بدون ابهام اجرا شد. DB-05 در پایلوت 5 ابزار، 3,133 رکورد تاریخچه درج کرد؛ rejected=0، duplicates=0 و errors=0. Backup verification و SQLite integrity هر دو PASS و FK violations=0.

وضعیت DB-02 به‌روزرسانی شد: اجرای reconciliation روی SQLite اصلی موفق است؛ تکمیل لینک شرکت/ناشر و پذیرش هویت‌های فاقد شواهد همچنان باز است. DB-05: پایلوت عملیاتی PASS؛ پوشش کل ابزارها و کنترل کیفیت تاریخچه همچنان IN_PROGRESS. گزارش JSON عملیاتی اکنون در GitHub ثبت شده است؛ خود SQLite فقط در آرشیو رمزگذاری‌شده منتقل می‌شود.

## وضعیت اجرایی

| حوزه | وضعیت | شواهد / مانع |
|---|---|---|
| هسته مرکزی و SQLite gateway | CODE_VERIFIED | migration، backup، health check و آزمون‌ها |
| CI Python 3.11 | PASS | اجرای GitHub Actions |
| CI Python 3.12 | PASS | اجرای GitHub Actions |
| CI Python 3.13 | PASS | اجرای GitHub Actions؛ 549 passed، 3 skipped |
| DB-01 | PARTIALLY_ACCEPTED | integrity ok، FK violations=0؛ تکمیل عملیاتی هنوز اثبات نشده |
| DB-02 | IN_PROGRESS | reconciliation روی SQLite اصلی اجرا شد؛ migration 0033 و Database gateway در GitHub آزمون شدند؛ هویت‌ها provisional و issuer/company باز است؛ اعمال migration جدید روی گوشی در انتظار همگام‌سازی است |
| DB-03 | IN_PROGRESS | دریافت خام و provenance نیازمند تکمیل و آزمون منبع واقعی |
| DB-04 | IN_PROGRESS | 11,269 market_data_records در snapshot؛ 7,340 observation_time خالی در snapshot اولیه |
| DB-05 | IN_PROGRESS | پایلوت گوشی 5 ابزار و 3,133 رکورد؛ migration 0032 checkpoint قابل‌ادامه و عدم رد شدن نمادهای دارای تاریخچه جزئی در GitHub آزمون شده؛ اجرای کامل و پوشش SQLite گوشی هنوز تأیید نشده |
| Stage 8 AI/ML | IN_PROGRESS | بسته‌ها و آزمون کد موفق؛ SOURCE_ACCEPTANCE و INFRASTRUCTURE_ACCEPTANCE هنوز AWAITING |
| Stage 2–7 و 9–12، 14–19 | طبق وابستگی‌های سند مادر | هیچ‌کدام صرفاً بر اساس وجود فایل Completed نمی‌شوند |
| Stage 13 مدیریت ریسک | RESERVED_FOR_FINAL_PHASE | مطابق تصمیم مالک پروژه |
| فاز رمزارز | NOT_STARTED | پس از پذیرش بازار سرمایه ایران |

## قواعد وضعیت
- COMPLETED: فقط پس از آزمون یکپارچه و عملیاتی موفق با شواهد واقعی.
- IN_PROGRESS: کار کد/یکپارچه‌سازی یا آزمون هنوز ادامه دارد.
- AWAITING_SOURCE: منبع واقعی/معتبر موجود یا قابل دسترس نیست.
- AWAITING_DEVICE: آزمون نهایی نیازمند اجرای محلی روی SQLite/Termux است.
- FAILED: آزمون یا معیار پذیرش با شواهد شکست خورده است.

SQLite گوشی حفظ می‌شود؛ هر تغییر داده یا schema محلی نیازمند backup و migration کنترل‌شده است.


ورودی واحد اجرای محلی DB-02/DB-05: `scripts/db02_db05_operational_sync.py` (پیش‌فرض dry-run؛ تغییرات فقط با `--apply` و پس از backup).


## تغییرات GitHub در 2026-12-16

DB-05 به checkpoint پایدار برای دریافت تاریخچه هر ابزار ارتقا یافت (migration 0032). DB-02 جداول هویت را به migration مرکزی منتقل کرد (migration 0033) و سرویس را به Database gateway متصل کرد. آزمون‌های CI: 546 passed و 3 skipped در هر یک از Python 3.11، 3.12 و 3.13؛ build و smoke test داشبورد/API نیز PASS. این نتایج، آزمون کد و کانتینر هستند؛ نه آزمون داده زنده یا اجرای SQLite گوشی. SQLite محلی هنوز نیازمند sync و اجرای کنترل‌شده است.


## DB-03/DB-04 — ثبت داده جاری در کد مرکزی

در commit `ef71637c6ce7d3ef2e8b6dc9810761cbc8f23c7a` مسیر ذخیره market-watch و quote در `market_data_records` اضافه شد. فیلدهای canonical قیمت، حجم، ارزش و تعداد معاملات از aliasهای شناخته‌شده TSETMC استخراج می‌شوند؛ زمان مشاهده و واحد/ارز تا زمان تأیید منبع NULL/unknown می‌مانند. آزمون‌های CI برای هر سه نسخه Python: 548 passed و 3 skipped؛ dashboard/API و container smoke نیز PASS. این commit هنوز روی SQLite گوشی اعمال نشده است.

DB-05 commit `a5cc72e1` را به منبع TSETMC محدود می‌کند تا ابزارهای providerهای دیگر به endpoint نامرتبط ارسال نشوند؛ CI آن هنوز در حال اجراست.


CI نهایی commit `a5cc72e1`: هر سه نسخه Python، 549 passed و 3 skipped؛ build دو image، Compose validation و smoke test کانتینرها PASS. این نتیجه پذیرش منبع یا اجرای SQLite گوشی محسوب نمی‌شود.


## DB-06 — دریافت حقیقی/حقوقی و سهامداران
- کد GitHub اکنون client_type و shareholders را از TSETMC می‌گیرد و raw payload را در market_observations حفظ می‌کند.
- client_type فقط برای کلیدهای شناخته‌شده خرید/فروش حقیقی و حقوقی projection نسخه‌دار دارد؛ واحد پول/حجم تأیید نشده است.
- shareholder payload فعلاً raw_only است؛ مالکیت canonical بدون معنای معتبر کلیدهای منبع ساخته نمی‌شود.
- feed خالی/ناموفق به partial تبدیل می‌شود و در source_outcomes ثبت می‌شود.
- تست‌های مربوطه اضافه شده‌اند؛ تا مشاهده CI و اجرای منبع واقعی، DB-06 همچنان IN_PROGRESS است.


## DB-06 — نتیجه CI
- GitHub Actions run 125 برای commit `6cdbf6cf` با موفقیت کامل پایان یافت.
- Python 3.11، 3.12 و 3.13: compile و test suite PASS.
- ساخت image API و dashboard، اعتبارسنجی Compose و smoke test هر دو کانتینر PASS.
- این نتیجه آزمون کد است؛ داده زنده بازار و پوشش سهامداران هنوز پذیرش نشده‌اند.

## DB-07 — یکپارچه‌سازی دریافت پیوست‌های کدال
- مسیر collect_codal_search اکنون از fetch_codal_document_detail استفاده می‌کند.
- HTML و پیوست‌های مجاز PDF/XLS/XLSX به استخراج متصل شده‌اند؛ محتوای پیوست با SHA-256 نگهداری و extraction metadata در raw_json سند ثبت می‌شود.
- خطاهای پیوست به وضعیت partial گزارش می‌شوند.
- آزمون نگهداری metadata پیوست اضافه شده؛ نتیجه CI و اجرای منبع واقعی هنوز لازم است.

## همگام‌سازی دوطرفه — 2026-12-16

- همگام‌ساز Termux اکنون اجرای هم‌زمان را با flock مهار می‌کند؛ چرخه قبلی در صورت فعال بودن، اجرای دوم را بدون دست‌کاری فایل‌ها رد می‌کند.
- GitHub به موبایل: fetch/pull دوره‌ای هر ۵ دقیقه؛ موبایل به GitHub: commit/push کد و snapshot رمزگذاری‌شده SQLite و backupها.
- commitهای مرتبط: `1cd78fe13705be26b35141e739e9950fde8c9890`، `42d7687c5a85f4ae49591074a9c788606dba2b4c` و `1c5a40165bd28b7a7c70bb6ae8f9647d7f8f594b`.
- CI run `49804018427` برای تست قفل sync در انتظار نتیجه نهایی است.
- انتقال GitHub به موبایل هنگام خاموش/آفلاین بودن گوشی ممکن نیست؛ در اولین poll پس از آنلاین شدن دریافت می‌شود. restore دیتابیس فعال را overwrite نمی‌کند.

## مرز پذیرش DB-05

اجرای کامل دریافت تاریخچه روی گوشی با PID `9631` آغاز شده؛ نتیجه نهایی هنوز ارائه نشده است. DB-05 همچنان IN_PROGRESS/AWAITING_DEVICE است تا گزارش پایان، پوشش ابزارها، checkpointها و کیفیت داده واقعی تأیید شود.

## اصلاح وضعیت همگام‌سازی و DB-10 — 2026-12-16

- CI run `49804133285` (run 161) برای قفل تک‌نمونه‌ای همگام‌ساز با موفقیت پایان یافت؛ وضعیت قبلی «در انتظار» در بخش بالاتر تاریخی است و این نتیجه جدیدتر ملاک است.
- DB-10: اعتبارسنجی URL و DNS برای RSS/Atom و کنترل redirect به مقصدهای غیرعمومی در commit `866c7247bfb652a5794ec499d2aed5dfeb17c389` افزوده شد؛ تست‌های امنیتی در commit `7418581280f490d4773f2d56701c4838bebf8ece` اضافه/اصلاح شدند.
- CI run `49804942216` (run 162) در زمان ثبت این وضعیت در حال اجرای تست‌های Python 3.11/3.12/3.13 بود؛ تا نتیجه نهایی DB-10 code verification قطعی اعلام نمی‌شود.
- دریافت خبر واقعی، پوشش منابع، تأیید ناشر، اتصال خبر به نماد و تحلیل احساسات فارسی همچنان نیازمند آزمون منبع واقعی است؛ در نبود منبع/شواهد، وضعیت AWAITING_SOURCE باقی می‌ماند.

## DB-05 — checkpoint و CI نهایی، 2026-12-16

- شروع مجدد دریافت هر ابزار، زمان تکمیل قبلی را پاک می‌کند؛ ابزار ناقص یا interrupted در صف دریافت باقی می‌ماند.
- dry-run اکنون پوشش checkpoint را به تفکیک source و fetch profile گزارش می‌کند: total/completed/pending/percentage/status counts.
- تست‌ها تأیید می‌کنند تاریخچه جزئی به‌تنهایی تکمیل محسوب نمی‌شود و شروع مجدد checkpoint را به `in_progress` برمی‌گرداند.
- CI run `49809113351` (run 175)، commit `29a68a1a23567c67e858e0158d0ed644e0d16cbe`: Python 3.11/3.12/3.13 هرکدام 572 passed و 3 skipped؛ API/dashboard builds، Compose validation و container smoke tests همگی PASS.
- دریافت کامل روی گوشی همچنان نیازمند گزارش نهایی PID `9631` است؛ تا آن زمان DB-05 از نظر داده واقعی `IN_PROGRESS/AWAITING_DEVICE` می‌ماند.


## DB-11 — گسترش پوشش کدال در snapshot، 2026-12-16

- `database_quality_snapshot()` اکنون جداول استخراج‌شده کدال و رجیستری مفاهیم مالی را هم گزارش می‌کند.
- شاخص‌ها شامل تعداد صورت‌ها و ردیف‌ها، وضعیت استخراج، تاریخ/واحد مفقود، وضعیت نگاشت canonical و تعداد مفهوم‌ها/نگاشت‌ها است.
- این تغییر فقط گزارش read-only است؛ هیچ داده مالی یا نگاشت مفهومی را تغییر نمی‌دهد.
- آزمون regression به `tests/test_data.py` اضافه شد؛ نتیجه CI این تغییر پس از تکمیل run ثبت می‌شود.


## مرجع وضعیت به‌روز — 2026-12-24

برای آخرین وضعیت قابل اتکا، آخرین commitهای کد، شواهد CI، وضعیت Stage 08، وضعیت DB-02 تا DB-07 و گام اجرایی بعدی، به `PROJECT_CONTROL/CURRENT_EXECUTION_STATE.md` مراجعه کنید. محتوای بالاتر این فایل مربوط به تاریخ‌های قبلی و سابقه است؛ آن را بدون مقایسه با مرجع جاری، وضعیت امروز تلقی نکنید. هیچ‌یک از commitهای GitHub جایگزین آزمون روی SQLite واقعی Termux نیستند.
