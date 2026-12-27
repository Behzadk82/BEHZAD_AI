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


## به‌روزرسانی وضعیت مراحل — 2026-12-27 (پس از ادغام PR #48 و #49)

مبنای این ثبت: main با commit `8ea776101d063ea1ef87a74f42fce3841db90c17`، CI نهایی push با run #397 و نتیجه SUCCESS، و خروجی واقعی پل Termux در Issue #39.

### 1. تغییرات ادغام‌شده و پذیرش گوشی
- PR #48، اصلاح محدوده parser ممیزی ۲۴۰ وظیفه، ادغام شد؛ merge commit: `c8e81f1a497cad4fb98ad8b296e2e76b1e4e3360`.
- PR #49، به‌روزرسانی الحاقی وضعیت اجرایی، ادغام شد؛ merge commit: `8ea776101d063ea1ef87a74f42fce3841db90c17`.
- CI مربوط به PRها پیش از ادغام موفق بود؛ CI شاخه main پس از ادغام نیز run #397 با conclusion=success پایان یافت.
- فرمان `sync_main` با شناسه `sync-after-pr48-pr49-20261227-01` موفق شد. HEAD گوشی و main برابر `8ea776101d063ea1ef87a74f42fce3841db90c17` شد.
- 3 فایل remote دریافت شد؛ 179 مسیر untracked حفظ شد؛ tracked changes=0؛ backup ref برابر `backup/bridge-v2-before-sync-20261226T235216Z`.
- SQLite باز یا تغییر داده نشد؛ تست Termux، migration، commit و push انجام نشد.

### 2. ممیزی ۲۴۰ وظیفه پس از sync
فرمان `audit_task_list` با شناسه `audit-240-after-pr48-20261227-02` پس از sync پاسخ داد:
- bytes=10048؛ SHA-256=`7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c`؛ تطبیق hash=TRUE.
- numbered_items=251؛ unique_ids=240؛ ids_1_to_240_complete=FALSE.
- canonical_promotion=NOT_PERFORMED؛ control_file_overwrite=NOT_PERFORMED.

این خروجی نشان می‌دهد پذیرش parser اصلاح‌شده روی فرایند فعال Termux هنوز اثبات نشده است؛ با وجود sync موفق، نتیجه runtime همچنان شمارش قدیمی 251 را گزارش کرده است. علت اجرایی هنوز تعیین نشده و نباید حدس زده شود. بنابراین اصلاح parser در GitHub از نظر CI تأیید شده، اما پذیرش دستگاهی آن باز است. فایل candidate از نظر محتوایی در GitHub به‌طور مستقل 240 وظیفه در بخش‌های 1 تا 18 دارد و 11 قاعده بخش 19 خارج از وظایف اصلی است؛ منشأ canonical همچنان تأییدنشده است.

### 3. تصویر عددی رجیستری قابلیت‌ها
بازخوانی مستقیم `PROJECT_CONTROL/CAPABILITY_REGISTRY.json` در main:
- تعداد قابلیت‌ها: 123.
- `canonical_task_mapping`: `NOT_ASSIGNED_PENDING_VERIFIED_CANONICAL_240_LIST`.
- وضعیت‌ها: 80 `CI_PASSED_AWAITING_DEVICE_ACCEPTANCE`؛ 15 `CI_PASSED_AWAITING_DEVICE_AND_REAL_SOURCE_ACCEPTANCE`؛ 10 `IMPLEMENTED_AWAITING_CI`؛ 6 `IMPLEMENTED_CI_PENDING`؛ 5 `FIXED_AWAITING_BATCH06_CI`؛ 5 `FIXED_AWAITING_BATCH07_CI`؛ 2 `IN_PROGRESS`.
- در نتیجه، 95 قابلیت CI-pass دارند اما پذیرش دستگاهی/منبع واقعی آن‌ها باز است؛ این وضعیت معادل تکمیل محصول نیست.
- توزیع فیلد stage: Stage 04=15؛ Stage 05=5؛ Stage 08=12؛ Stage 10=5؛ Stage 11=5؛ Stage 12=5؛ Stage 13=5؛ Stage 14=5؛ Stage 15=5؛ Stage 16=6؛ بدون stage صریح=55.
- رجیستری صراحتاً partial است؛ نبودن stage برای 55 مورد یا نبود رکورد برای یک مرحله، به‌تنهایی اثبات نبود قابلیت یا تکمیل آن مرحله نیست.

### 4. وضعیت به‌روزشده مراحل و گیت‌ها
| مرحله/حوزه | وضعیت قابل اثبات فعلی | گیت باز |
|---|---|---|
| Stage 01–03 | ارزیابی مرحله‌ای جدید انجام نشده | تطبیق قابلیت‌ها و شواهد مستقل با وظایف |
| Stage 04 | 15 قابلیت در رجیستری | پذیرش Termux و داده/منبع واقعی |
| Stage 05 | 5 قابلیت در رجیستری | پذیرش دستگاهی و شواهد عملیاتی |
| Stage 06–07 | شمارش صریح در رجیستری موجود نیست | بررسی اسناد و شواهد مرحله‌ای؛ عدم استنتاج از نبود رکورد |
| Stage 08 AI/ML | IN_PROGRESS؛ 12 قابلیت صریح | profiler read-only روی SQLite واقعی، پذیرش منبع/معنای داده، تعریف target معتبر و ارزیابی OOS؛ آموزش مدل تا رفع گیت‌ها مسدود |
| Stage 09 | گیت پذیرش Stage 08 باز است | شروع پذیرش پس از Stage 08 |
| Stage 10–12 | هرکدام 5 قابلیت در رجیستری | پذیرش Termux، feed واقعی و پیوندهای داده معتبر |
| Stage 13 ریسک | در رجیستری 5 قابلیت ثبت شده؛ اولویت اجرای مرحله‌ای حل‌نشده | تعارض با دستور قبلی حفظ Stage 13 برای فاز پایانی؛ تا رفع تعارض، مرحله به‌عنوان اجرای فعال اعلام نمی‌شود |
| Stage 14–15 | هرکدام 5 قابلیت؛ عمدتاً CI-pass/پذیرش دستگاهی باز | اجرای API/داشبورد و کنترل‌های امنیتی در محیط هدف |
| Stage 16 | 6 قابلیت؛ بسته‌ساز/نصب‌کننده در وضعیت CI pending در snapshot رجیستری | CI آخرین head هر قابلیت و preflight/نصب واقعی Termux؛ عدم اعمال خودکار |
| Stage 17–19 | ارزیابی جدید مستقلی در این نوبت انجام نشده | شواهد انتشار، گزارش، مستندات و پذیرش نهایی |

### 5. تصمیم اجرایی بعدی
1. حل اختلاف خروجی parser روی Termux: بررسی اینکه فرمان فعال واقعاً کدام فایل/نسخه پل را بارگذاری می‌کند و سپس اجرای مجدد audit با همان نسخه اصلاح‌شده؛ بدون حذف یا overwrite مسیرهای محلی.
2. حفظ وضعیت candidate و عدم ارتقای canonical تا اثبات منشأ معتبر و تطبیق کامل.
3. آغاز crosswalk صرفاً به‌عنوان نگاشت شواهد: وظیفه ← قابلیت ← فایل ← آزمون ← CI/device/source evidence؛ موارد فاقد تطبیق صریح با `UNMAPPED` ثبت شوند.
4. پس از crosswalk، به‌روزرسانی وضعیت مراحل بر اساس شواهد مستقل؛ نه صرفاً تعداد قابلیت‌ها یا وضعیت CI.

### 6. حفاظت
هیچ‌یک از 240 وظیفه تغییر، حذف، ادغام، خلاصه یا بازشماری نشده است. هیچ شناسه 241+ اضافه نشده است. SQLite، داده محلی، migrationها و 179 مسیر untracked دست‌نخورده‌اند.


## ممیزی Termux پس از جایگزینی پل — 2026-12-27

- نسخه فعال پل در Termux با نسخه مخزن تطبیق داده شد؛ SHA-256 هر دو فایل: `b3fcfd630f9780105e6347d9eb8c1d63e178c5b0a43919cf9f9de037572a7c3e`.
- پل با وضعیت `READY_V2` و allowlist شامل `status, git_snapshot, python_env, audit_task_list, sync_main` بالا آمد؛ `DATABASE_ACCESS=DISABLED` و `ARBITRARY_SHELL=DISABLED`.
- پاسخ واقعی `audit_task_list` با شناسه `audit-after-bridge-refresh-20261227-02`: مسیر کاندیدا همان `PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md`، bytes=10048، SHA-256=`7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c`، expected hash match=TRUE، numbered_items=240، unique_ids=240، ids_1_to_240_complete=TRUE.
- این نتیجه، اصلاح parser را در پل فعال Termux تأیید می‌کند. با این حال `canonical_promotion=NOT_PERFORMED` باقی می‌ماند؛ فایل همچنان Recovery Candidate است و منشأ canonical آن هنوز مستقلاً تثبیت نشده است.
- هیچ فهرست وظیفه‌ای تغییر، بازنویسی یا ارتقا به canonical نشده است. دیتابیس باز یا تغییر داده نشد.
- وضعیت گوشی و sync بعد از راه‌اندازی مجدد پل جداگانه ثبت می‌شوند؛ تا دریافت پاسخ آن‌ها، وضعیت HEAD/worktree پس از restart را حدس نمی‌زنیم.


## نگاشت شواهد ۲۴۰ وظیفه به رجیستری قابلیت‌ها — 2026-12-27

- فایل نگاشت تکمیلی: `PROJECT_CONTROL/240_TASK_CAPABILITY_EVIDENCE_CROSSWALK_20261227.md` و نسخه ماشینی JSON.
- منبع وظایف: Recovery Candidate با SHA-256 تأییدشده؛ 240 شماره یکتا از 1 تا 240 استخراج شد. منشأ canonical همچنان حل‌نشده است.
- رجیستری بررسی‌شده: 123 قابلیت.
- نگاشت‌های این مرحله صرفاً `PROVISIONAL_DOMAIN_MATCH_REQUIRES_TASK_LEVEL_ACCEPTANCE` هستند؛ به معنی تکمیل وظیفه نیستند. وظایف فاقد پیوند صریح `UNMAPPED_PENDING_EXPLICIT_EVIDENCE` باقی مانده‌اند.
- هیچ عنوان، شماره، ترتیب یا شرح وظیفه تغییر نکرده و وظیفه جدیدی ایجاد نشده است.
- وضعیت مراحل فقط با معیارهای مستقل دستگاه، منبع واقعی، DB و CI ارتقا می‌یابد؛ صرف وجود قابلیت یا CI موفق به‌تنهایی تکمیل محصول نیست.


## ماتریس اجرایی مراحل بر اساس رجیستری جاری — 2026-12-27

مبنای شمارش: `PROJECT_CONTROL/CAPABILITY_REGISTRY.json`، SHA=`f99a6e44f5a8dafa0819503ee4c32fb012114be2`، تعداد رکوردها=123. این ماتریس وضعیت کد/CI را از پذیرش دستگاه، منبع واقعی و عملیات جدا می‌کند.

### توزیع وضعیت قابلیت‌ها

- CI_PASSED_AWAITING_DEVICE_ACCEPTANCE: 80
- CI_PASSED_AWAITING_DEVICE_AND_REAL_SOURCE_ACCEPTANCE: 15
- FIXED_AWAITING_BATCH06_CI: 5
- FIXED_AWAITING_BATCH07_CI: 5
- IMPLEMENTED_AWAITING_CI: 10
- IMPLEMENTED_CI_PENDING: 6
- IN_PROGRESS: 2

### توزیع stage در رجیستری

- Stage 04: 15
- Stage 05: 5
- Stage 08: 12
- Stage 10: 5
- Stage 11: 5
- Stage 12: 5
- Stage 13: 5
- Stage 14: 5
- Stage 15: 5
- Stage 16: 6
- Stage UNSPECIFIED: 55

### وضعیت اجرایی مرحله‌ای

| مرحله | وضعیت فعلی | گیت/توضیح |
|---|---|---|
| 01–03 | NOT_REASSESSED_IN_THIS_PASS | Need canonical task-level evidence and current operational tests; no completion inferred. |
| 04 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 15 explicit capability records; Termux and authorized-source acceptance remain open. |
| 05 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 5 explicit capability records; device acceptance remains open. |
| 06–07 | NO_EXPLICIT_STAGE_ASSIGNMENT_IN_REGISTRY | Registry absence is not evidence of absence or completion; inspect source documents and tests. |
| 08 | IN_PROGRESS | 12 explicit stage records; dataset/source acceptance, real-source semantics, valid target/horizon, temporal OOS validation and device runtime remain gates. |
| 09 | DEPENDENT_ON_STAGE08_AND_REAL_SOURCE | Sentiment/source evidence and event alignment require authorized live-source acceptance. |
| 10 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 5 explicit records; real runtime/data acceptance remains open. |
| 11 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 5 explicit records; portfolio/industry source and device acceptance remain open. |
| 12 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 5 explicit records; strategy execution is research-only and device acceptance remains open. |
| 13 | RESERVED_FOR_FINAL_PHASE_CONFLICT_RECORDED | 5 virtual portfolio/paper simulation records exist; older directive reserves risk Stage 13 for final phase. Do not mark active or complete. |
| 14 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 5 observability records; API/dashboard deployment and Termux acceptance remain open. |
| 15 | CI_PASSED_AWAITING_DEVICE_ACCEPTANCE | 5 API security records; Termux deployment/security acceptance remains open. |
| 16 | IMPLEMENTED_CI_PENDING | 6 release/package records; latest CI and Termux dry-run/install evidence remain open. |
| 17–19 | NOT_REASSESSED_IN_THIS_PASS | Reporting and release records are partial; final documentation and operational acceptance are not proven. |

### ترتیب ادامه کار

1. Stage 04: پذیرش read-only روی Termux و منبع مجاز، بدون تغییر SQLite.
2. Stage 05: پذیرش کیفیت داده، canonicalization و feature snapshots روی داده معتبر.
3. Stage 08: تکمیل dataset/source acceptance و ارزیابی زمانی OOS؛ آموزش مدل تا رفع گیت‌ها مسدود می‌ماند.
4. Stage 09–12: پذیرش منابع sentiment/event، بک‌تست، تحلیل پرتفوی و استراتژی پژوهشی.
5. Stage 13: حفظ رزرو قبلی تا رفع تعارض دستور مرحله‌ای؛ قابلیت‌های virtual paper ثبت‌شده به‌تنهایی مجوز تغییر اولویت نیستند.
6. Stage 14–16: پذیرش observability، امنیت API و ابزار انتشار در Termux.
7. Stage 17–19: تکمیل مستندات، گزارش و پذیرش نهایی با شواهد عملیاتی.

هیچ مرحله‌ای صرفاً با تعداد قابلیت یا CI موفق، COMPLETED اعلام نمی‌شود. هیچ‌یک از 240 وظیفه تغییر نکرده است.
