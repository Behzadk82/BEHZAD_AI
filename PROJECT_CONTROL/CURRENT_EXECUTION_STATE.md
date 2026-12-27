# وضعیت اجرایی واحد BEHZAD_AI
آخرین بازبینی مستقیم مخزن: 2026-12-24
Repository: https://github.com/Behzadk82/BEHZAD_AI
Branch: main

> این فایل نقطه شروع واحد برای ادامه کار پس از قطع یا بسته‌شدن گفتگو است. نقشه راه و شناسه وظایف همچنان در `PROJECT_CONTROL/MASTER_TASK_LIST.md` مرجع‌اند؛ این فایل فقط آخرین وضعیت قابل اثبات و گام بعدی را ثبت می‌کند. گزارش‌های قدیمی‌تر، سوابق تاریخی هستند و نباید بدون بررسی تاریخ و شواهد به‌عنوان وضعیت فعلی تفسیر شوند.

## 1. آخرین وضعیت GitHub که در 2026-12-24 مستقیماً بررسی شد

- آخرین commit روی main هنگام بازبینی: `6510990764338d37b8fcb5936d04a18d0a4550a8`، تاریخ 2026-12-22 10:09:47 UTC.
- تغییر: اصلاح معنای فیلدهای high/low در داده market-watch؛ مقادیر `pMax/pMin` دیگر به‌عنوان سقف/کف معامله‌شده پذیرفته نمی‌شوند؛ نسخه normalization به `tsetmc_quote_alias_v2` ارتقا یافته و آزمون‌های regression اضافه شده‌اند.
- CI این commit: `BEHZAD_AI CI`، completed / success.
- commit قبلی: `1d37bb63a7f23d1ce1803fd4f6404d7e546fa612`، تاریخ 2026-12-22 09:57:28 UTC؛ پروفایل read-only داده تاریخچه روزانه منبع‌محور به Stage 08 افزوده شد؛ CI آن نیز completed / success.
- این commitها با حساب GitHub مالک مخزن ثبت شده‌اند؛ در این بازبینی هیچ تغییر کدی به نام عامل دستیار ادعا نمی‌شود.

## 2. Stage 08 — AI/ML

- وضعیت رسمی: IN_PROGRESS، نه Completed.
- آخرین گزارش اجرایی ثبت‌شده `PROJECT_CONTROL/STAGE08_SOURCE_READINESS_REPORT.json` مربوط به 2026-12-14 است: 28 آزمون PASS؛ observation_count=0؛ SOURCE_ACCEPTANCE=AWAITING_SOURCE؛ INFRASTRUCTURE_ACCEPTANCE=AWAITING_INFRASTRUCTURE.
- commit مورخ 2026-12-22 پروفایل‌گر را توسعه داده تا علاوه بر `market_observations`، جدول `market_history_records` را نیز بدون نوشتن در DB و بدون استنتاج تقویم بررسی کند.
- گزارش 2026-12-14 قبل از این تغییر است؛ بنابراین وضعیت جدید داده‌های تاریخچه هنوز با اجرای نسخه جدید روی SQLite واقعی Termux اثبات نشده است.
- معیار ادامه: اجرای profiler جدید روی DB واقعی، بررسی گروه‌های منبع/تقویم/پوشش فیلدها، تعیین feature/target فقط با تأیید معنایی و زمانی، سپس ارزیابی out-of-sample. داده مصنوعی ممنوع است.

## 3. پایگاه داده و داده بازار — اولویت جاری پس از Stage 08

### DB-02 — هویت ابزارها
- گزارش عملیاتی گوشی در 2026-12-16: 4,655 ابزار بررسی؛ 283 رجیستری جدید؛ 566 alias ثبت‌شده؛ بدون تعارض/ابهام در آن اجرا.
- وضعیت همچنان IN_PROGRESS؛ هویت‌های provisional، پیوند issuer/company و پذیرش مستقل هنوز باز است.
- اجرای migrationهای جدید GitHub روی SQLite گوشی باید با sync کنترل‌شده و backup اثبات شود.

### DB-03 — دریافت خام و provenance
- کد GitHub برای ذخیره canonical داده market-watch و quote در مسیر مرکزی توسعه یافته است.
- اجرای نسخه نهایی روی SQLite اصلی و پذیرش منبع واقعی همچنان نیازمند گزارش Termux است.

### DB-04 — داده جاری بازار
- snapshot تشخیصی مورخ 2026-12-16 در `PROJECT_CONTROL/PHASE_STATUS.md`: تعداد 11,269 رکورد market_data_records و 7,340 رکورد با observation_time خالی گزارش شده بود.
- commit مورخ 2026-12-22 اصلاح مهمی در معنای high/low اعمال کرده و CI آن موفق است.
- واحد قیمت، واحد حجم، ارز، تعدیل و زمان مشاهده نباید بدون قرارداد معتبر منبع حدس زده شوند.
- `db04_current_market_data.py` به‌طور پیش‌فرض dry-run است؛ حالت apply باید فقط پس از بررسی خروجی dry-run و تأیید backup اجرا شود.

### DB-05 — تاریخچه بازار
- شواهد گوشی در 2026-12-16: پایلوت 5 ابزار و 3,133 رکورد؛ rejected=0، duplicates=0، errors=0.
- اجرای کامل تاریخچه قبلاً با PID ثبت شده بود، اما گزارش نهایی پوشش کامل در اسناد بررسی‌شده موجود نبود.
- وضعیت IN_PROGRESS / AWAITING_DEVICE تا دریافت گزارش نهایی checkpoint، پوشش ابزارهای واجد شرایط، بازه زمانی، داده‌های ناقص و تقویم منبع.

### سایر حوزه‌های DB
- DB-06: کد دریافت client_type/shareholders وجود دارد؛ پذیرش منبع زنده، واحدها و معنای مالکیت همچنان باز است.
- DB-07: مسیر جستجو و استخراج پیوست‌های Codal به pipeline متصل شده؛ اجرای واقعی اسناد و نتیجه CI/پذیرش منبع باید جداگانه اثبات شود.
- DB-08 تا DB-11: طبق سند مادر و وابستگی‌ها؛ از روی وجود فایل یا installer تکمیل اعلام نشوند.

## 4. گام بعدی واحد — بدون ممیزی تکراری

1. در Termux فقط کد را از main همگام کنید؛ فایل SQLite محلی را با Git جایگزین یا overwrite نکنید.
2. پیش از هر تغییر DB، backup مستقل بگیرید و سلامت backup را بررسی کنید.
3. روی SQLite واقعی، profiler جدید Stage 08 را به‌صورت read-only اجرا و گزارش کامل آن را ثبت کنید؛ این کار روشن می‌کند داده روزانه در `market_history_records` وجود دارد یا خیر.
4. `db04_current_market_data.py` را ابتدا فقط در حالت dry-run اجرا کنید؛ خروجی دریافت‌شده، ثبت‌شده، تکراری و ردشده را بررسی کنید. هنوز `--apply` اجرا نشود مگر اینکه پیش‌شرط‌ها و backup تأیید شده باشند.
5. وضعیت checkpoint و پوشش DB-05 را از SQLite واقعی استخراج کنید؛ فقط پس از گزارش پایان، وضعیت آن تغییر کند.
6. بر مبنای همین خروجی‌ها، شکاف داده سهام و DB-01 تا DB-07 را اصلاح و تست یکپارچه اجرا کنید. پس از هر اجرای واقعی، همین فایل و اسناد وضعیت به‌روز شوند.

## 5. مرزهای غیرقابل‌مذاکره

- SQLite گوشی منبع داده عملیاتی فعلی است و باید حفظ شود.
- هیچ migration یا نوشتن روی DB بدون backup و مسیر rollback کنترل‌شده.
- هیچ داده مصنوعی بازار؛ فقدان منبع واقعی = AWAITING_SOURCE.
- هیچ مرحله‌ای صرفاً با وجود کد، فایل، installer یا تست واحد Completed نمی‌شود.
- Stage 13 طبق تصمیم مالک برای انتهای برنامه محفوظ است.
- پس از Stage 08، اولویت اجرای جاری تکمیل/آزمون DB و رفع شکاف داده بازار ایران است؛ از شروع دوباره ممیزی‌های عمومی و تکراری خودداری شود.

## 6. گزارش تحویل جلسه بعد

در شروع هر ادامه کار:
1. ابتدا همین فایل و سپس `PROJECT_CONTROL/MASTER_TASK_LIST.md` خوانده شود.
2. آخرین commit و آخرین گزارش عملیاتی بررسی شود.
3. فقط یک گام بعدی از بخش 4 اجرا شود.
4. بعد از هر اقدام، نتیجه، فایل گزارش، commit و مانع بعدی در همین فایل ثبت شود.


## تغییرات ثبت‌شده در این بازبینی — 2026-12-24

برای رفع گسست تحویل، اسناد زیر مستقیماً در GitHub به‌روز شدند:
- `PROJECT_CONTROL/CURRENT_EXECUTION_STATE.md` — commit `07892824fb8d14c4c1c82f03509fa005e5894073` (ایجاد مرجع واحد وضعیت).
- `docs/HANDOVER.md` — commit `9f724a2494064f01fdaa5580a359783a93526687` (تبدیل تحویل به نقطه شروع واحد).
- `PROJECT_CONTROL/MASTER_TASK_LIST.md` — commit `a13f47372bbe13bd32a39bd3fae4bd9613ccf32b` (ثبت آخرین وضعیت قابل اثبات و گام بعدی).
- `PROJECT_CONTROL/PHASE_STATUS.md` — commit `453b616266006e527fb14431a77c578af3063b26` (ارجاع از سابقه وضعیت به مرجع جاری).
- `docs/PROJECT_STATUS.md` — commit `f12252c66817f5fab62a915c40221bff8ea02f45` (ارجاع از سابقه وضعیت به مرجع جاری).

این تغییرات مستندسازی و تحویل هستند؛ آن‌ها را با اجرای کد، تست Termux یا به‌روزرسانی SQLite اشتباه نگیرید. کار عملیاتی بعدی همچنان نیازمند sync کنترل‌شده روی گوشی و گزارش اجرای واقعی است.

## به‌روزرسانی اجرایی — 2026-12-25 (شاخه مستقل Stage 08)

این بخش وضعیت تغییرات انجام‌شده روی شاخه `agent/stage08-readonly-profiler` را ثبت می‌کند؛ هنوز به معنی ادغام در `main` یا پذیرش روی Termux نیست.

- PR مرتبط: https://github.com/Behzadk82/BEHZAD_AI/pull/5
- تغییر کد در `src/ai_ecosystem/source_readiness.py`: پروفایل کامل پوشش ستون‌های OHLCV، value، trade_count، price_unit، volume_unit، currency، source_calendar، quality_status، adjustment_status و JSONها؛ به‌علاوه توزیع وضعیت کیفیت و تعدیل.
- پوشش ستون‌ها بر اساس تمام ردیف‌های `market_history_records` محاسبه می‌شود؛ نمونه‌گیری محدود فقط برای تحلیل گروه‌ها و فیلدهای عددی payload استفاده می‌شود.
- تغییر آزمون در `tests/test_stage08_source_readiness.py`: بررسی coverage واقعی، توزیع quality/adjustment و ثابت ماندن بایت‌های SQLite پس از profiling.
- مستند `docs/PHASE08_SOURCE_READINESS.md` به‌روزرسانی شد تا خروجی‌های جدید و فرمان CLI فعلی را توضیح دهد.
- commitهای شاخه در این نوبت: `2f184782cf088e1ecbee506521606b69b8276826`، `8c72a7f4dcf53528093ab4d0a6d749ed391cb922` و `1ac5a2302e9561a84d1d05497bc62b55ffc78886`.
- وضعیت تست پس از این تغییرات: منتظر GitHub Actions برای commit نهایی شاخه؛ تا زمان دریافت نتیجه، NOT_RUN/CI_PENDING محسوب می‌شود.
- وضعیت Termux و SQLite دستگاه: NOT_RUN در این نشست؛ هیچ پایگاه داده‌ای باز یا تغییر داده نشده است.
- پذیرش داده و آموزش مدل: همچنان AWAITING_REAL_SOURCE_MAPPING_AND_TRAINING؛ هیچ feature یا target خودکار انتخاب نشده است.

### گام بعدی
1. دریافت نتیجه GitHub Actions برای آخرین commit شاخه.
2. در صورت PASS، اجرای فرمان profiler روی Termux با مسیر واقعی DB و ذخیره گزارش بیرون از SQLite.
3. بررسی گزارش واقعی و سپس اصلاحات بعدی DB-02 تا DB-05؛ هیچ migration یا apply بدون backup و تأیید صریح انجام نشود.



## بسته ارتقای هماهنگ پنج‌بخشی — 2026-12-25

این بسته روی همان شاخه مستقل PR #5 ثبت شد و پنج لایه مرتبط را به‌صورت هماهنگ بهبود می‌دهد:

1. **Database Gateway:** سرویس قرارداد داده بازار به درگاه مرکزی SQLite متصل شد؛ ساخت DB و اجرای DDL از سازنده سرویس حذف شد.
2. **هویت پایدار ابزار:** اعتبارسنجی وجود instrument ابتدا رجیستری `instrument_identity_registry` را بررسی می‌کند و سپس به جدول سازگاری قدیمی رجوع می‌کند؛ هیچ شناسه‌ای ساخته یا حدس زده نمی‌شود.
3. **قرارداد و کیفیت داده:** ساختار source registry، contract records و audit log در migration افزایشی `0034_market_data_contract_registry.sql` ثبت شد.
4. **پایداری ingest:** مسیر ذخیره قرارداد بازار فقط از اتصال مرکزی استفاده می‌کند و اجرای migration را به ابزار مهاجرت جداگانه واگذار می‌کند.
5. **AI/ML و جلوگیری از leakage:** `chronological_holdout` امکان gap/purge بین train و test دارد و ردیف‌های gap را از هر دو مجموعه حذف و صریحاً گزارش می‌کند.

فایل‌های تغییر یافته:
- `src/core/market_data_contracts.py`
- `database/schema/0034_market_data_contract_registry.sql`
- `tests/test_market_data_contracts.py`
- `src/ai_ecosystem/evaluation/splits.py`
- `tests/test_temporal_splits.py`

آزمون‌های جدید اضافه شده‌اند؛ نتیجه CI برای آخرین commit هنوز دریافت نشده و تا آن زمان `CI_PENDING` است. اجرای Termux و SQLite دستگاه `NOT_RUN` است. migration شماره 0034 فقط در مخزن ثبت شده و روی پایگاه عملیاتی اجرا نشده است. هیچ داده خامی جابه‌جا یا حذف نشده و فهرست مادر 240 وظیفه تغییر نکرده است.

آخرین commit این بسته: `f8e16bcd435a54e66deb06ca40f378fec416c05a`.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۲ — 2026-12-25

این بسته روی شاخه مستقل `agent/coordinated-batch-02` و بر مبنای سرشاخه بسته قبلی ثبت شده است. پنج حوزه محصول به‌صورت هم‌زمان اصلاح شده‌اند:

1. **دریافت داده:** `JsonHttpClient` اکنون سقف پاسخ قابل‌تنظیم دارد؛ اندازه اعلام‌شده پیش از خواندن و اندازه واقعی پس از خواندن کنترل می‌شود.
2. **داده بنیادی کدال:** عملیات ثبت/اعمال نگاشت مفاهیم از `Database` مرکزی استفاده می‌کند؛ حل نگاشت در حالت read-only اجرا می‌شود.
3. **اندیکاتورها:** ورودی‌ها و پارامترها باید mapping باشند، timeframe خالی رد می‌شود، خروجی بولی/غیرعددی/غیرمتناهی رد و مقادیر عددی به float نرمال می‌شوند.
4. **AI/ML:** `train_chronological` پارامتر purge gap را دریافت و gap indices را همراه گزارش split برمی‌گرداند.
5. **API و داشبورد:** خروجی `GET /models` با قرارداد مورد انتظار داشبورد هماهنگ شد؛ پاسخ نامعتبر API در فرانت‌اند دیگر به فهرست خالیِ ظاهراً موفق تبدیل نمی‌شود؛ ورودی پیش‌بینی از نظر تعداد، شکل و مقادیر غیرمتناهی کنترل می‌شود.

آزمون‌های regression جدید:
- `tests/test_data_http.py`
- `tests/test_ai_workflow_gap.py`
- `tests/test_stage08_api_dashboard_contract.py`
- توسعه `tests/test_stage01_codal_concept_mapping.py`
- توسعه `tests/test_indicators.py`

نتیجه آزمون‌ها تا دریافت GitHub Actions هنوز `CI_PENDING` است؛ اجرای محلی/Termux `NOT_RUN`. این تغییرات هیچ migration را اجرا نکرده و به SQLite عملیاتی دست نزده‌اند. فهرست مادر 240 وظیفه تغییر نکرده است.

شاخه: `agent/coordinated-batch-02`
وضعیت: کدنویسی ثبت شده؛ منتظر CI و بازبینی.


### تکمیل اتصال API پایدار و داشبورد در بسته ۲

در بازبینی مسیر واقعی استقرار مشخص شد Docker از `src.ai_ecosystem.serving.project_app:app` استفاده می‌کند، نه از اپ اختیاری حافظه‌ای `serving.app`. بنابراین مسیر واقعی نیز اصلاح شد:

- `Stage08ProjectIntegration` برای inventory و بارگذاری dataset از `execute_readonly` استفاده می‌کند.
- `dashboard_snapshot` اکنون فقط query خواندنی اجرا می‌کند، limit را به بازه 1..500 محدود می‌کند و آخرین رکورد monitoring هر مدل را با query محدود برمی‌گرداند.
- endpoint سلامت API پایدار از `read_only_health_check` استفاده می‌کند و صریحاً اعلام می‌کند integrity scan انجام نشده است.
- gap به `train_from_market_observations` نیز منتقل شد؛ بنابراین از مسیر یکپارچه Stage08 قابل تنظیم است.
- آزمون‌های جدید این مسیر را با پایگاه موقت و کنترل عدم استفاده از query نوشتنی پوشش می‌دهند.

این تکمیل نیز فقط در کد/آزمون مخزن است؛ پایگاه عملیاتی یا دستگاه اجرا نشده است.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۳ — 2026-12-25

این بسته پنج لایه بنیادی/ارزش‌گذاری/ریسک/پرتفوی را با هم ارتقا می‌دهد:

1. **دوره‌های مالی و زمان انتشار:** تاریخ‌های دوره با قالب دقیق ISO اعتبارسنجی می‌شوند؛ زمان انتشار و دریافت باید timezone صریح داشته باشند و بر مبنای UTC مقایسه شوند، نه مقایسه رشته‌ای.
2. **استخراج صورت‌های مالی:** اندازه فایل، حجم بازشده XLSX، تعداد ردیف‌ها و تعداد صفحات PDF سقف قابل تنظیم دارند؛ ارجاع shared-string نامعتبر نیز رد می‌شود.
3. **ارزش‌گذاری و peer selection:** پارامترهای انتخاب peer اعتبارسنجی می‌شوند؛ multiple غیرعددی یا نامعتبر باعث توقف کل peer set نمی‌شود و با دلیل مشخص در excluded ثبت می‌شود.
4. **ریسک:** ورودی‌های بولی و غیرمتناهی رد می‌شوند؛ شواهد باید شناسه متنی معتبر باشند؛ تاریخچه ارزیابی از مسیر read-only خوانده می‌شود و JSON غیرمتناهی ذخیره نمی‌شود.
5. **تحلیل پرتفوی:** سری‌های بازده، وزن‌ها، exposureها و annualization factor از نظر finite بودن و قیود simplex کنترل می‌شوند؛ وزن منفی و مقادیر بولی پذیرفته نمی‌شوند.

آزمون‌های regression در فایل‌های موجود مراحل 04، 05، 13 و 14 توسعه یافته‌اند. CI برای سرشاخه این بسته پس از ایجاد PR اجرا می‌شود؛ تا دریافت نتیجه `CI_PENDING` و اجرای Termux `NOT_RUN` است. هیچ migration یا پایگاه عملیاتی اجرا نشده و master list 240 وظیفه تغییر نکرده است.

شاخه: `agent/coordinated-batch-03`.


### نتیجه CI بسته‌های قبلی

- بسته هماهنگ شماره ۲، commit `52d9d7e33471f06b9076dbe15c652355732dbc3f`: همه کنترل‌های Python 3.11/3.12/3.13، ساخت داشبورد، ساخت API/داشبورد کانتینری، Compose و smoke test موفق شدند. Run: `51690142838`.
- بسته هماهنگ شماره ۳، commit `9734b2c0df7d91a366d8b64b275a1bafc7e96f88`: همه کنترل‌های Python 3.11/3.12/3.13، ساخت داشبورد، ساخت API/داشبورد کانتینری، Compose و smoke test موفق شدند. Run: `51690517916`.
- این نتایج مربوط به همان SHAهای ذکرشده‌اند؛ اجرای بسته شماره ۴ هنوز انجام نشده است.
- اجرای Termux و پذیرش روی SQLite دستگاه همچنان `NOT_RUN` است.

## بسته ارتقای هماهنگ پنج‌بخشی شماره ۴ — 2026-12-25

1. **کیفیت داده احساسات/منابع:** timestampهای observed_at باید timezone داشته باشند؛ تاریخ‌های میدانی ISO هستند؛ sample size و stale_after_days کنترل عددی سخت‌گیرانه دارند؛ snapshot پوشش منابع از اتصال read-only استفاده می‌کند.
2. **تحلیل صنعت:** ورودی‌های بولی و غیرمتناهی در سنجه‌های فروش، ظرفیت، قیمت‌گذاری، HHI و peer metrics رد می‌شوند.
3. **رویدادها:** زمان رویداد و زمان اندازه‌گیری واکنش باید timezone داشته باشند و به UTC نرمال می‌شوند؛ تاریخچه و تقویم رویداد read-only هستند.
4. **پرووننس گزارش:** رکوردهای منبع ساختارمندند و timestampهای دریافت/زمان داده باید timezone داشته باشند؛ رکورد خراب به‌صورت issue گزارش می‌شود.
5. **مخزن گزارش و زمان‌بندی:** جست‌وجوی نسخه و برنامه‌های سررسید read-only است؛ timezone نامعتبر و زمان اجرای بدون timezone رد می‌شود؛ زمان‌های schedule به UTC نرمال می‌شوند.

آزمون‌های جدید/تکمیلی در مراحل 09، 11، 12 و 19 اضافه شده‌اند. CI بسته ۴ پس از ایجاد PR اجرا می‌شود. هیچ پایگاه عملیاتی یا migration اجرا نشده و master list 240 وظیفه تغییر نکرده است.

شاخه: `agent/coordinated-batch-04`.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۵ — 2026-12-25

این بسته پنج لایه مکمل مدل و تحلیل بازار را با هم ارتقا می‌دهد:

1. **معیارهای ارزیابی AI/ML:** ورودی‌های بولی، غیرعددی و غیرمتناهی رد می‌شوند؛ MAE، RMSE، MAPE و R² با قواعد روشن و رفتار مشخص در مخرج صفر محاسبه می‌شوند.
2. **تشخیص Drift:** محاسبه PSI، mean shift و آستانه‌های هشدار/بحرانی با کنترل نمونه، عدد و threshold انجام می‌شود.
3. **پایش سلامت مدل:** نبود داده خطا/تأخیر با وضعیت `awaiting_metrics` گزارش می‌شود و به‌اشتباه سلامت مدل اعلام نمی‌شود؛ نرخ خطا و latency محدود و finite هستند.
4. **ریزساختار بازار:** مقادیر قیمت، حجم، سفارش و معامله، بولی یا غیرمتناهی پذیرفته نمی‌شوند؛ TWAP زمان‌وزن‌دار با timestampهای timezone-aware و پوشش کامل پنجره محاسبه می‌شود.
5. **لایه سرویس و تاریخچه بازار:** timestampها به UTC نرمال می‌شوند؛ history فقط read-only است؛ limitها integer و محدود هستند و ورودی معامله با نوع عددی معتبر کنترل می‌شود.

آزمون‌های این بسته:
- `tests/test_stage08_unified.py`
- `tests/test_stage10_microstructure.py`

این شاخه از سرشاخه اصلاح‌شده بسته چهارم ساخته شده تا تغییرات پنج‌گانه به‌صورت تجمعی CI شوند. خطای قبلی بسته چهارم نیز در همین شاخه اصلاح شده است: import تابع finite در تحلیل صنعت و fixtureهای آزمون برای observed_at با timezone صریح. CI یکپارچه این شاخه در انتظار اجرا/نتیجه است. Termux/device `NOT_RUN`، پایگاه عملیاتی `NOT_OPENED` و migration `0034` همچنان `NOT_APPLIED` است.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۶ — 2026-12-25

این بسته پنج قرارداد AI/ML را به‌صورت هماهنگ سخت‌گیرانه‌تر می‌کند:

1. **Feature Screening:** ماتریس ویژگی باید مستطیلی، عددی و finite باشد؛ مقدار boolean، NaN و infinity رد می‌شوند؛ thresholdها نیز اعتبارسنجی می‌شوند.
2. **Feature Importance:** اهمیت ویژگی و ضرایب مدل از نظر نوع، finite بودن، عدم منفی بودن importance، تعداد و یکتایی نام ویژگی‌ها کنترل می‌شوند.
3. **Dataset Fingerprint:** fingerprint فقط از ماتریس عددی معتبر و labelهای JSON-serializable ساخته می‌شود؛ تبدیل ضمنی object به رشته و hash کردن NaN/Infinity حذف شده است؛ ترتیب کلیدهای object در hash پایدار است.
4. **Model Card:** نوع task، نام/نسخه مدل، SHA-256 dataset، نام‌های یکتا و غیرخالی feature، پارامترها، محیط، محدودیت‌ها و random_seed اعتبارسنجی می‌شوند.
5. **Market Regime Diagnostics:** returns، window، حد trend و حد volatility از نظر عددی، finite بودن و قیود دامنه بررسی می‌شوند؛ تشخیص regime همچنان قاعده‌محور و توضیح‌پذیر است، نه پیش‌بینی قطعی.

آزمون جدید:
- `tests/test_stage08_ml_contracts.py`

این بسته هیچ منبع داده واقعی یا پایگاه عملیاتی را فراخوانی نمی‌کند و مدل را train نمی‌کند. CI شاخه مستقل در انتظار اجراست؛ Termux/device `NOT_RUN`.


### نتایج CI تکمیلی تا این commit

- بسته ۴ پس از اصلاح namespace و timezone fixtures، در commit `4f381c46bafa63b84d4807dbf147185b1a910ffd` موفق شد: Python 3.11/3.12/3.13، ساخت داشبورد و ساخت تصویر API پایدار همگی PASS. Run: `51691468570`.
- اجرای یکپارچه بسته ۵ در SHA اولیه `e9db3334d3ce882a3c03763e7bbd318aad5c4997` فقط به‌دلیل import سراسری pytest در تست اشتراکی Stage08 شکست خورد؛ آزمون‌ها کد runtime را در آن run خطادار گزارش نکردند. import در بسته ۶ اصلاح شد.
- CI بسته ۶ برای SHA `258fba16addbda1801b1d044ec0c0d8702f8c56d` در حال اجرا بود؛ سپس اصلاح import با commit `c6a39ddafdee4974ff10e29e1e34eaf533e162d3` ثبت شد و باید روی آخرین SHA دوباره تأیید شود.
- هیچ‌یک از این نتایج به معنی پذیرش داده واقعی، اجرای Termux یا تأیید migration نیست.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۷ — 2026-12-25

این بسته یک مسیر اجرایی AI/ML پژوهشی را از داده کندلی استاندارد تا inference کنترل‌شده اضافه می‌کند:

1. **مهندسی ویژگی بازار:** محاسبه causal بازده، فاصله از میانگین متحرک، نوسان تحقق‌یافته، z-score حجم، دامنه کندل و موقعیت قیمت بسته‌شدن؛ فقط داده‌های همان زمان و گذشته استفاده می‌شوند.
2. **ساخت Dataset نظارت‌شده:** ساخت برچسب بازده آینده با افق قابل تنظیم؛ قیمت آینده فقط در target مصرف می‌شود و هرگز وارد feature نمی‌شود؛ timestamp، منبع، شناسه ابزار و مبنای تعدیل حفظ می‌شوند.
3. **خط لوله آموزش پژوهشی:** اتصال ساخت dataset به آموزش زمانی موجود؛ purge gap خودکار حداقل برابر horizon است؛ مدل با معیارهای OOS و Model Card ثبت نتیجه می‌کند.
4. **چرخه عمر مدل:** ثبت candidate فقط با Model Card و ارزیابی خارج از نمونه معتبر؛ ارتقا به research serving فقط با تأیید صریح اپراتور.
5. **سرویس inference:** کنترل تطابق دقیق نام/ترتیب ویژگی‌ها، رد boolean/NaN/Infinity و سرویس‌دهی فقط به مدل تأییدشده برای کاربرد پژوهشی.

فایل‌های اصلی:
- `src/ai_ecosystem/features/engineering.py`
- `src/ai_ecosystem/datasets.py`
- `src/ai_ecosystem/research_pipeline.py`
- `src/ai_ecosystem/serving/registry.py`
- `src/ai_ecosystem/serving/prediction.py`
- `tests/test_stage08_research_pipeline.py`
- `docs/CROSS_LAYER_BATCH_07.md`

در همین بسته دو نقص CI قبلی بسته ششم در کد واقعی اصلاح شد: تبدیل ناخواسته رشته به ردیف کاراکتری در Feature Screening/Fingerprint و ناسازگاری متن خطای مقدار غیرمتناهی. CI سرشاخه بسته هفتم هنوز باید نتیجه دهد. هیچ داده واقعی به مدل داده نشده است؛ تست‌ها فقط از fixture مصنوعی استفاده می‌کنند.
  
پایگاه عملیاتی `NOT_OPENED`، migration `NOT_APPLIED`، داده خام `NOT_MOVED_OR_DELETED`، سفارش واقعی `NOT_SUPPORTED`، Termux/device `NOT_RUN`. فهرست مادر ۲۴۰ وظیفه تغییر نکرده است.

شاخه: `agent/coordinated-batch-07`.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۸ — 2026-12-25

این بسته پنج لایه بنیادی و تکنیکال را به‌صورت عملیاتی در کد ارتقا می‌دهد:

1. **محاسبات بنیادی:** رد ورودی boolean و غیرمتناهی، کنترل overflow نسبت‌ها و حفظ null در صورت نبود مخرج معتبر.
2. **قابلیت مقایسه همتاها:** مقایسه ارز، دوره و تناوب گزارش؛ در صورت وجود، واحد، مقیاس و وضعیت تعدیل نیز کنترل می‌شوند.
3. **پرووننس سنجه بنیادی:** اعتبارسنجی JSON متناهی، شناسه اسناد/ردیف‌ها، جلوگیری از شناسه تکراری و هش قطعی SHA-256.
4. **موتور اندیکاتور:** کنترل boolean، دوره‌های نامعتبر، multiplier نامتناهی، حجم منفی و روابط نامعتبر OHLC.
5. **اتصال داده کندلی به اندیکاتورها:** snapshot نقطه‌ای از SMA/EMA/RSI/MACD/ATR/Bollinger/OBV/ADL/Stochastic/ROC/Support-Resistance همراه با شناسه ابزار، منبع، timestamp، price basis و input hash؛ بدون سیگنال یا سفارش.

فایل‌های اصلی:
- `src/fundamentals/analysis.py`
- `src/fundamentals/provenance.py`
- `src/indicators/engine.py`
- `src/indicators/market_data_adapter.py`
- `tests/test_stage08_fundamental_indicator_integration.py`
- `docs/CROSS_LAYER_BATCH_08.md`

CI این بسته پس از ایجاد PR اجرا می‌شود. هیچ داده عملیاتی یا منبع بیرونی فراخوانی نشده است. پایگاه عملیاتی `NOT_OPENED`، migration `NOT_APPLIED`، Termux/device `NOT_RUN` و master list 240 وظیفه بدون تغییر است.

شاخه: `agent/coordinated-batch-08`.


### پذیرش CI بسته هفتم

بسته هفتم در SHA `2d5b55f301280aad7987b8eceab10a267a9e1491` با موفقیت کامل CI شد:
- Python 3.11: PASS
- Python 3.12: PASS
- Python 3.13: PASS
- ساخت تصویر API پایدار: PASS
- ساخت داشبورد: PASS
- GitHub Actions Run: `51693032896`

این نتیجه پذیرش کد و آزمون‌های CI است؛ به‌تنهایی پذیرش داده واقعی یا اجرای Termux را ثابت نمی‌کند.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۹ — 2026-12-25

این بسته پنج قابلیت داده‌محور را به پروژه اضافه می‌کند:

1. **نرمال‌سازی مالی:** تبدیل scale با حفظ currency/unit و دریافت زمان انتشار و دریافت؛ تبدیل ارز انجام نمی‌شود.
2. **انتخاب Point-in-Time:** حذف رکوردهایی که در زمان as-of هنوز در دسترس نبوده‌اند؛ انتخاب آخرین نسخه/اصلاحیه و گزارش تعارض نسخه‌های هم‌زمان.
3. **ویژگی بنیادی Point-in-Time:** ساخت featureهای بنیادی بر اساس آخرین دوره قابل دسترس، همراه با source/document/row lineage و کنترل تازگی.
4. **مطالعه رویداد زمان‌محور:** اتصال event به اولین مشاهده بازار در یا پس از زمان رویداد، محاسبه abnormal return و CAR، و اعلام پنجره ناقص یا رویداد بدون مشاهده بعدی.
5. **گزارش پژوهشی یکپارچه:** تجمیع snapshot تکنیکال، ویژگی بنیادی، ارزیابی OOS و event study برای یک instrument و زمان مشخص؛ داده ناقص یا هویت ناسازگار حذف پنهانی نمی‌شود.

فایل‌های اصلی:
- `src/fundamentals/normalization.py`
- `src/fundamentals/point_in_time.py`
- `src/market_intelligence/event_study.py`
- `src/reporting/research_bundle.py`
- `tests/test_stage08_pit_research_reporting.py`
- `docs/CROSS_LAYER_BATCH_09.md`

CI این بسته پس از ایجاد PR اجرا می‌شود. هیچ داده واقعی یا پایگاه عملیاتی استفاده نشده است. Termux/device `NOT_RUN`، migration `NOT_APPLIED`، سفارش واقعی `NOT_SUPPORTED` و master list 240 وظیفه تغییر نکرده است.

شاخه: `agent/coordinated-batch-09`.


### پذیرش CI بسته هشتم

بسته هشتم در SHA `8c4abd6c56bf54896ff5f0e45828b44dfd92c8cc` با موفقیت کامل CI شد:
- Python 3.11: PASS
- Python 3.12: PASS
- Python 3.13: PASS
- ساخت تصویر API پایدار: PASS
- ساخت داشبورد: PASS
- GitHub Actions Run: `51693390459`

این پذیرش مربوط به کد بسته هشتم در SHA مشخص‌شده است؛ اجرای Termux و پذیرش داده واقعی جداگانه باقی می‌ماند.


## بسته ارتقای هماهنگ پنج‌بخشی شماره ۱۰ — 2026-12-25

این بسته مسیر بنیادی و تکنیکال را مستقیماً به آموزش و توضیح‌پذیری مدل متصل می‌کند:

1. **Dataset ترکیبی بازار/بنیادی:** featureهای OHLCV با داده بنیادی point-in-time در timestamp هر کندل ادغام می‌شوند؛ فقط ستون‌هایی نگه داشته می‌شوند که در همه نمونه‌ها موجودند؛ هیچ forward-fill/backfill/imputation انجام نمی‌شود.
2. **آموزش ترکیبی:** آموزش مدل روی dataset ترکیبی با split زمانی و purge gap حداقل برابر horizon هدف؛ Model Card و OOS metrics و source document lineage حفظ می‌شوند.
3. **توضیح‌پذیری مدل:** اهمیت کلی ویژگی یا قدر مطلق ضرایب نرمال می‌شود و شاخص تمرکز اهمیت گزارش می‌شود؛ خروجی صریحاً غیرعلّی معرفی می‌شود.
4. **Inference توضیح‌پذیر:** خروجی سرویس مدل علاوه بر prediction، global feature importance را برمی‌گرداند؛ در صورت نبود قابلیت مدل، وضعیت unavailable ثبت می‌شود.
5. **گزارش پژوهشی:** بخش model explainability به گزارش یکپارچه اضافه شده و تفسیر بدون محدودیت non-causal پذیرفته نمی‌شود.

فایل‌های اصلی:
- `src/ai_ecosystem/datasets.py`
- `src/ai_ecosystem/research_pipeline.py`
- `src/ai_ecosystem/explainability.py`
- `src/ai_ecosystem/serving/prediction.py`
- `src/reporting/research_bundle.py`
- `tests/test_stage08_hybrid_research.py`
- `docs/CROSS_LAYER_BATCH_10.md`

CI این بسته پس از ایجاد PR اجرا می‌شود. هیچ داده واقعی یا پایگاه عملیاتی استفاده نشده است. Termux/device `NOT_RUN`، migration `NOT_APPLIED`، سفارش واقعی `NOT_SUPPORTED` و master list 240 وظیفه تغییر نکرده است.

شاخه: `agent/coordinated-batch-10`.


### پذیرش CI بسته نهم

بسته نهم در SHA `e34f0bb599fd45b5ba4591d7b77fec49761ff009` با موفقیت کامل CI شد:
- Python 3.11: PASS
- Python 3.12: PASS
- Python 3.13: PASS
- ساخت تصویر API پایدار: PASS
- ساخت داشبورد: PASS
- GitHub Actions Run: `51693789061`

این نتیجه مربوط به بسته نهم و SHA مشخص‌شده است؛ اجرای Termux و پذیرش داده واقعی جداگانه باقی می‌ماند.


## Batch 11 — unified cross-layer research orchestration (2026-12-25)

- Branch: agent/coordinated-batch-11; base: Batch 10 head b0cd845ea78af50eba42b13fe2abc589a2ae14b0.
- Implemented: strict stable-identity/time/as-of input gate; unified market-indicator and point-in-time fundamental orchestration; optional event-study and OOS model/explainability sections; SHA-256 input lineage manifest; versioned read-only JSON response contract.
- Central integration: existing src/core/orchestrator.py delegates to src/core/research_orchestration.py; no second orchestrator was created.
- Tests added: tests/test_stage08_unified_research_orchestration.py. CI result: PENDING at commit preparation.
- API: POST /research/snapshot is implemented in src/ai_ecosystem/serving/project_app.py; it computes in memory and returns the versioned read-only response envelope.
- Dashboard: frontend/src/ResearchSnapshotPanel.tsx is mounted from frontend/src/main.tsx; it is Persian RTL, accepts caller-supplied JSON and renders report coverage, sections, limitations and execution-safety metadata.
- Operational SQLite: DATABASE_OPENED=NO; DATABASE_MODIFIED=NO; migration NOT_APPLIED. No operational database was opened, created, migrated or modified.
- Real sources/model training: NOT_RUN. Termux/device: NOT_RUN. Order execution: NOT_SUPPORTED.
- Canonical PROJECT_CONTROL/MASTER_TASK_LIST.md: NOT_MODIFIED.


## Batch 12 — research model lifecycle, calibration and monitoring

- Branch: agent/coordinated-batch-12; cumulative base: agent/coordinated-batch-11.
- Area 1: candidate/baseline release gates compare same dataset hash/task, chronological holdout, leakage guard, target-horizon purge gap, OOS sample count, finite metrics, explicit source authorization and verified model artifact SHA-256.
- Area 2: walk-forward fold metric aggregation reports per-fold values, mean, population dispersion, min/max; aggregation does not decide promotion.
- Area 3: probability calibration computes Brier score, reliability bins and ECE; threshold diagnostics accept explicit operator cutoffs only and do not optimize thresholds.
- Area 4: feature monitoring computes per-feature PSI/standardized mean shift, requires matching feature sets and timezone-aware timestamps, and persists through the existing central artifact service.
- Area 5: API routes and dashboard adapter expose lifecycle state, candidate assessment, approval-token-gated promotion/rollback, feature drift records and release-gate details.
- Tests added: tests/test_stage08_model_lifecycle.py and tests/test_stage08_calibration_monitoring_batch12.py. CI: PENDING exact latest SHA.
- Operational SQLite: DATABASE_OPENED=NO; DATABASE_MODIFIED=NO. No migration applied. No live market source or production model training run.
- Termux/device and dashboard deployment: NOT_RUN. Real order submission: NOT_SUPPORTED.
- Canonical PROJECT_CONTROL/MASTER_TASK_LIST.md: NOT_MODIFIED; its exact blob SHA is checked separately against the base branch.
- Docs: docs/CROSS_LAYER_BATCH_12.md.


## Batch 13 — dataset acceptance, manifest and temporal integrity

- Branch: agent/coordinated-batch-13; cumulative base: agent/coordinated-batch-12.
- Area 1: strict research dataset acceptance for stable instrument identity, source IDs, unique feature schema, finite X/y, aware feature/target timestamps, chronological target alignment and dataset fingerprint.
- Area 2: source authorization, source-calendar verification and price-basis verification are independent required evidence flags; missing evidence blocks training/promotion.
- Area 3: deterministic SHA-256 dataset manifest records schema, source lineage, target definition/horizon, price basis, time coverage and acceptance evidence.
- Area 4: horizon-purged holdout and expanding walk-forward wrappers require purge gap >= target horizon.
- Area 5: in-memory POST /research/dataset-acceptance API and Persian RTL dashboard panel display acceptance status, blockers and manifest.
- Tests: tests/test_stage08_dataset_acceptance_batch13.py added; CI pending.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Real sources NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 14 — raw capture, staging, quarantine and replay

- Branch: agent/coordinated-batch-14; cumulative base: agent/coordinated-batch-13.
- Area 1: raw source envelope captures source ID, sanitized endpoint, timezone-aware fetch time, HTTP/content metadata, redacted request parameters, bounded response size, payload hash and envelope-integrity hash.
- Area 2: explicit versioned field mapping stages source-native records into canonical instrument/time/OHLCV/unit/currency fields.
- Area 3: invalid records are retained in quarantine with reason codes; missing units/currency/adjustment metadata remains unknown and produces warnings.
- Area 4: deterministic offline replay verifies payload and envelope hashes; durable writes require an injected existing MarketDataContractService; per-record idempotent outcomes and partial batches are explicit.
- Area 5: in-memory POST /data/stage-preview API and Persian RTL staging panel expose accepted/quarantined counts and reason codes.
- Tests: tests/test_data_ingestion_pipeline_batch14.py added. CI PASS on exact Batch 14 head ff7ffabbd151e955cdb855c706808230fdf2f4d3; GitHub Actions run 51724877684 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live provider requests NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 15 — source governance and acquisition readiness

- Branch: agent/coordinated-batch-15; cumulative base: agent/coordinated-batch-14.
- Area 1: conservative source catalog with official/unofficial state, supported domains, allowlisted HTTPS hosts, freshness SLA and bounded budgets. TSETMC/Codal default to unofficial and awaiting review.
- Area 2: fail-closed permission policy requires authorization reference, reviewed terms, explicit operator approval, domain support and acknowledgement for unofficial sources.
- Area 3: source health from recorded observations only: success rate, p50 latency, last success and freshness.
- Area 4: deterministic per-cycle/per-source request, retry, byte and record budgets.
- Area 5: GET /data/source-catalog and POST /data/source-readiness APIs plus Persian RTL dashboard panel.
- Tests: tests/test_source_governance_batch15.py added. CI PASS on exact Batch 15 head 5b62e95586589ff343c6530daa2aba421a43fe0c; GitHub Actions run 51725550696 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live source requests NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 16 — acquisition control, checkpoints and reconciliation

- Branch: agent/coordinated-batch-16; cumulative base: agent/coordinated-batch-15.
- Area 1: versioned process-local checkpoints with compare-and-swap, monotonic sequence/time, payload hash and idempotent same-sequence behavior. Not durable.
- Area 2: bounded retry decision logic for transient/permanent HTTP failures, attempt ceiling, exponential delay and capped Retry-After. No retries executed automatically.
- Area 3: deterministic source schedule from timezone-aware last-attempt times and source minimum intervals; due-source cap and deferred list.
- Area 4: reconciliation equations for capture/staging/quarantine and staged/persisted/duplicate/failed/not-attempted counts.
- Area 5: read-only POST /data/acquisition-control-plan API and Persian RTL control panel.
- Tests: tests/test_acquisition_control_batch16.py added. CI PASS on corrected Batch 16 head 2e4d00a41eff9c1883955fc515b840c06a6e1eca; GitHub Actions run 51726273152 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live sources NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 17 — data quality, financial canonicalization and point-in-time features

- Branch: agent/coordinated-batch-17; cumulative base: agent/coordinated-batch-16-ci.
- Area 1: multi-dimensional quality profile for completeness, numeric validity, timestamps, lineage, duplicate identity/time keys, chronology and freshness; invalid rows remain quarantined.
- Area 2: explicit financial value normalization for currency/unit/scale/period and published/received/processed times; no FX conversion; availability is latest relevant timestamp.
- Area 3: immutable versioned feature schema hashes; additive feature changes allowed, feature removal/type/unit changes rejected.
- Area 4: point-in-time feature snapshots use explicit availability times, exclude future records, quarantine naive timestamps and block same-time conflicting values; no imputation.
- Area 5: process-local feature store with schema/snapshot hash checks and as-of query; read-only quality-profile and feature-snapshot APIs plus Persian RTL dashboard panel.
- Tests: tests/test_feature_data_quality_batch17.py added. CI PASS on corrected Batch 17 head f1d303b0f5e96b6784f3334e0850f2261361248d; GitHub Actions run 51727361831 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live data NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 18 — research backtesting and explicit corporate-action handling

- Branch: agent/coordinated-batch-18; cumulative base: agent/coordinated-batch-17-ci.
- Area 1: synchronized long-only research backtest; signals at bar t execute at next bar open; signals without a complete next-bar return interval are rejected.
- Area 2: explicit fee/slippage/impact bps and turnover-based transaction cost accounting.
- Area 3: corporate-action adjustment requires action ID, factor, source reference, publication/receipt/processing availability, coverage confirmation and explicit factor convention; volume adjustment remains not performed.
- Area 4: performance/risk report includes NAV, total/annualized return, volatility, max drawdown, costs, trade count, risk metrics and aligned benchmark comparison.
- Area 5: in-memory POST /backtest/research-preview API and Persian RTL research backtest panel.
- Tests: tests/test_research_backtesting_batch18.py added. CI PASS on corrected Batch 18 head 9b2f57dfa8a59f6d3e4040a95fefbbde09dafcbc; GitHub Actions run 51728170520 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live data NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 19 — portfolio risk governance and stress testing

- Branch: agent/coordinated-batch-19; cumulative base: agent/coordinated-batch-18-ci2.
- Area 1: sample covariance with explicit diagonal shrinkage and symmetry/positive-semidefinite validation.
- Area 2: marginal/component portfolio risk contributions with reconciliation to total volatility.
- Area 3: deterministic long-only risk-budget allocation with bounded-simplex weight constraints and convergence diagnostics.
- Area 4: maximum asset/group exposure constraints and deterministic per-asset stress scenarios with P&L attribution.
- Area 5: in-memory POST /portfolio/research-risk-preview API and Persian RTL panel.
- Tests: tests/test_portfolio_research_risk_batch19.py added. CI PASS on corrected Batch 19 head 350b8b0e2ad1484b36a46d987d6e9e2b28388695; GitHub Actions run 51728763033 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live market data NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 20 — research strategy signals, portfolio weights and attribution

- Branch: agent/coordinated-batch-20; cumulative base: agent/coordinated-batch-19-ci.
- Area 1: strict strategy signal contract with stable instrument/model identity, model version, dataset and feature-schema hashes, generated/available timestamps and confidence.
- Area 2: long-only hysteresis rule engine with entry/exit thresholds, maximum active positions, per-asset cap and explicit cash residual.
- Area 3: chronological strategy-weight to next-bar backtest adapter; weights must sum to 1 including cash.
- Area 4: strategy/model contribution attribution using prior available snapshots and strictly chronological asset returns.
- Area 5: in-memory POST /strategy/research-preview API and Persian RTL strategy panel.
- Tests: tests/test_strategy_pipeline_batch20.py added. CI PASS on Batch 20 head b7ebb1cb63944cb19fe52e48b4c410ad24273d2c; GitHub Actions run 51729272165 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live market data NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 21 — virtual paper portfolio and simulated fills

- Branch: agent/coordinated-batch-21; cumulative base: agent/coordinated-batch-20.
- Area 1: process-local virtual cash/position ledger with append-only SHA-256 chain, payload-aware idempotency and replay.
- Area 2: next-bar virtual fill simulation with explicit signal/execution timestamps, caller-supplied prices, fee/slippage, sell-first/buy-second preflight and atomic block before writes.
- Area 3: long-only risk gates for maximum position weight, minimum cash reserve, turnover and post-cost portfolio weights.
- Area 4: independent ledger replay, cash/position reconciliation and tamper detection.
- Area 5: ephemeral POST /paper-trading/virtual-simulation API and Persian RTL panel.
- Tests: tests/test_virtual_paper_trading_batch21.py added. CI PASS on corrected Batch 21 head b23da144a508d75cca89e1b133f0d242d1bbdcb4; GitHub Actions run 51730287687 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. External accounts NOT_ACCESSED. Live data NOT_RUN. Termux/device NOT_RUN. Real orders NOT_SUPPORTED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 22 — observability, readiness and alert evaluation

- Branch: agent/coordinated-batch-22; cumulative base: agent/coordinated-batch-21-ci.
- Area 1: structured operational event envelope with recursive secret redaction, trace ID, timestamp, severity and content hash.
- Area 2: thread-safe process-local counters, gauges and histograms with finite-value, label-sensitivity and cardinality guards.
- Area 3: readiness aggregation for required components, with missing/unavailable/degraded status and redacted details.
- Area 4: declarative threshold alert evaluation with NO_DATA/FIRING/OK states; notification delivery disabled.
- Area 5: in-memory observability preview/metric APIs and Persian RTL panel.
- Tests: tests/test_observability_batch22.py added. Python 3.11/3.12/3.13 tests PASS on head dee77544a577527060628ce0db66fe11102ddbd1; API image and dashboard build still IN_PROGRESS in run 51730752880.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live data NOT_RUN. Termux/device NOT_RUN. External notifications NOT_SENT.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 23 — API security hardening

- Branch: agent/coordinated-batch-23; cumulative base: agent/coordinated-batch-22.
- Area 1: bounded process-local sliding-window rate limiter; only SHA-256 caller identity hashes are stored.
- Area 2: request Content-Length validation and configurable 2 MB body ceiling.
- Area 3: safe response headers including nosniff, frame denial, no-referrer, permissions policy, no-store and HTTPS-only HSTS.
- Area 4: explicit CORS origin allowlist; wildcard and credentialed cross-origin requests rejected; default same-origin only.
- Area 5: GET /security/status policy endpoint; lifecycle promotion/rollback continues to require separate approval token.
- Tests: tests/test_api_security_batch23.py added. CI PASS on Batch 23 head 94794207c821ff256a9d95344220d18456c91329; GitHub Actions run 51731031411 passed all five jobs.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED. Migration NOT_APPLIED. Live data NOT_RUN. Termux/device NOT_RUN. External account access NOT_ACCESSED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be; no canonical task number or content changed.


## Batch 24 — source-only release and safe Termux installation preparation

- Branch: agent/coordinated-batch-24; cumulative base: agent/coordinated-batch-23.
- Area 1: read-only Termux preflight for Python, Android architecture, free disk, SQLite runtime availability and project directory structure.
- Area 2: allowlisted source-only ZIP builder with SHA-256 manifest; excludes database, market data, logs, backups, node_modules, secrets and key stores.
- Area 3: package verifier rejects path traversal, duplicate entries, forbidden runtime data and file hash mismatches.
- Area 4: dry-run-first installer; preserves local differences; replacement requires exact relative-path allowlist and creates code backup; rollback only reverses unchanged installed files.
- Area 5: JSON CLI reports with DB/master-list safety markers and GitHub Actions source-only ZIP artifact workflow.
- Tests: tests/test_safe_release_tools_batch24.py added. CI pending exact Batch 24 PR head.
- Device/Termux execution: NOT_RUN. No package installed on device.
- Operational SQLite: NOT_OPENED; NOT_MODIFIED; NOT_COPIED; NOT_MIGRATED.
- Canonical master list blob SHA in this branch equals main: 426409cc54c2ba4bed331f29162d4a883dd7f0be.
- Main-branch correction disclosure: safe_installer.py was accidentally committed directly to main in commit 7eb76a8e58ce92ad57f33814a4cc6cd00bdf1379 because the branch argument was omitted. It was immediately deleted in revert commit 958e62efcb40305201ccaf68791c7ed85523f510. Verification confirms the file is absent from main and the canonical 240-task master-list blob SHA is unchanged. No Batch 24 implementation is merged to main.


## به‌روزرسانی اجرایی — ادغام بسته‌های هماهنگ 01–24 در GitHub — 2026-12-26

### نتیجه ادغام
- PR #34 با عنوان «Coordinated implementation batches 01–24: source release and safe Termux installer» با موفقیت در main ادغام شد.
- Commit ادغام: `5a5e84e29bb09418b9cb4ca7cf6ebf752911bdf8`.
- آخرین commit شاخه پیش از ادغام: `1c7dbe1e7b7d5b45e535154b5ea77d1ec9e64a39`.
- PR head پس از بازبینی نهایی mergeable و clean بود.
- CI روی PR head، run #360 / id `51935920807`: Python 3.11 PASS، Python 3.12 PASS، Python 3.13 PASS، ساخت داشبورد PASS، ساخت imageهای API/dashboard، Compose validation و container smoke test همگی PASS.
- ساخت بسته source-only، run #6 / id `51935918195`: PASS.
- اصلاح امنیت بسته‌ساز: مسیر `PROJECT_CONTROL/TRANSFER` و فایل‌های snapshot رمزگذاری‌شده و split archive از بسته source-only حذف شدند؛ تست regression به `tests/test_safe_release_tools_batch24.py` افزوده شد.
- تغییرات PR شامل 201 فایل کد/تست/مستندات و یک migration افزایشی `0034_market_data_contract_registry.sql` است. این migration فقط commit شده و اجرا/اعمال نشده است.

### حفاظت فهرست وظایف مادر
- SHA فایل `PROJECT_CONTROL/MASTER_TASK_LIST.md` در main پس از ادغام: `426409cc54c2ba4bed331f29162d4a883dd7f0be`.
- این SHA با مقدار پیش از ادغام یکسان است؛ فایل و محتوای آن در این ادغام تغییر نکرد.
- هشدار: محتوای فعلی این فایل یک فهرست کنترل وضعیت است و نسخه کامل 240 وظیفه را اثبات نمی‌کند. وضعیت یافتن و تأیید منبع canonical کامل 240 وظیفه همچنان `NOT_VERIFIED` است. هیچ فهرست ناقص یا خلاصه‌ای جایگزین آن نشده است.

### همگام‌سازی گوشی — نتیجه بررسی PR #35 و #36
- PR #35 (شاخه `integration/github-to-phone-20261226_082255`) ادغام نشد: 1,036 فایل تغییر‌یافته؛ شامل 841 مورد زیر `_history`، 88 گزارش و تعداد زیادی ZIP، log، PID، bytecode و فایل عملیاتی؛ وضعیت GitHub آن dirty / mergeable=false بود.
- در شاخه گوشی migration با نام `0034_db02_instrument_extraction.sql` وجود دارد که با شماره migration جدید `0034_market_data_contract_registry.sql` در main تداخل دارد. این تعارض باید پیش از انتقال حل شود؛ شماره migration یا وضعیت اعمال‌شدن آن در SQLite حدس زده نشود.
- PR #36 نیز به‌دلیل واگرایی و همپوشانی تغییرات به‌صورت خودکار ادغام نشده است.
- فایل‌های آرشیوی، log، گزارش‌های اجرایی، PID، داده و bytecode گوشی به main منتقل نشدند.
- SQLite گوشی باز یا تغییر داده نشد؛ migration اجرا نشد؛ Termux از این اتصال اجرا/دسترسی نشده است.

### گام بعدی
1. انتقال گوشی را از PR #35/#36 به‌صورت انتخابی و فایل‌به‌فایل انجام دهید؛ فقط source/test/docs جاری پس از مقایسه با main قابل انتقال است.
2. migration شماره 0034 گوشی و main را با بررسی read-only وضعیت schema_migrations و سوابق معتبر حل کنید؛ هیچ migration روی DB عملیاتی بدون backup قابل‌بازیابی، dry-run، گزارش diff و مجوز صریح اجرا نشود.
3. نسخه canonical کامل 240 وظیفه از منبع معتبر بازیابی و تعداد/شماره/عنوان/ترتیب آن مستقل کنترل شود؛ تا آن زمان `CANONICAL_240_NOT_VERIFIED`.
4. پس از آماده‌شدن بسته کد، همگام‌سازی Termux باید با preflight، backup، dry-run، حفظ تفاوت‌های محلی و گزارش نصب انجام شود؛ SQLite و فایل‌های runtime از ZIP کد خارج بمانند.

### وضعیت پایان این اجرا
- GITHUB_BATCHES_01_24: MERGED.
- CI_FOR_MERGED_PR_HEAD: PASS.
- SOURCE_PACKAGE_BUILD: PASS.
- MASTER_TASK_LIST_BLOB: UNCHANGED.
- CANONICAL_240_CONTENT: NOT_VERIFIED.
- PHONE_SYNC_PR_35: NOT_MERGED / DIRTY.
- PHONE_SYNC_PR_36: NOT_MERGED / DIVERGED.
- SQLITE: NOT_OPENED / NOT_MODIFIED / MIGRATION_NOT_APPLIED.
- TERMUX_INSTALLATION: NOT_RUN.


## وضعیت اجرایی یکپارچه‌سازی — 2026-12-26T20:00Z

### وضعیت مخزن و پل Termux
- آخرین main پس از ادغام PR #38: `89ac4e75a3d4103267e8f5f87557bef3aa999a8e`.
- PR #40 (پل محدود Termux v1) در main ادغام شده است؛ CI مربوط به merge commit شماره run 367 با نتیجه SUCCESS ثبت شده است.
- ارتباط واقعی Issue #39 ↔ Termux تأیید شد. پاسخ status گوشی: Android 13 / aarch64، Python 3.13.13، مسیر پروژه `/storage/emulated/0/Download/BEHZAD_AI`.
- شاخه فعال گوشی: `integration/phone-main-sync-20261226`؛ HEAD گوشی: `ea89ee8c71ad0fcb580cd8897db5c8e6443705ea`؛ upstream: `origin/main`.
- آخرین snapshot گوشی: tracked_changes=0، untracked_paths=179؛ این 179 مسیر باید حفظ شوند و هنوز طبقه‌بندی/ادغام نشده‌اند.
- پل v1 فقط status/git_snapshot/python_env را اجرا می‌کند و قابلیت اعمال sync ندارد.
- PR #41 شاخه `automation/termux-bridge-v2-safe-sync` قابلیت audit فهرست ۲۴۰ و fast-forward محدود روی شاخه integration گوشی را پیشنهاد می‌کند؛ هنوز draft و منتظر CI و اجرای واقعی Termux است. نسخه v1 در حال اجرا نمی‌تواند قابلیت‌های v2 را بدون refresh/restart دریافت کند.

### فهرست ۲۴۰ وظیفه
- فایل بازیابی‌شده `PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md` در main موجود است.
- SHA-256 مورد انتظار: `7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c`.
- محتوای فایل در GitHub بررسی شد: دقیقاً 240 مورد شماره‌دار، شناسه‌های یکتا از 1 تا 240، بدون شناسه مفقود.
- مسیر `PROJECT_CONTROL/MASTER_TASK_LIST.md` در main فعلی یک سند کنترل/وضعیت است، نه فهرست کامل canonical؛ بنابراین candidate بازیابی‌شده هنوز به‌عنوان canonical جایگزین آن نشده است. تطبیق hash با فایل واقعی Termux لازم است.

### PRهای قدیمی همگام‌سازی
- PR #35: باز، draft، mergeable=false، شامل 1036 فایل؛ مواردی از جمله PID، گزارش/داده تاریخی، فایل‌های `.pyc`، PDF، migration و اسکریپت‌های دارای عملیات DB. ادغام کور ممنوع؛ فقط فایل‌های کد/تست/مستندات مشخص پس از diff مستقل قابل انتخاب‌اند.
- PR #36: باز، draft، mergeable=false، شامل 1057 فایل؛ 841 مورد در `_history/` و بقیه شامل reports، database، scripts، source، tests و dashboard. این PR نیز یک بسته قابل ادغام یک‌جا نیست.
- هیچ‌یک از PR #35 و #36 ادغام نشده‌اند.

### وضعیت پایگاه داده و اقدام بعدی
- در بررسی پل، SQLite باز یا تغییر داده نشد؛ migrations اجرا نشدند.
- گام بعدی مجاز: پذیرش CI برای PR #41، نصب کنترل‌شده bridge v2 روی Termux، اجرای `audit_task_list`، سپس fast-forward محدود گوشی با backup ref و حفظ تمام 179 مسیر untracked.
- پس از همگام‌سازی، انتخاب کدهای قابل ارتقا از PRهای بزرگ باید بر اساس فایل‌های مشخص، diff و تست انجام شود؛ گزارش‌ها، تاریخچه، PID، cache، bytecode، secrets و SQLite به‌صورت پیش‌فرض وارد main نمی‌شوند.
- Stage08 طبق شواهد قبلی IN_PROGRESS است؛ profiler جدید باید روی Termux و SQLite واقعی به‌صورت read-only اجرا شود. هیچ آموزش مدل یا پذیرش داده از روی وجود کد اعلام نمی‌شود.
- وضعیت این سند، ثبت شواهد مخزن و پل است؛ هنوز ادعای اجرای کد جدید روی گوشی یا تغییر SQLite وجود ندارد.


## به‌روزرسانی اجرایی قطعی — 2026-12-27

این بخش پس از بررسی مستقیم GitHub و دریافت خروجی واقعی پل Termux ثبت شده است. بخش‌های تاریخی قبل از این تاریخ حذف یا بازنویسی نشده‌اند.

### 1. همگام‌سازی گوشی

- مسیر پروژه: `/storage/emulated/0/Download/BEHZAD_AI`
- شاخه گوشی: `integration/phone-main-sync-20261226`
- HEAD تأییدشده گوشی و main پس از همگام‌سازی: `6af52013cbaf4b2105187518c1aa42db3afc4737`
- نتیجه آخرین `sync_main`: SUCCESS؛ یک فایل جدید دریافت شد.
- تعداد مسیرهای Untracked حفظ‌شده: 179؛ تغییرات tracked: صفر.
- Backup ref آخر: `backup/bridge-v2-before-sync-20261226T210150Z`.
- SQLite: دسترسی انجام نشد؛ تغییر انجام نشد.
- Migration، تست دستگاه، commit و push اجرا نشدند.

شاهد: https://github.com/Behzadk82/BEHZAD_AI/issues/39#issuecomment-8103187280

### 2. بازیابی و صحت فهرست ۲۴۰ وظیفه

- نامزد بازیابی: `PROJECT_CONTROL/RECOVERY_CANDIDATES/MASTER_TASK_LIST_240_CANDIDATE.md`.
- اندازه: 10,048 bytes؛ SHA-256: `7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c`.
- پنج نسخه از سه آرشیو مستقل در گزارش بازیابی بایت‌به‌بایت یکسان ثبت شده‌اند.
- خروجی Termux تطابق SHA-256 فایل candidate با مقدار مورد انتظار را تأیید کرده است.
- بررسی مستقل متن: دقیقاً 240 مورد ASCII-numbered، شناسه‌های 1 تا 240، بدون فاصله و تکرار.
- پل قدیمی به‌علت استفاده از `\\d`، 11 قانون اجرایی با ارقام فارسی را نیز می‌شمرد و 251 گزارش می‌کرد. این false negative در PR #44 اصلاح شده است؛ تست regression و CI آن موفق شده‌اند.
- فایل مادر فعلی `PROJECT_CONTROL/MASTER_TASK_LIST.md` جایگزین نشده است؛ ارتقای candidate به canonical هنوز انجام نشده است.

### 3. خط مبنای شواهد ۲۴۰ وظیفه

- دفتر مستقل `PROJECT_CONTROL/EXECUTION_UPDATES/240_TASK_EVIDENCE_BASELINE_20261227.md` از طریق PR #43 در main ادغام شد.
- PR #43: CI موفق؛ merge commit برابر `6af52013cbaf4b2105187518c1aa42db3afc4737`.
- هر 240 شناسه و عنوان در دفتر مستقل ثبت شده‌اند؛ وضعیت آغازین هر ردیف `NOT_ASSESSED` است تا شواهد همان وظیفه بررسی شود.
- هیچ وظیفه‌ای صرفاً با وجود کد یا قابلیت VERIFIED اعلام نشده است.

### 4. رجیستری قابلیت‌ها و گیت‌های پذیرش

فایل `PROJECT_CONTROL/CAPABILITY_REGISTRY.json` در نسخه main با تاریخ داخلی 2026-12-25، تعداد 123 قابلیت ثبت کرده است. فیلد `canonical_task_mapping` همچنان `NOT_ASSIGNED_PENDING_VERIFIED_CANONICAL_240_LIST` است؛ بنابراین این قابلیت‌ها هنوز به شناسه‌های 1–240 نگاشت نشده‌اند.

توزیع وضعیت رجیستری: 80 CI_PASSED_AWAITING_DEVICE_ACCEPTANCE؛ 15 CI_PASSED_AWAITING_DEVICE_AND_REAL_SOURCE_ACCEPTANCE؛ 10 IMPLEMENTED_AWAITING_CI؛ 6 IMPLEMENTED_CI_PENDING؛ 5 FIXED_AWAITING_BATCH06_CI؛ 5 FIXED_AWAITING_BATCH07_CI؛ 2 IN_PROGRESS.

گیت‌های ثبت‌شده: Stage 08 IN_PROGRESS؛ پذیرش منبع واقعی AWAITING_DEVICE_AND_SEMANTIC_REVIEW؛ آموزش مدل مسدود تا پذیرش منبع و target؛ Migration NOT_AUTHORIZED؛ Stage 09 مسدود تا پذیرش Stage 08.

### 5. PRهای باز و کنترل انتشار

- PR #44: اصلاح parser ممیزی ۲۴۰ وظیفه؛ تست‌های regression و CI کامل PASS. هنوز در main ادغام نشده و باید پس از نصب نسخه اصلاح‌شده روی Termux، پذیرش دستگاه ثبت شود.
- PR #43: ادغام‌شده در main؛ فقط دفتر شواهد را افزوده و فایل مادر ۲۴۰ وظیفه را تغییر نداده است.
- main پس از merge PR #43 در CI push قرار گرفته است؛ نتیجه نهایی workflow باید از GitHub Actions تأیید شود.

### 6. گام اجرایی بعدی

1. ثبت نتیجه نهایی CI مربوط به main و سپس sync کنترل‌شده گوشی.
2. پذیرش Termux برای اصلاح parser پل؛ تا آن زمان PR #44 در main ادغام نشود.
3. ساخت crosswalk دقیق بین 240 وظیفه، 123 قابلیت، فایل‌های کد، تست‌ها و شواهد. انتساب فقط با تطبیق صریح شرح/معیار پذیرش انجام شود؛ شباهت نام کافی نیست.
4. پس از crosswalk، ارزیابی هر وظیفه و تغییر وضعیت فقط با شواهد مستقل.
5. سپس ادامه گیت‌های Stage 08 و DB بر مبنای گزارش‌های واقعی Termux؛ SQLite و Migration همچنان خارج از محدوده sync کد هستند.

### 7. حفاظت

در این به‌روزرسانی هیچ SQLite باز/خوانده/نوشته نشده، Migration اجرا نشده، فایل محلی یا Untracked حذف نشده و هیچ داده عملیاتی تغییر نکرده است. فهرست 240 وظیفه حذف، ادغام، خلاصه یا بازشماری نشده است.


## اصلاح و به‌روزرسانی مستقیم — 2026-12-27 (پس از PR #47)

این بخش، وضعیت‌های قبلی همین سند را با شواهد جدید تکمیل می‌کند. سوابق قبلی حذف نشده‌اند؛ هرجا گزارش قدیمی با خروجی جدید تعارض دارد، شاهد جدیدتر ملاک وضعیت فعلی است.

### 1. وضعیت PR #47 و دفتر شواهد

- PR #47 با عنوان `Add live Termux evidence update for 240-task tracking` با موفقیت squash-merge شد.
- Merge commit: `3413bd1ada05d728d0df1c2f0dcf3f41628e320c`.
- CI run #388: هر پنج job موفق شدند؛ Python 3.11، 3.12، 3.13، Stage 08 dashboard build و Stage 08 persistent API image.
- گزارش افزوده‌شده: `PROJECT_CONTROL/EXECUTION_UPDATES/240_TASK_EVIDENCE_UPDATE_20261227_02.md`.
- گزارش فقط وضعیت‌های محدود دارای شاهد را ثبت می‌کند؛ هیچ‌یک از ۲۴۰ وظیفه VERIFIED نشده است.

### 2. اصلاح قطعی تفسیر ممیزی فهرست ۲۴۰

خروجی پل در اجرای `audit_task_list`:
- SHA-256 فایل: برابر مقدار مورد انتظار `7408e4456f5c0ee2679a4d28695962e495aa5f3820b5591f46411e3e7e91ef9c`.
- تعداد خطوط شماره‌دار شناسایی‌شده: 251.
- تعداد شناسه‌های یکتا: 240.
- نتیجه قبلی `ids_1_to_240_complete=false`.

بررسی مستقیم متن فایل نشان داد:
- بخش‌های 1 تا 18 دقیقاً 240 وظیفه شماره‌دار از 1 تا 240 دارند.
- بخش 19 «قوانین اجرای پروژه» شامل 11 قاعده شماره‌دار جداگانه است و جزو 240 وظیفه نیست.
- تابع قدیمی پل کل سند را بدون مرزبندی بخش 19 می‌خواند؛ بنابراین 11 قاعده اجرایی را نیز شمرده و نتیجه false negative تولید کرده است.
- این مورد نقص parser است، نه اثبات خرابی یا تغییر فهرست وظایف.

### 3. اصلاح پل — PR #48

- PR: https://github.com/Behzadk82/BEHZAD_AI/pull/48
- شاخه: `fix/bridge-task-audit-scope-20261227`
- آخرین commit ثبت‌شده در این به‌روزرسانی: `e9cf685eb478744b45b49109dc504db72bc10ce2`.
- parser اکنون پیش از بخش 19 متوقف می‌شود و شماره‌های ASCII و فارسی را می‌پذیرد.
- آزمون regression در `tests/test_termux_bridge_task_audit.py` افزوده شده است؛ آزمون باید 240 ورودی، 240 شناسه یکتا، کامل‌بودن بازه 1 تا 240 و حفظ SHA-256 را کنترل کند.
- CI جدید در زمان ثبت این گزارش هنوز نتیجه نهایی نداشت؛ PR #48 ادغام نشده است.
- نسخه اصلاح‌شده هنوز روی Termux پذیرش نشده؛ تا دریافت CI و اجرای مجدد ممیزی گوشی، نتیجه اصلاح parser را VERIFIED اعلام نکنید.

### 4. وضعیت همگام‌سازی گوشی پس از PR #47

- فرمان `sync_main` با شناسه `sync-after-pr47-20261227-01` در Issue #39 ثبت شده است.
- فرمان `sync_main` با شناسه `sync-after-pr47-20261227-01` در Issue #39 اجرا و نتیجه SUCCESS دریافت شد.
- HEAD قبل: `d1829c253b24652e63a68b4afda2c97dac4afea2`.
- HEAD بعد: `3413bd1ada05d728d0df1c2f0dcf3f41628e320c`؛ برابر merge commit مربوط به PR #47.
- Backup ref: `backup/bridge-v2-before-sync-20261226T231510Z`.
- یک فایل remote دریافت شد؛ 179 مسیر untracked حفظ شدند؛ tracked changes پس از sync صفر است.
- SQLite باز یا تغییر داده نشد؛ تست، migration، commit و push اجرا نشدند.
- شاهد مستقیم: Issue #39، نتیجه فرمان `sync-after-pr47-20261227-01`.

### 5. گام بعدی واحد

1. دریافت نتیجه فرمان در انتظار `sync-after-pr47-20261227-01`.
2. انتظار برای CI کامل PR #48؛ در صورت شکست، بررسی لاگ و اصلاح فقط همان نقص.
3. پس از PASS و ادغام PR #48، sync کنترل‌شده گوشی از طریق Issue #39.
4. اجرای مجدد `audit_task_list` با parser اصلاح‌شده و ثبت نتیجه مورد انتظار: 240 numbered items، 240 unique IDs، complete=true و SHA-256 match=true.
5. سپس ادامه crosswalk وظایف با 123 قابلیت ثبت‌شده و بررسی شواهد هر وظیفه؛ هیچ canonical promotion، SQLite write یا migration بدون مجوز مستقل انجام نشود.

### 6. مرز پذیرش

- PR #47: MERGED؛ CI PASS.
- PR #48: OPEN؛ CI PENDING/IN_PROGRESS؛ Termux acceptance PENDING.
- فهرست 240 وظیفه: محتوای candidate حفظ شده؛ canonical promotion NOT_PERFORMED.
- SQLite: NOT_OPENED / NOT_MODIFIED در عملیات پل.
- وظایف VERIFIED: صفر مورد جدید بر اساس این دو PR.


### 7. ممیزی مستقل محتوای candidate در GitHub

پس از تشخیص نقص parser پل، محتوای فایل candidate مستقیماً از GitHub دریافت و با مرزبندی بخش 19 به‌صورت مستقل شمارش شد:

- Git blob SHA: `42cbe320ba0962c38b1dc53235ad0e78d284c6c6`.
- بخش 19 با عنوان «قوانین اجرای پروژه» شناسایی و از محدوده وظایف اصلی خارج شد.
- تعداد وظایف بخش‌های 1 تا 18: 240.
- تعداد شناسه‌های یکتا: 240.
- کمینه/بیشینه: 1 تا 240.
- شناسه مفقود: صفر.
- شناسه تکراری: صفر.
- نتیجه توالی: PASS.

این نتیجه، صحت ساختاری نسخه candidate در GitHub را تأیید می‌کند؛ منشأ canonical و تأیید نهایی مالک همچنان جداگانه باید حفظ شود. فایل `MASTER_TASK_LIST.md` در مسیر اصلی overwrite نشده است.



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


## وضعیت اجرایی به‌روزشده — 2026-12-27 (ممیزی موفق پل)

- پل Termux پس از جایگزینی اسکریپت با نسخه مخزن، `READY_V2` گزارش کرد؛ SHA-256 فایل Home و فایل مخزن یکسان است: `b3fcfd630f9780105e6347d9eb8c1d63e178c5b0a43919cf9f9de037572a7c3e`.
- ممیزی جدید `audit-after-bridge-refresh-20261227-02` اکنون `numbered_items=240`, `unique_ids=240`, `ids_1_to_240_complete=true` و hash match=true را گزارش می‌کند. خطای قبلی 251 مورد رفع شد.
- دامنه ممیزی فقط صحت شمارش/شناسه‌های فایل Recovery Candidate را اثبات می‌کند؛ canonical provenance را اثبات نمی‌کند. بنابراین `canonical_promotion=NOT_PERFORMED` و فایل همچنان کاندیدا است.
- پل همچنان محدود به پنج عملیات مجاز است و دسترسی دیتابیس و shell دلخواه غیرفعال است.
- گام بعد: دریافت وضعیت فعلی گوشی و تطبیق آن با main؛ سپس ساخت نگاشت 240 وظیفه به قابلیت‌ها فقط با شواهد مستقیم فایل/آزمون/معیار پذیرش. هیچ وظیفه‌ای ادغام یا حذف نمی‌شود.


## ثبت crosswalk شواهد — 2026-12-27

یک نگاشت تکمیلی 240-task ↔ 123-capability ایجاد شد. منبع وظایف همچنان Recovery Candidate است و canonical provenance حل‌نشده باقی می‌ماند. نگاشت‌ها provisional هستند و به‌عنوان completion evidence استفاده نمی‌شوند؛ موارد فاقد پیوند مستقیم unmapped می‌مانند. فهرست اصلی 240 وظیفه دست‌نخورده است.


## ماتریس مراحل و اولویت اجرا — 2026-12-27

- رجیستری جاری: 123 قابلیت؛ 80 CI-pass/device pending، 15 CI-pass/device+source pending، 10 implemented/CI pending، 6 fixed/CI pending batch07، 5 fixed/CI pending batch06، 5 in progress (دو گروه وضعیت طبق رجیستری)، 2 in progress. جمع وضعیت‌ها 123 است.
- Stageهای صریح: 04=15، 05=5، 08=12، 10=5، 11=5، 12=5، 13=5، 14=5، 15=5، 16=6؛ 55 رکورد فاقد stage صریح‌اند.
- Stage 08 همچنان IN_PROGRESS و آموزش مدل تا پذیرش منبع/داده و ارزیابی OOS مسدود است.
- Stage 13 طبق دستور قبلی RESERVED_FOR_FINAL_PHASE باقی می‌ماند؛ رکوردهای Stage 13 در رجیستری به‌تنهایی این رزرو را تغییر نمی‌دهند.
- Crosswalk مکمل شامل 240 ردیف است: 198 پیوند دامنه‌ای موقت و 42 مورد بدون پیوند صریح؛ هیچ‌کدام completion claim نیستند.
- هیچ وظیفه اصلی تغییر نکرده؛ canonical provenance همچنان حل‌نشده است.


## آخرین وضعیت قابل اجرا — 2026-12-27 05:22 UTC

### وضعیت مخزن و گوشی
- آخرین main و گوشی پس از همگام‌سازی کنترل‌شده: `41c10569865fa3b7456367f5a7355807c0d80fd1`.
- Branch گوشی: `integration/phone-main-sync-20261226`، upstream=`origin/main`.
- 179 مسیر untracked حفظ شده؛ tracked_changes=0؛ هیچ مسیر محافظت‌شده‌ای در diff ریموت وجود نداشت.
- SQLite باز یا تغییر داده نشد؛ migration، commit و push روی گوشی اجرا نشد.

### اصلاحات Stage 01 ادغام‌شده
- PR #53: تشخیص read-only منابع و کنترل allowlist.
- PR #54: probe محدود TSETMC با خواندن یک بایت.
- PR #55: probe RSS/Atom فقط برای فیدهای فعال و تأییدشده توسط اپراتور.
- PR #56: اصلاح پارامترهای جستجوی عمومی Codal.
- CI مربوط به PR #55: Python 3.11/3.12/3.13 و buildهای API/dashboard همگی success.
- CI مربوط به PR #56: workflow شماره 412 با نتیجه success.

### شواهد زنده Termux
- TSETMC: HTTP 200؛ فقط status-only، یک بایت نمونه؛ بدنه payload اعتبارسنجی نشده است.
- Codal: HTTP 200؛ پاسخ JSON با 20 رکورد در `Letters` و فیلدهای TracingNo، Symbol، CompanyName، Title، LetterCode، PublishDateTime، Url و metadata پیوست‌ها.
- RSS/Atom: `config/stage01_rss_feeds.json` دارای صفر feed است؛ وضعیت `AWAITING_OPERATOR_CONFIG`.
- آخرین گزارش: `$HOME/behzad_bridge/reports/stage01_readonly_20261227T052101Z.json`.
- این اجرا فقط transport و شکل پاسخ Codal را اثبات می‌کند؛ هیچ payloadی ذخیره نشده و ingestion/کیفیت/هویت عملیاتی اثبات نشده است.

### تصمیم اجرایی
`STAGE_01 = IN_PROGRESS`.
گام بعدی مجاز، آماده‌سازی ممیزی read-only SQLite عملیاتی با مسیر و URI فقط‌خواندنی، استخراج schema/migration/source counts و گزارش بیرون از پروژه است. هیچ migration یا نوشتن داده اجرا نشود. پس از گزارش read-only، طرح ingestion فقط به‌صورت dry-run و بدون apply بررسی شود. Stage 02 تا پذیرش Stage 01 شروع نشود.

فهرست مادر 240 وظیفه، نام‌ها، شماره‌ها و ترتیب آن‌ها تغییر نکرده است. شناسه جدیدی افزوده نشده است.


## مسیر کاندید SQLite برای ممیزی فقط‌خواندنی — 2026-12-27

- مسیر ثبت‌شده در `PROJECT_CONTROL/PACKAGE_01_INSTALL_REPORT.json`: `/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3`.
- این مسیر صرفاً candidate تاریخی است و تا اجرای `stage01_db_readonly_audit` روی گوشی، مسیر عملیاتی فعلی تأییدشده محسوب نمی‌شود.
- ممیزی جدید فقط در صورت نبودن هرگونه فایل `-wal`، `-shm` یا `-journal` باز می‌کند؛ در غیر این صورت پیش از بازکردن DB متوقف می‌شود.
- اتصال SQLite فقط با `mode=ro` و `PRAGMA query_only=ON` است؛ هیچ migration، ingest، DDL، DML یا خواندن محتوای خام انجام نمی‌شود.

## دروازه پذیرش مرحله ۱ — 2026-12-27

این بخش کار انجام‌شده روی شاخه `agent/stage01-acceptance-gate` را ثبت می‌کند؛ به معنی ادغام در `main` یا پذیرش Termux نیست.

- ابزار جدید `tools/stage_acceptance.py`: برای هر مرحله، رکوردهای قابلیت را از `PROJECT_CONTROL/CAPABILITY_REGISTRY.json` می‌خواند، وجود فایل‌های اعلام‌شده را بررسی می‌کند، آزمون‌های اعلام‌شده را واقعاً با pytest اجرا می‌کند و پایگاه داده مرکزی را فقط خواندنی با هش قبل/بعد بازرسی می‌کند. این ابزار هیچ‌گاه «تکمیل مرحله» اعلام نمی‌کند و دروازه‌های باز (CI، Termux، منبع واقعی) را صریح فهرست می‌کند.
- رجیستری قابلیت‌ها: ۲۰ رکورد `STAGE01-*` با فایل پیاده‌سازی و فایل آزمون واقعی افزوده شد (قبلاً هیچ قابلیتی برای مرحله ۱ ثبت نشده بود).
- شکاف واقعی بسته‌شده: `src/data/contracts.py` (قرارداد اعتبارسنجی مشاهده، نتیجه منبع و هویت ابزار) هیچ آزمون مستقیمی نداشت؛ `tests/test_data_contracts.py` با ۳۵ آزمون افزوده شد و رفتار فعلی را تثبیت می‌کند (رد مقادیر بولی/غیرمتناهی/منفی، رابطه high<low، تاریخ مبهم به‌عنوان هشدار، حفظ payload خام و عدم ساخت مقدار).
- آزمون ابزار: `tests/test_stage_acceptance_tool.py` با ۲۲ آزمون؛ در جریان آن یک نقص واقعی در ابزار (خطای مسیر خروجی خارج از مخزن) پیدا و اصلاح شد.
- نتیجه اجرای واقعی در این محیط: هر ۲۰ قابلیت مرحله ۱ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۸۷۴ passed و ۱۷ subtests passed.
- گزارش‌های تولیدشده: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE01_ACCEPTANCE_20261227T095832Z.json` و فایل `.md` متناظر.
- CI این شاخه: در زمان ثبت این بخش در انتظار نتیجه است. اجرای Termux: `NOT_RUN`. پذیرش منبع واقعی: `AWAITING_SOURCE`.
- فایل SQLite در این محیط موجود نبود؛ بنابراین بازرسی پایگاه داده انجام نشد و هیچ نوشتنی روی پایگاه انجام نگرفت.

### گام بعدی
1. دریافت نتیجه GitHub Actions برای شاخه و سپس ادغام پس از تأیید.
2. تکرار همین چرخه برای مرحله ۲: ثبت رکوردهای قابلیت، یافتن شکاف واقعی، افزودن آزمون و تولید گزارش پذیرش.

## دروازه پذیرش مرحله ۲ — 2026-12-27

- رجیستری: ۱۰ رکورد `STAGE02-*` برای موتور اندیکاتور، لایه پیشرفته، رجیستری و کاتالوگ، خانواده‌های اندیکاتور، نگاشت کاتالوگ مادر، موتور اجرای مادر، ماژول‌های دسته‌ای، اندیکاتورهای بازار ایران، محاسبات بازار و CLI ثبت شد.
- شکاف واقعی بسته‌شده: ۹ ماژول خانواده اندیکاتور (`trend`، `momentum`، `volume`، `volatility`، `statistical`، `composite`، `cycles`، `orderflow`، `price_structure`) با حدود ۱۷۴ تابع عمومی هیچ آزمون مستقیمی نداشتند. `tests/test_indicator_family_contracts.py` با ۱۴۲ آزمون افزوده شد: فراخوانی‌پذیری، نبود مقدار NaN/بی‌نهایت در خروجی، حفظ طول سری و رد ورودی نامعتبر با ValueError.
- نقص کد اصلاح‌شده: خانواده `composite` برخلاف بقیه خانواده‌ها هیچ اعتبارسنجی ورودی نداشت (ورودی غیرمتناهی به‌جای خطا، خروجی پر از None تولید می‌کرد و هیچ زیرکلاس ValueError نداشت). یک لایه اعتبارسنجی مشترک به آن افزوده شد تا قرارداد هر ۹ خانواده یکسان شود؛ ۱۹ تابع عمومی با همان قواعد دوره و سری اعتبارسنجی می‌شوند.
- شکاف تست CLI بسته‌شده: `src/indicators/cli.py` و `advanced_cli.py` بدون آزمون بودند؛ `tests/test_indicators_cli.py` با ۹ آزمون قرارداد فرمان، خروجی JSON و کد خروج را تثبیت می‌کند (بدون نوشتن در پایگاه داده).
- نتیجه اجرای واقعی: هر ۱۰ قابلیت مرحله ۲ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۰۱۶ passed و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE02_ACCEPTANCE_20261227T100103Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۲ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۳ — 2026-12-27

- رجیستری: ۵ رکورد `STAGE03-*` برای موتور تحلیل تکنیکال، کاتالوگ خروجی‌ها، زنجیره منشأ داده، سرویس ذخیره‌سازی و CLI اپراتوری ثبت شد.
- شکاف تست بسته‌شده: سه تابع عمومی موتور (`swing_points`، `break_of_structure`، `phase_034_supply_demand_zones`) در هیچ آزمونی ارجاع نداشتند. `tests/test_stage03_structure_gaps.py` با ۱۳ آزمون افزوده شد: تشخیص پیوت تأییدشده، الزام کندل‌های تأیید، رد ورودی نامعتبر، ساختار نواحی عرضه/تقاضا، وضعیت `insufficient_swings` و ناسازگاری طول سری‌ها.
- نقص واقعی کد اصلاح‌شده: `break_of_structure` سطح پیوت را از همان ایندکس پیوت فعال می‌کرد، در حالی که تأیید پیوت به `right` کندل بعدی نیاز دارد؛ نتیجه، نگاه به آینده و تولید سیگنال شکست با سطحی بود که در آن لحظه قابل دانستن نبود. اکنون سطح فقط در ایندکس `pivot_index + right` فعال می‌شود و آزمون رگرسیون، زودترین رویداد مجاز را تثبیت می‌کند. این تابع در `analyze_price_action` مصرف می‌شود، بنابراین اصلاح روی خروجی تحلیل اثر دارد.
- قرارداد ایمنی تثبیت‌شده: هیچ‌کدام از خروجی‌های `analyze_price_action` مقدار `trading_signal` برابر True ندارد و هیچ عدد غیرمتناهی در خروجی ظاهر نمی‌شود؛ پروژه همچنان فقط تحلیلی است و مسیر سفارش ندارد.
- شکاف تست CLI بسته‌شده: `src/technical_analysis/cli.py` بدون آزمون بود؛ `tests/test_technical_analysis_cli.py` با ۷ آزمون، فرمان‌های `catalog`/`init`/`health`، خروجی JSON و کدهای خروج ۰ و ۱ را با سرویس جعلی و بدون هیچ نوشتن در پایگاه داده تثبیت می‌کند.
- نتیجه اجرای واقعی: هر ۵ قابلیت مرحله ۳ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۰۴۵ passed و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE03_ACCEPTANCE_20261227T100804Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۳ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۴ — 2026-12-27

- رجیستری: ۶ رکورد `STAGE04-*` برای موتور تحلیل بنیادی، کاتالوگ، نرمال‌سازی صورت‌ها و دوره‌ها، نگاشت و استخراج فایل، تجمیع تحلیل با منشأ داده و snapshot نقطه‌ای ثبت شد.
- نقص واقعی ابزار پذیرش اصلاح‌شده: پیش از این، انتخاب مرحله فقط بر پایه فیلد `stage` انجام می‌شد؛ رکوردهای خانواده `BATCH` که شماره فاز تحویل را در همان فیلد دارند (مثل `BATCH14-*` با مقدار `04`) وارد گزارش مرحله ۴ می‌شدند و شاهد مرحله را با قابلیت‌های نامرتبط مخلوط می‌کردند. اکنون یک رکورد باید هم شماره مرحله را داشته باشد و هم از خانواده شناسه `STAGE0N-` باشد؛ رکوردهای خارج‌شده با دلیل در گزارش فهرست می‌شوند و در رجیستری دست‌نخورده می‌مانند. ۶ آزمون جدید این قاعده را تثبیت می‌کند.
- شکاف تست بسته‌شده: هشت تابع عمومی موتور بنیادی هیچ ارجاعی در آزمون‌ها نداشتند (`phase_044_industry_concentration`، `phase_044_peer_comparison`، `phase_044_ownership_concentration`، `phase_045_historical_quality_analysis`، `phase_046_integrated_financial_analysis`، `phase_047_financial_statement_reconciliation`، `phase_048_earnings_quality_analysis`، `phase_049_operating_scenario_analysis`). `tests/test_stage04_fundamentals_gaps.py` با ۴۳ آزمون افزوده شد: محاسبه HHI و پوشش ناقص بازار، مقایسه همتا و میانه، تمرکز مالکیت، نسبت‌های تاریخی و رشد، نسبت‌های تحلیل یکپارچه، بررسی‌های تطبیق صورت‌ها، هشدارهای کیفیت سود و سناریوهای عملیاتی مبتنی بر فرض صریح.
- نقص واقعی کد اصلاح‌شده: `phase_048_earnings_quality_analysis` فقط کلیدهای داخل بخش‌های صورت (مثل `income_statement`) را می‌خواند و ورودی تخت را بی‌صدا نادیده می‌گرفت؛ نتیجه، خروجی کاملاً تهی با وضعیت `analyzed` بود. اکنون مانند توابع خواهر خود کلیدهای سطح بالا را هم می‌خواند (رفتار بخش‌دار بدون تغییر) و اگر هیچ دوره‌ای مقدار قابل مشاهده نداشته باشد وضعیت `insufficient_data` گزارش می‌شود، نه `analyzed`.
- قرارداد تثبیت‌شده: هیچ مقدار مفقودی در لایه بنیادی درون‌یابی یا تبدیل نمی‌شود؛ نسبت‌های بدون ورودی `None` می‌مانند و تبدیل واحد/ارز/دوره در provenance صریحاً `false` است. `phase_047` برای ورودی بدون بخش، `insufficient_data` گزارش می‌کند و مقدار عرضه‌شده را بازنویسی نمی‌کند.
- نتیجه اجرای واقعی: هر ۶ قابلیت مرحله ۴ `UNIT_VERIFIED`؛ ۱۵ رکورد `BATCH*` با شماره مرحله متناقض به‌درستی از این مرحله خارج شد. کل مجموعه آزمون ۱۰۹۴ passed و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE04_ACCEPTANCE_20261227T101021Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۴ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۵ — 2026-12-27

- رجیستری: ۳ رکورد `STAGE05-*` برای موتور ارزش‌گذاری، یکپارچه‌سازی با لایه سرویس و ممیزی منشأ داده/تطبیق خروجی مدل ثبت شد.
- شکاف تست بسته‌شده: چهار تابع عمومی ارزش‌گذاری هیچ ارجاعی در آزمون‌ها نداشتند (`valuation_input_provenance`، `valuation_reconcile_model_output`، `valuation_stage_05_input_audit`، `phase_050_multi_stage_ddm`). `tests/test_stage05_valuation_gaps.py` با ۲۸ آزمون افزوده شد: تأیید/رد ناقص منشأ داده با اثر انگشت مقدار، تطبیق خروجی مدل با تلورانس، ممیزی ورودی مرحله ۵ و محاسبه کامل DDM چندمرحله‌ای شامل ارزش پایانی گوردون، ارزش فعلی، ارزش هر سهم و نسبت ارزش پایانی.
- قرارداد تثبیت‌شده: همه محاسبات فقط از فرض‌های صریح کاربر ساخته می‌شوند؛ `dividend_forecasts_generated`، `currency_conversion_performed` و `unit_conversion_performed` صریحاً `false` هستند و مقدار بدون منشأ تأییدشده به‌عنوان تأییدشده گزارش نمی‌شود. ورودی غیرمتناهی، بولی، منفی یا ناسازگار (نرخ تنزیل کمتر یا مساوی رشد پایانی) با خطا رد می‌شود.
- نتیجه اجرای واقعی: هر ۳ قابلیت مرحله ۵ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۱۲۲ passed و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE05_ACCEPTANCE_20261227T101123Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۵ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۶ — 2026-12-27

- رجیستری: ۳ رکورد `STAGE06-*` برای موتور اقتصاد کلان، کاتالوگ اندیکاتورها و مخزن مشاهدات ثبت شد.
- شکاف تست بسته‌شده: شش تابع عمومی هیچ ارجاعی در آزمون‌ها نداشتند (`list_indicators`، `rate_differential`، `inflation_adjusted_return`، `series_change`، `intermarket_correlations`، `macro_intermarket_snapshot`). `tests/test_stage06_macro_gaps.py` با ۱۸ آزمون افزوده شد: فهرست و پالایش کاتالوگ، تفاضل نرخ، بازده تعدیل‌شده با تورم بر پایه رابطه فیشر، تغییر سری بر مبنای اولین و آخرین مشاهده، ماتریس همبستگی متقارن با بنچمارک اختیاری و snapshot کامل/ناقص.
- قرارداد تثبیت‌شده: کاتالوگ فقط تعریف و واحد و تواتر را اعلام می‌کند و هیچ مقدار مشاهده‌شده‌ای ذخیره نمی‌کند. خروجی همبستگی صریحاً `causality_claimed: False` دارد و snapshot صریحاً `investment_signal: False`؛ ورودی غیرمتناهی یا سری‌های با طول نابرابر با خطا رد می‌شوند.
- نتیجه اجرای واقعی: هر ۳ قابلیت مرحله ۶ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۱۴۰ passed و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE06_ACCEPTANCE_20261227T101216Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۶ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۷ — 2026-12-27

- رجیستری: ۲ رکورد `STAGE07-*` برای موتور مدل‌های کمی و درگاه ذخیره‌سازی اجرای مدل ثبت شد.
- شکاف تست بسته‌شده: `QuantitativeRepository` تنها لایه ذخیره‌سازی مرحله ۷ بود که هیچ آزمونی نداشت. `tests/test_stage07_quantitative_repository.py` با ۱۷ آزمون افزوده شد: ذخیره و بازخوانی اجرا، مهر زمان آگاه از منطقه زمانی، حفظ وضعیت، فیلتر و ترتیب نزولی فهرست، محدودیت تعداد، رد شناسه مدل خالی و رد payload غیرقابل‌سریال‌سازی مثل NaN پیش از هر نوشتن.
- قرارداد تثبیت‌شده: آزمون‌ها روی یک فایل SQLite موقت ساخته‌شده از schema پروژه اجرا می‌شوند و پایگاه داده عملیاتی خوانده یا نوشته نمی‌شود؛ نتیجه مدل نامعتبر هرگز به‌صورت payload خراب ذخیره نمی‌شود و نوشتن با خطا متوقف می‌گردد.
- نتیجه اجرای واقعی: هر ۲ قابلیت مرحله ۷ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۱۵۷ passed و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE07_ACCEPTANCE_20261227T101312Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۷ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۸ — 2026-12-27

- رجیستری: ۱۱ رکورد جدید `STAGE08-*` برای نقشه قابلیت، گزارش زمان اجرا، برنامه‌ریزی نصب، انتخاب ویژگی بر پایه واریانس، ارزیابی walk-forward، برآوردگرهای کلاسیک، معماری‌های یادگیری عمیق، پل یادگیری تقویتی، یکپارچه‌سازی AutoML، یکپارچه‌سازی SHAP/LIME و قراردادهای خطای پذیرش داده/پایش مدل ثبت شد؛ دو رکورد موجود مرحله ۸ بدون تغییر ماندند و مجموع به ۱۳ رسید.
- شکاف تست بسته‌شده: شانزده نام عمومی در `src/ai_ecosystem` هیچ ارجاعی در آزمون‌ها نداشتند. `tests/test_stage08_ecosystem_gaps.py` با ۱۹ آزمون و یک skip شرطی افزوده شد: نقشه قابلیت و جست‌وجوی تک‌قابلیت با خطای `KeyError`، گزارش زمان اجرا، فهرست و برنامه نصب کامپوننت‌ها، واریانس هر ستون و فیلتر واریانس، ارزیابی walk-forward با معیارهای هر fold و رد داده ناکافی، بررسی دسترس‌پذیری برآوردگرها و اعتبارسنجی پیش از import، معماری‌های torch، پل Gymnasium/Stable-Baselines3، سقف زمانی FLAML/AutoGluon و SHAP/LIME و دو نوع خطای دامنه‌ای.
- قرارداد تثبیت‌شده: هیچ ماژول اختیاری در این محیط نصب نمی‌شود، بنابراین رفتار درست «بسته ماندن» است: نبود torch، gymnasium، scikit-learn، FLAML، AutoGluon، SHAP و LIME با `ImportError` یا `RuntimeError` صریح گزارش می‌شود و هیچ توضیح جعلی یا fallback ساختگی تولید نمی‌گردد. گزارش زمان اجرا صریحاً `cuda_detected: null` و `cuda_detection_state: not_probed` دارد و هیچ ادعای شناسایی شتاب‌دهنده نمی‌کند؛ برنامه نصب همیشه `automatic_install: false` و نیازمند بازبینی اپراتور است.
- نتیجه اجرای واقعی: هر ۱۳ قابلیت مرحله ۸ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۱۷۶ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE08_ACCEPTANCE_20261227T101443Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۸ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۹ — 2026-12-27

- رجیستری: ۶ رکورد `STAGE09-*` برای عادی‌سازی متن، آداپتورهای منبع، حاکمیت منبع، payload سرویس، آمار توصیفی/ریسک و تجمیع‌های احساسات ثبت شد.
- شکاف تست بسته‌شده: `tests/test_stage09_sentiment_gaps.py` با ۳۱ آزمون افزوده شد: عادی‌سازی یونیکد و توکن‌بندی فارسی/انگلیسی، اعتبارسنجی طرح URL و نگاشت خطای شبکه به `SourceError` با شبیه‌سازی کامل (بدون سوکت واقعی)، محدودیت اندازه پاسخ، استخراج RSS/Atom و رد XML نامعتبر، الزام متغیر محیطی اعتبارنامه در feed JSON، خواندن CSV/JSON محلی، تغییرناپذیری `SourceAssessment`، و آمارهای `variance`/`stddev`/`z_scores`/`percentile`/`rolling_mean`/`rolling_volatility`/`cumulative_returns`/`sortino_ratio`/`exponential_smoothing`/`confusion_matrix`/`regime_by_volatility`/`downside_deviation`/`calmar_ratio`/`information_ratio`/`lag_autocorrelation`/`regression_evaluation`/`model_validation_summary` به‌همراه `sentiment_batch`، `sentiment_trend` و `keyword_counts`.
- قرارداد تثبیت‌شده: هیچ آزمونی به شبکه دسترسی ندارد و آداپتورها با شبیه‌سازی پاسخ یا خطا سنجیده می‌شوند؛ نبود اعتبارنامه با `SourceError` صریح گزارش می‌شود و هیچ منبعی وضعیت `READY` نمی‌گیرد. `regression_evaluation` صریحاً `out_of_sample_verified: false` برمی‌گرداند و `model_validation_summary` شمارش‌های غیرمثبت را رد می‌کند.
- نتیجه اجرای واقعی: هر ۶ قابلیت مرحله ۹ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۰۷ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE09_ACCEPTANCE_20261227T101532Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۹ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۰ — 2026-12-27

- رجیستری: ۵ رکورد `STAGE10-*` برای بهترین خرید/فروش و عمق وزن‌دار، کیفیت و فشار دفتر سفارش، کیفیت اجرا، عدم‌توازن حراج و دسترس‌پذیری ویژگی‌های ریزساختار ثبت شد.
- شکاف تست بسته‌شده: `tests/test_stage10_microstructure_gaps.py` با ۱۳ آزمون افزوده شد: بهترین خرید/فروش و رد دفتر خالی، متقاطع، ناترتیب و غیرعددی، عمق وزن‌دار بر پایه فاصله از قیمت مرجع، نرخ مشارکت، اثر بازار در خرید و فروش با محاسبه دستی bps، عدم‌توازن حراج، فشار دفتر به‌تفکیک گروه سطوح، کیفیت دفتر سفارش، دسترس‌پذیری ویژگی‌ها، وضعیت شناسایی iceberg و گزارش کیفیت اجرا با و بدون حجم بازار.
- قرارداد تثبیت‌شده: هیچ آزمونی داده بازار واقعی تولید نمی‌کند و دفتر سفارش کوچک و صریح در خود آزمون ساخته می‌شود. ماژول موظف است دفتر نامعتبر را رد کند، `hidden_liquidity.available` همیشه `false` با دلیل باشد، `iceberg_detection_status` هرگز نتیجه جعلی برنگرداند (`result: None` و `automated_detection_implemented: false`) و اعتبارسنجی مهر زمانی feed به آداپتور داده واگذار شود.
- نتیجه اجرای واقعی: هر ۵ قابلیت مرحله ۱۰ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۲۰ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE10_ACCEPTANCE_20261227T101634Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۰ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۱ — 2026-12-27

- رجیستری: ۲ رکورد `STAGE11-*` برای کاوش متناهی‌بودن ورودی عددی و بسته شرکت/صنعت/همتایان ثبت شد.
- شکاف تست بسته‌شده: `tests/test_stage11_industry_gaps.py` با ۶ آزمون افزوده شد: پذیرش عدد و رشته عددی و رد بولی، NaN، بی‌نهایت، متن و `None` در `isfinite_number`؛ ساخت بسته بدون همتایان با `peer_comparison: None`؛ محاسبه مقایسه همتایان با میانگین و شمارش؛ نادیده‌گرفتن متریک غایب در همتایان و رد مقدار غیرمتناهی همتا.
- قرارداد تثبیت‌شده: بسته شرکت هرگز مقایسه همتایان را جعل نمی‌کند؛ اگر همتایی داده نشود مقدار `None` گزارش می‌شود و متریک غایب با `peer_mean: None` و `peer_count: 0` باقی می‌ماند. ورودی غیرعددی یا غیرمتناهی با خطای نام‌دار رد می‌شود.
- نتیجه اجرای واقعی: هر ۲ قابلیت مرحله ۱۱ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۲۶ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE11_ACCEPTANCE_20261227T101748Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۱ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۲ — 2026-12-27

- رجیستری: ۳ رکورد `STAGE12-*` برای استخراج پنجره رویداد، بازده غیرعادی/تراکمی و خلاصه اثر رویداد ثبت شد.
- شکاف تست بسته‌شده: `tests/test_stage12_event_gaps.py` با ۸ آزمون افزوده شد: برش پنجره در مرزهای سری و طول صفر هر طرف، رد اندیس خارج از محدوده و طول منفی، تفاضل عنصری بازده غیرعادی با بنچمارک، مجموع بازده غیرعادی تراکمی، میانگین و نسبت مثبت CAR و رفتار صریح مطالعه خالی.
- قرارداد تثبیت‌شده: سری بازده باید هم‌طول و ناتهی باشد و مقدار غیرمتناهی با خطای نام‌دار رد می‌شود؛ مطالعه بدون رویداد به‌جای میانگین ساختگی `mean_car: None` و `positive_ratio: None` با `count: 0` برمی‌گرداند.
- نتیجه اجرای واقعی: هر ۳ قابلیت مرحله ۱۲ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۳۴ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE12_ACCEPTANCE_20261227T101834Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۲ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۴ — 2026-12-27

- رجیستری: ۲ رکورد `STAGE14-*` برای موتور و تحلیل پورتفوی و برای بهینه‌سازی و ریسک پژوهشی ثبت شد.
- وضعیت شکاف تست: اسکن ارجاع نام‌های عمومی در `src/portfolio` هیچ تابع یا کلاس بدون ارجاع در آزمون‌ها پیدا نکرد؛ پوشش موجود با `tests/test_stage14_portfolio.py` تأیید شد و آزمون جدیدی لازم نبود.
- نتیجه اجرای واقعی: هر ۲ قابلیت مرحله ۱۴ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۵۸ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE14_ACCEPTANCE_20261227T102005Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۴ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۵ — 2026-12-27

- رجیستری: ۱ رکورد `STAGE15-*` برای قیمت‌گذاری مشتقات و داده بازار مشتقات ثبت شد.
- وضعیت شکاف تست: اسکن ارجاع نام‌ها در `src/derivatives` هیچ نام بدون ارجاع پیدا نکرد؛ پوشش موجود با `tests/test_stage15_derivatives.py` تأیید شد.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۵ `UNIT_VERIFIED`.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE15_ACCEPTANCE_20261227T102007Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۵ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۶ — 2026-12-27

- رجیستری: ۱ رکورد `STAGE16-*` برای درگاه ذخیره شواهد سوگیری رفتاری ثبت شد.
- شکاف تست بسته‌شده: `BehavioralEvidenceRepository` هیچ ارجاعی در آزمون‌ها نداشت. `tests/test_stage16_behavioral_repository.py` با ۵ آزمون افزوده شد: ذخیره شاهد تأییدشده، فهرست نزولی بر پایه زمان مشاهده، رد مرجع ناشناخته و مرجع حل‌نشده مادر، اعتبارسنجی فیلدهای شاهد و نمره/اطمینان و رد metadata غیرقابل‌سریال‌سازی بدون هیچ نوشتن.
- قرارداد تثبیت‌شده: فقط شناسه‌های تأییدشده در کاتالوگ مادر ذخیره می‌شوند؛ `16.10` که در فهرست حل‌نشده است هرگز پذیرفته نمی‌شود. آزمون‌ها روی فایل SQLite موقت ساخته‌شده از schema اجرا می‌شوند.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۶ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۵۸ passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE16_ACCEPTANCE_20261227T102008Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۶ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۷ — 2026-12-27

- رجیستری: ۳ رکورد `STAGE17-*` برای موتور بازده، هارنس‌های اعتبارسنجی/حساسیت و مخزن بک‌تست ثبت شد.
- نقص واقعی رفع‌شده: متد `record_fill` در `src/backtest/repository.py` بیرون از بدنه کلاس تعریف شده بود و از طریق `BacktestRepository` قابل فراخوانی نبود؛ به بدنه کلاس منتقل شد و اکنون رسید `paper_only` برمی‌گرداند و در `paper_trading_fills` می‌نویسد.
- شکاف تست بسته‌شده: `tests/test_stage17_backtest_gaps.py` با ۹ آزمون افزوده شد: بازده ساده دوره‌ای و رد سری کوتاه/غیرمثبت/غیرمتناهی/بولی، سناریوهای تنش هزینه با ضریب‌های ۱، ۱٫۵ و ۲، الزام شاهد نقطه‌ای برای جهان سرمایه، حساسیت پارامترها، ذخیره اجرای بک‌تست با JSON معیارها، رد بازه معکوس و ثبت و رد پرکردن کاغذی.
- قرارداد تثبیت‌شده: هیچ اجرای بک‌تستی سفارش واقعی نمی‌فرستد و پرکردن‌ها صریحاً `paper_only: true` هستند؛ بازه معکوس یا تنظیم‌نشده پیش از هر نوشتن رد می‌شود.
- نتیجه اجرای واقعی: هر ۳ قابلیت مرحله ۱۷ `UNIT_VERIFIED`.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE17_ACCEPTANCE_20261227T102013Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۷ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۸ — 2026-12-27

- رجیستری: ۱ رکورد `STAGE18-*` برای درگاه شواهد شایستگی تحلیلگر ثبت شد.
- شکاف تست بسته‌شده: `CompetencyRepository` هیچ ارجاعی در آزمون‌ها نداشت. `tests/test_stage18_competency_repository.py` با ۶ آزمون افزوده شد: یکتایی جفت‌های مرجع/نام کاتالوگ، ذخیره ارزیابی دانش، شمارش خلاصه به تفکیک نوع ارزیابی، رد جفت ناشناخته، اعتبارسنجی نوع ارزیابی/نمره/اطمینان/تاریخ و رد metadata غیرقابل‌سریال‌سازی بدون نوشتن.
- قرارداد تثبیت‌شده: ارزیابی `KNOWLEDGE` هرگز به‌عنوان شایستگی تأییدشده گزارش نمی‌شود و تنها جفت‌های واقعی کاتالوگ مادر پذیرفته می‌شوند؛ پایگاه داده عملیاتی خوانده یا نوشته نمی‌شود.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۸ `UNIT_VERIFIED`.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE18_ACCEPTANCE_20261227T102015Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۸ اعلام نمی‌شود.

## دروازه پذیرش مرحله ۱۹ — 2026-12-27

- رجیستری: ۱ رکورد `STAGE19-*` برای علامت‌گذاری اجرای زمان‌بندی گزارش ثبت شد.
- شکاف تست بسته‌شده: `mark_schedule_run` هیچ ارجاعی در آزمون‌ها نداشت. `tests/test_stage19_reporting_schedule.py` با ۴ آزمون افزوده شد: پیشبرد `last_run_at` و `next_run_at` با نرمال‌سازی به UTC و حذف از فهرست سررسید، الزام منطقه زمانی در هر دو مهر زمان، رد شناسه ناشناخته و دست‌نزدن به زمان‌بندی غیرفعال.
- قرارداد تثبیت‌شده: رسید بازگشتی صریحاً `scheduler_execution_not_implied: true` دارد؛ یعنی ثبت اجرا به معنای تولید گزارش توسط زمان‌بند نیست و هیچ گزارش جعلی ساخته نمی‌شود.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۹ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۲۵۸ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE19_ACCEPTANCE_20261227T102017Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۹ اعلام نمی‌شود.

## آماده‌سازی مرحله ۱۳ بدون فعال‌سازی — 2026-12-27

- مرحله ۱۳ همچنان `RESERVED_FOR_FINAL_PHASE` است؛ هیچ رکورد `STAGE13-*` به رجیستری افزوده نشد و ابزار پذیرش برای این مرحله اجرا نشد.
- شکاف تست بسته‌شده در حد آماده‌سازی: `drawdown_series` و `risk_report` در `src/risk/engine.py` هیچ ارجاعی در آزمون‌ها نداشتند. `tests/test_risk_engine_gaps.py` با ۸ آزمون افزوده شد: ردیابی سقف متحرک و مقدار `None` برای سقف غیرمثبت، ترکیب نوسان دوره‌ای/سالانه با VaR تاریخی و کسری افت مورد انتظار، حضور `maximum_drawdown` فقط با `equity` و اعتبارسنجی کامل ورودی‌ها.
- سند آماده‌سازی: `PROJECT_CONTROL/STAGE13_READINESS_PREPARATION.md` شامل دامنه بررسی‌شده، شواهد اجرا، پیش‌نویس اعمال‌نشده دو رکورد قابلیت و چک‌لیست فعال‌سازی.
- نتیجه اجرای واقعی: ۱۳ آزمون مرتبط با ریسک موفق؛ کل مجموعه آزمون ۱۲۶۶ passed، ۱ skipped و ۱۷ subtests passed.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. پذیرش مرحله ۱۳ اجرا و تکمیل آن اعلام نمی‌شود.

## بازبینی عمیق مرحله ۱۴ (کارایی سبد) — 2026-12-27

- دامنه: هر چهار ماژول `src/portfolio/engine.py`، `analytics.py`، `optimization.py` و `research_risk.py` خط‌به‌خط بازخوانی شد؛ این بار هیچ تابعی بدون آزمون رها نشد.
- نقص واقعی پیدا و رفع شد: در `src/portfolio/optimization.py` تابع اعتبارسنجی بازده‌ها فقط نوع `int/float` را می‌سنجید، بنابراین `bool` به‌صورت ۱/۰ و مقادیر `NaN`/`inf` به‌عنوان بازده پذیرفته می‌شدند. نتیجه واقعی مشاهده‌شده: ماتریس کوواریانس `NaN`، معیارهای کارایی `NaN` و در `min_variance_weights` خطای خام `ZeroDivisionError`. اکنون همه ورودی‌های عددی از `_number` عبور می‌کنند و `bool` و مقادیر غیرمتناهی با `ValueError` صریح رد می‌شوند.
- سخت‌سازی همراه: اعتبارسنجی وزن‌ها در `portfolio_metrics` (نوع، متناهی بودن، نامنفی بودن)، اعتبارسنجی `risk_free_rate` و `periods_per_year`، کنترل `iterations`/`step` در سه بهینه‌ساز و اعتبارسنجی عددی/ابعادی کامل ورودی‌های `black_litterman_posterior` با حذف محاسبه تکراری ماتریس میانی.
- آزمون جامع: `tests/test_stage14_portfolio_deep.py` با ۶۴ آزمون شامل مقادیر دستی (کوواریانس نمونه، واریانس/نوسان سبد، HHI، سهم ریسک، بهینه ریسک‌برابر تحلیلی ۲/۳ و ۱/۳، حل بسته بلک-لیترمن `10.05/101`، بازیابی دقیق ضرایب فاما-فرنچ)، قراردادهای رد ورودی و رگرسیون صریح دو نقص بالا.
- نتیجه اجرای واقعی: هر ۲ قابلیت مرحله ۱۴ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۳۳۰ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE14_ACCEPTANCE_20261227T103517Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۴ اعلام نمی‌شود.

## بازبینی عمیق مرحله ۱۵ (مشتقات) — 2026-12-27

- دامنه: هر سه ماژول `src/derivatives/pricing.py`، `market_data.py` و `engine.py` خط‌به‌خط بازخوانی و همه توابع عمومی آزمون شدند.
- نقص واقعی پیدا و رفع شد: در `pricing.py` تابع‌های `forward_price`، `swap_fixed_rate` و `black_scholes` مقادیر غیرمتناهی را بی‌صدا می‌پذیرفتند؛ مثلاً `forward_price(100, float('nan'), 1)` قیمت `nan` برمی‌گرداند و `rate='x'` خطای خام `TypeError` می‌داد. اکنون اعتبارسنجی عددی سختگیرانه (`_finite`/`_positive` با رد `bool` و مقادیر غیرمتناهی) روی نرخ، بازده سود، سررسید، برنامه‌های تنزیل و کنترل‌های حل عددی اعمال می‌شود.
- نقص دوم رفع شد: در `market_data.py` مقدار `NaN` برای `strike`، `multiplier` و `implied_volatility` به‌دلیل رفتار مقایسه‌های `NaN` معتبر شمرده می‌شد و `validate_option_quote` نیز برای `bid=NaN` پاسخ `valid: True` با میانه `NaN` می‌داد. اکنون کدهای `INVALID_STRIKE_OR_MULTIPLIER`، `INVALID_IV`، `INVALID_POINT`، `INVALID_RECORD` و `NON_FINITE_OR_NON_NUMERIC_INPUT` صریح برگردانده می‌شوند و `term_structure` نقاط غیرقابل‌استفاده را به‌جای تولید میانه `NaN` نادیده می‌گیرد.
- آزمون جامع: `tests/test_stage15_derivatives_deep.py` با ۵۷ آزمون شامل بنچمارک کتابی بلک-شولز (`10.450583…` و `5.573526…`)، تطابق کامل گریک‌ها بین دو ماژول، اتحاد پوت-کال، حدهای سررسید صفر و نوسان صفر، سقف/کف قیمت در حل نوسان ضمنی، طبقه‌بندی ساختار زمانی و رگرسیون صریح نقص‌های بالا.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۵ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۳۸۷ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE15_ACCEPTANCE_20261227T103644Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۵ اعلام نمی‌شود.

## بازبینی عمیق مرحله ۱۶ (مالی رفتاری) — 2026-12-27

- دامنه: هر سه ماژول `src/behavioral_finance/master_catalog.py`، `engine.py` و `repository.py` بازخوانی و همه توابع عمومی آزمون شدند؛ ماژول `engine.py` پیش از این حتی در فهرست فایل‌های رکورد مرحله ۱۶ ثبت نشده بود و اکنون افزوده شد.
- نقص واقعی پیدا و رفع شد: در `assess_biases` مقدار بولی `True` با `float(True)=1.0` به‌عنوان نمره پذیرفته می‌شد و وضعیت `ASSESSED` با نمره کامل ۱.۰ می‌ساخت؛ یعنی از یک داده غیرعددی، ارزیابی جعلی تولید می‌شد. هم‌چنین نمره‌های غیرقابل‌تبدیل مانند لیست، خطای خام `TypeError` می‌دادند. اکنون `bool` و هر مقدار غیرعددی/غیرمتناهی با `ValueError('Invalid score for …')` رد می‌شود.
- آزمون جامع: `tests/test_stage16_behavioral_deep.py` با ۴۲ آزمون شامل کاتالوگ ۹ سوگیری تأییدشده، مرجع حل‌نشده ۱۶.۱۰، اعتبارسنجی کامل شواهد (فیلدهای الزامی، مهر زمانی ISO-8601، بازه `[0,1]`، رد `bool`/`NaN`/`inf`)، وضعیت‌های `AWAITING_EVIDENCE`/`EVIDENCE_RECORDED_NOT_DIAGNOSIS`/`UNAVAILABLE`/`INSUFFICIENT_EVIDENCE`، میانگین گزارش، عدم تغییر ورودی و ذخیره‌سازی اختیاری به‌صورت NULL، همراه با رگرسیون صریح نقص بالا.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۶ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۴۲۹ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE16_ACCEPTANCE_20261227T103748Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۶ اعلام نمی‌شود.

## بازبینی عمیق مرحله ۱۷ (بک‌تست) — 2026-12-27

- دامنه: هر سه ماژول ثبت‌شده `src/backtest/engine.py`، `validation.py` و `repository.py` خط‌به‌خط بازخوانی و همه توابع عمومی آزمون شدند.
- نقص واقعی اول پیدا و رفع شد: در `BacktestRepository.record_fill` مقدار `NaN` برای تعداد، قیمت یا کارمزد از شرط‌های مقایسه‌ای عبور می‌کرد (چون مقایسه `NaN` همیشه نادرست است) و سپس درج در SQLite با خطای خام `IntegrityError: NOT NULL constraint failed` شکست می‌خورد؛ همین وضع برای `save_run` و کارمزد `NaN` وجود داشت. اکنون هر دو مسیر پیش از هر نوشتن با `_number` متناهی/غیربولی اعتبارسنجی می‌شوند و `ValueError` صریح می‌دهند؛ آزمایش نشان داد هیچ سطری نوشته نمی‌شود.
- نقص واقعی دوم پیدا و رفع شد: `performance_metrics` برای بازده ۱۰۰٪- (زیان کامل و معتبر در معامله بدون اهرم) به‌دلیل الزام «ارزش سرمایه مثبت» در `maximum_drawdown` با خطا متوقف می‌شد. اکنون مسیر سرمایه می‌تواند به صفر برسد و افت ۱۰۰٪ به‌درستی گزارش می‌شود؛ بازده کمتر از ۱۰۰٪- با پیام صریح رد می‌شود. هم‌چنین `periods_per_year` و اندازه‌های `walk_forward_splits` مقادیر بولی را نمی‌پذیرند.
- سخت‌سازی: `validate_market_history` و `validate_historical_universe` برای ردیف‌های غیردیکشنری به‌جای `AttributeError` خام، کد `INVALID_ROW` یا `ValueError` مشخص برمی‌گردانند.
- آزمون جامع: `tests/test_stage17_backtest_deep.py` با ۶۰ آزمون شامل محاسبات دستی بازده، افت سرمایه، معیارهای کارایی، اجرای بک‌تست با هزینه، تقسیم‌بندی واک‌فوروارد، مقایسه با شاخص، اعتبارسنجی تاریخ بازار/زمان‌بندی سیگنال/جهان تاریخی و رگرسیون صریح نقص‌های بالا.
- نتیجه اجرای واقعی: هر ۳ قابلیت مرحله ۱۷ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۴۸۹ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE17_ACCEPTANCE_20261227T103920Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۷ اعلام نمی‌شود.

## بازبینی عمیق مرحله ۱۸ (شایستگی تحلیل‌گر) — 2026-12-27

- دامنه: هر دو ماژول ثبت‌شده `src/analyst_knowledge/evidence.py` و `src/analyst_knowledge/engine.py` خط‌به‌خط بازخوانی شدند؛ `engine.py` (کاتالوگ ۲۰ شایستگی، ارزیابی دانش و ارزیابی شواهد شایستگی) پیش از این در فهرست فایل‌های رکورد مرحله ۱۸ نبود و اکنون افزوده شد.
- نقص واقعی اول پیدا و رفع شد: در `assess_knowledge` مقدار بولی `True` با `float(True)=1.0` به‌عنوان نمره کامل پذیرفته می‌شد و وضعیت `ASSESSED` با نمره ۱.۰ می‌ساخت؛ در آزمایش واقعی `assess_knowledge({'شناخت تحلیل تکنیکال': True})` دقیقاً `{'status': 'ASSESSED', 'score': 1.0}` برگرداند. اکنون `bool` با `ValueError('Invalid score …')` رد می‌شود.
- نقص واقعی دوم پیدا و رفع شد: `assess_competency_evidence` و `validate_assessment` همان مشکل را داشتند و علاوه بر آن نمره‌های غیرقابل‌تبدیل مانند لیست، خطای خام `TypeError: float() argument must be …` می‌دادند و `confidence` بولی نیز به ۱.۰ تبدیل می‌شد. اکنون هر سه مسیر، `bool` و مقادیر غیرعددی، غیرمتناهی و خارج از بازه `[0,1]` را برای `score` و `confidence` با `ValueError` صریح رد می‌کنند.
- نقص واقعی سوم پیدا و رفع شد: `CompetencyRepository.save` نمره را با `float()` تبدیل می‌کرد اما `confidence` را خام ذخیره می‌کرد؛ در نتیجه رشته عددی معتبر مانند `"0.25"` که اعتبارسنجی آن را می‌پذیرفت، به‌صورت متن در پایگاه داده می‌نشست. اکنون `confidence` پیش از درج به عدد اعشاری نرمال می‌شود.
- آزمون جامع: `tests/test_stage18_competency_deep.py` با ۵۶ آزمون شامل کاتالوگ دقیق ۲۰ شایستگی در سه بخش ۷/۷/۶، قالب مرجع‌های `18.1.1` تا `18.3.6`، قرارداد وضعیت‌های `UNASSESSED`/`INSUFFICIENT_EVIDENCE`/`EVIDENCE_ASSESSED`، الزام کامل شواهد و منبع و مهر زمانی، بازه‌های اعتبارسنجی `score`/`confidence`، ذخیره‌سازی واقعی در SQLite با شمارش `summary` بر پایه نوع ارزیابی، و رگرسیون صریح سه نقص بالا.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۸ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۵۴۵ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE18_ACCEPTANCE_20261227T104030Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۸ اعلام نمی‌شود.

## بازبینی عمیق مرحله ۱۹ (گزارش‌دهی) — 2026-12-27

- دامنه: همه ماژول‌های `src/reporting/` بازخوانی شدند: `engine.py`، `provenance.py`، `api_contract.py`، `research_bundle.py` و `repository.py`. دو ماژول `engine.py` و `research_bundle.py` پیش از این در فهرست فایل‌های رکورد مرحله ۱۹ نبودند و اکنون افزوده شدند.
- نقص واقعی اول پیدا و رفع شد: در `build_integrated_research_report` اگر `feature_metadata` در داده بنیادی فهرست بود (نه دیکشنری)، فراخوانی `.values()` خطای خام `AttributeError: 'list' object has no attribute 'values'` می‌داد و کل ساخت گزارش را متوقف می‌کرد. اکنون به‌جای آن، ایراد سازگاری `fundamental_features_feature_metadata_must_be_an_object` در گزارش ثبت می‌شود.
- نقص واقعی دوم پیدا و رفع شد: اگر `source_ids` در داده بازار یک رشته بود، کد آن را کاراکتر‌به‌کاراکتر پیمایش می‌کرد و برای `"TSE"` سه منبع جعلی با شناسه‌های `T`، `S` و `E` می‌ساخت؛ این نقض مستقیم سیاست «هیچ داده ساختگی» است. اکنون فقط فهرست واقعی شناسه‌ها پذیرفته می‌شود و رشته با ایراد `market_indicators_source_ids_must_be_a_list` رد می‌شود.
- نقص واقعی سوم پیدا و رفع شد: `validate_report` گزارش دستکاری‌شده را معتبر اعلام می‌کرد؛ عنوان خالی، `sources` غیرفهرستی، `metadata` غیردیکشنری و `report_type` ناهماهنگ با `reference_id` همگی `{'valid': True}` می‌گرفتند. اکنون هر چهار حالت با `ValueError`/`TypeError` مشخص رد می‌شود.
- نقص واقعی چهارم پیدا و رفع شد: `ReportingRepository.save_version` بدنه گزارش را نوع‌سنجی نمی‌کرد و یک رشته یا عدد خام را به‌عنوان JSON معتبر در جدول `analytical_reports` ذخیره می‌کرد. اکنون با `TypeError('report must be an object')` رد می‌شود و هیچ سطری نوشته نمی‌شود.
- آزمون جامع: `tests/test_stage19_reporting_deep.py` با ۷۵ آزمون شامل کاتالوگ ۱۲ نوع گزارش، قرارداد ساخت گزارش، رد گزارش‌های دستکاری‌شده، اعتبارسنجی منبع با مهر زمانی آگاه از منطقه زمانی، بردار شناخته‌شده SHA-256 برای هش کانونیک، قرارداد پاسخ فقط‌خواندنی و الزام غیرفعال بودن اجرای سفارش، دروازه‌های ارزیابی مدل (خارج از نمونه زمانی و محافظ نشت) و برچسب غیرعلی، استخراج منابع قابل ردیابی، نسخه‌بندی گزارش، و اجرای زمان‌بندی با نرمال‌سازی منطقه زمانی، همراه با رگرسیون صریح چهار نقص بالا.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۹ `UNIT_VERIFIED`؛ کل مجموعه آزمون ۱۶۲۰ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE19_ACCEPTANCE_20261227T104210Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۹ اعلام نمی‌شود.

## بازبینی مجدد مرحله ۱۹ با هدف کمترین ایراد — 2026-12-27

- دامنه: بازخوانی دوباره هر پنج ماژول `src/reporting/` و آزمون ورودی‌های دشوار روی `validate_report`، `validate_provenance`، `canonical_hash`، ساخت گزارش یکپارچه و مخزن گزارش.
- نقص باقی‌مانده اول پیدا و رفع شد: در `validate_report` اگر `reference_id` مقداری غیرقابل‌هش مانند فهرست بود، عضویت در دیکشنری با خطای خام `TypeError: cannot use 'list' as a dict key` شکست می‌خورد. اکنون نوع رشته پیش از بررسی احراز می‌شود و پیام صریح `Unknown report reference` برمی‌گردد.
- نقص باقی‌مانده دوم پیدا و رفع شد: در `validate_provenance` یک مهر زمانی با نوع نادرست (مثلاً عدد) هم‌زمان دو ایراد `MISSING` و `INVALID` تولید می‌کرد؛ اکنون فقط یک ایراد `MISSING` ثبت می‌شود و `INVALID` مخصوص رشته‌های غیرقابل‌تجزیه است.
- آزمون جامع: `tests/test_stage19_reporting_deep.py` به ۸۰ آزمون رسید؛ پنج آزمون تازه شامل چهار حالت مرجع غیررشته‌ای و یک آزمون ثبت یک‌باره ایراد نوع نادرست مهر زمانی.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۹ `UNIT_VERIFIED` با ۸۴ آزمون موفق در اجرای ابزار پذیرش؛ کل مجموعه آزمون ۱۶۲۵ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE19_ACCEPTANCE_20261227T104604Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۹ اعلام نمی‌شود.

## بازبینی مجدد مرحله ۱۸ با همان عمق — 2026-12-27

- دامنه: بازخوانی دوباره `src/analyst_knowledge/evidence.py` و `src/analyst_knowledge/engine.py` و آزمون ورودی‌های دشوار روی اعتبارسنجی ارزیابی، ذخیره‌سازی شواهد شایستگی و ارزیابی مبتنی بر شواهد.
- نقص باقی‌مانده اول پیدا و رفع شد: متنی بودن فیلدهای شواهد بررسی نمی‌شد؛ مقدار فهرستی برای `evidence` از اعتبارسنجی عبور می‌کرد و سپس در درج پایگاه داده با خطای خام `ProgrammingError: Error binding parameter 7: type 'list' is not supported` شکست می‌خورد. اکنون `evidence`، `source` و `assessor` باید رشته غیرخالی باشند و پیام صریح `invalid evidence`/`invalid source`/`invalid assessor` برمی‌گردد.
- نقص باقی‌مانده دوم پیدا و رفع شد: شواهد فقط فاصله مانند `'   '` معتبر شمرده می‌شد و در پایگاه داده به‌عنوان شاهد ثبت می‌شد؛ اکنون چنین مقداری رد می‌شود و ردیابی واقعی الزامی است.
- نقص باقی‌مانده سوم پیدا و رفع شد: `assessor` عددی و `assessed_at` غیررشته‌ای پذیرفته و بی‌صدا به متن تبدیل می‌شدند؛ اکنون هر دو با `ValueError` صریح رد می‌شوند و خطای تجزیه تاریخ نیز پیام `invalid assessed_at` می‌دهد.
- نقص باقی‌مانده چهارم پیدا و رفع شد: `assess_competency_evidence` شواهد غیرمتنی را `EVIDENCE_ASSESSED` ثبت می‌کرد؛ یعنی از یک فیلد شواهد نامعتبر، ارزیابی ساخته می‌شد. اکنون چنین حالتی `INSUFFICIENT_EVIDENCE` می‌گیرد و شمارش ارزیابی‌شده صفر می‌ماند. هم‌چنین `CompetencyRepository.save` مرجع غیررشته‌ای را با پیام روشن رد می‌کند.
- آزمون جامع: `tests/test_stage18_competency_deep.py` به ۶۸ آزمون رسید؛ دوازده آزمون تازه برای هفت حالت شواهد نامعتبر، سه حالت شواهد غیرمتنی در ارزیابی، رد شواهد غیرقابل‌ردیابی در ذخیره‌سازی و رد مرجع غیررشته‌ای.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۸ `UNIT_VERIFIED` با ۷۴ آزمون موفق در اجرای ابزار پذیرش؛ کل مجموعه آزمون ۱۶۳۷ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE18_ACCEPTANCE_20261227T105316Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۸ اعلام نمی‌شود.

## بازبینی سوم مرحله ۱۹ با همان عمق — 2026-12-27

- دامنه: بازآزمون ماژول‌های `src/reporting/` با تمرکز بر مسیرهای منابع و قرارداد پاسخ که در دو بازبینی پیشین کمتر سنجیده شده بودند.
- نقص باقی‌مانده اول پیدا و رفع شد: در ساخت گزارش یکپارچه، هر ورودی `feature_metadata` که `source_id` نداشت یا فقط فاصله بود، یک رکورد منبع با شناسه `None` یا خالی تولید می‌کرد؛ یعنی منبعی بدون هویت قابل ردیابی در گزارش ثبت می‌شد. اکنون چنین رکوردی کنار گذاشته می‌شود و ایراد `fundamental_features_source_id_missing` ثبت می‌گردد.
- نقص باقی‌مانده دوم پیدا و رفع شد: شناسه منبع تکراری در داده بازار یا فراداده بنیادی، رکوردهای منبع تکراری در گزارش می‌ساخت و فهرست منابع را متورم می‌کرد. اکنون رکوردهای دقیقاً یکسان در فهرست منابع یکتا می‌شوند و ترتیب اصلی حفظ می‌شود.
- نقص باقی‌مانده سوم پیدا و رفع شد: `research_snapshot_response` نسخه طرح‌واره پاکت پاسخ را همیشه `1.0` اعلام می‌کرد حتی اگر خود عکس فوری نسخه دیگری اعلام کرده بود؛ این ناهماهنگی می‌توانست مصرف‌کننده را گمراه کند. اکنون نسخه ناهماهنگ با `ResearchResponseContractError('unsupported snapshot schema_version')` رد می‌شود.
- آزمون جامع: `tests/test_stage19_reporting_deep.py` به ۸۳ آزمون رسید؛ سه آزمون تازه برای منابع بدون شناسه، یکتاسازی منابع تکراری و رد نسخه طرح‌واره ناشناخته.
- نتیجه اجرای واقعی: قابلیت مرحله ۱۹ `UNIT_VERIFIED` با ۸۷ آزمون موفق در اجرای ابزار پذیرش؛ کل مجموعه آزمون ۱۶۴۰ passed، ۱ skipped و ۱۷ subtests passed.
- گزارش‌ها: `PROJECT_CONTROL/STAGE_ACCEPTANCE/STAGE19_ACCEPTANCE_20261227T105834Z.json` و `.md`.
- CI شاخه: در انتظار نتیجه. Termux: `NOT_RUN`. منبع واقعی: `AWAITING_SOURCE`. تکمیل مرحله ۱۹ اعلام نمی‌شود.

## ثبت شاهد CI شاخه برای آخرین وضعیت — 2026-12-27

- گردش‌کار `BEHZAD_AI CI` روی شاخه `agent/stage01-acceptance-gate` و روی همان کامیت `50f2cd29598e99ddd3da59c21b5ea8acbeddafd3` با نتیجه `success` پایان یافته است (شناسه اجرا `52098309704`، زمان شروع `2026-12-27T10:58:44Z`، نشانی `https://github.com/Behzadk82/BEHZAD_AI/actions/runs/52098309704`).
- اجراهای پیشین همین شاخه برای کامیت‌های مراحل ۱۴ تا ۱۸ نیز با نتیجه `success` ثبت شده‌اند؛ دو اجرا با وضعیت `cancelled` مربوط به اجراهای هم‌زمان است و شکست آزمون نیست.
- این شاهد، دروازه «مشاهده نتیجه CI» را برای این کامیت می‌بندد، اما اجرای Termux روی پایگاه عملیاتی و پذیرش منبع واقعی همچنان باز است و تکمیل هیچ مرحله‌ای اعلام نمی‌شود.
