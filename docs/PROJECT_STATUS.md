# وضعیت عملیاتی BEHZAD_AI — 2026-12-16

## آخرین اجرای عملیاتی SQLite گوشی — DB-02/DB-05

گزارش `DB02_DB05_OPERATIONAL_SYNC_20261216T083419Z.json`:

| کنترل | نتیجه |
|---|---|
| DB-02 reconciliation | APPLIED؛ 4,655 ابزار اسکن، 283 رجیستری جدید، مجموع 4,655 |
| TSETMC aliases | 566 مورد درج‌شده؛ بدون ابهام یا تعارض |
| DB-05 تاریخچه آزمایشی | 5 ابزار تلاش‌شده؛ 3,133 رکورد درج‌شده |
| رد/تکرار/خطای دریافت | صفر / صفر / صفر |
| پشتیبان پیش از تغییر | PASS؛ 46,329,856 بایت؛ integrity ok؛ FK violations=0 |
| سلامت SQLite پس از اجرا | PASS؛ integrity ok؛ FK violations=0؛ 31 migration |

این نتیجه پذیرش عملیاتی اولیه DB-02 و موفقیت پایلوت DB-05 است، نه تکمیل DB-05. پوشش کل 4,655 ابزار، عمق و پیوستگی تاریخچه، اعتبار فیلدها و کیفیت منبع هنوز باید سنجیده شود. اجرای گوشی فقط در فایل SQLite محلی انجام شده و این داده‌ها هنوز با شواهد قابل‌اتکا در CI/GitHub موجود نیستند.

## کنترل کیفیت کد و CI

| مورد | وضعیت |
|---|---|
| GitHub Actions | فعال |
| Python 3.11 | PASS |
| Python 3.12 | PASS |
| Python 3.13 | PASS |
| آخرین مجموعه آزمون تأییدشده | 549 passed، 3 skipped در هر نسخه |
| کامپایل src و tests | PASS |
| ساخت React dashboard | PASS |
| ساخت Docker image برای API پایدار | PASS |
| ساخت Docker image برای dashboard/Nginx و nginx -t | PASS |
| اعتبارسنجی Docker Compose | PASS |
| اجرای end-to-end API و dashboard با SQLite موقت | PASS |
| آزمون اتمیک‌بودن migration و rollback | PASS |
| آزمون DB-02 reconciliation با backup و حفاظت از هویت تأییدشده | PASS |
| آزمون حفظ هویت تأییدشده در refresh موقت | اضافه و در CI تأییدشده |
| آزمون ذخیره خام market-watch و idempotency | PASS در CI
| آزمون اتصال درست quality issue و تفکیک duplicate از constraint error | PASS در CI |

آزمون end-to-end کانتینرها با SQLite موقتِ فقط schema موفق است؛ این شواهد اتصال واقعی به SQLite گوشی یا داده بازار نیست. استقرار روی سرور اصلی و پذیرش منبع بازار همچنان باز است.

## پایگاه داده

| حوزه | وضعیت |
|---|---|
| SQLite integrity_check | PASS در گزارش read-only دستگاه |
| Foreign-key violations | صفر در گزارش دستگاه |
| Migration history | 31 migration ثبت‌شده |
| DB-01 | PARTIALLY_ACCEPTED؛ سلامت فیزیکی PASS، تکمیل عملیاتی هنوز اثبات نشده |
| DB-02 | IN_PROGRESS؛ reconciliation محلی 4,655 ابزار و رجیستری 4,655 ردیفی اجرا شده؛ migration 0033 در GitHub آزمون شده اما هنوز روی گوشی اعمال نشده؛ هویت‌ها provisional و issuer/company باز است |
| DB-03 | IN_PROGRESS؛ market-watch و quote مسیر ذخیره canonical در market_data_records دارند؛ sync و اجرای عملیاتی روی SQLite اصلی باز است |
| DB-04 | IN_PROGRESS؛ نگاشت محافظه‌کارانه quote/market-watch اضافه شده؛ زمان مشاهده و واحد/ارز بدون قرارداد معتبر تأیید نمی‌شوند؛ اجرای محلی نسخه جدید باز است |
| DB-05 | IN_PROGRESS؛ migrationهای 0030–0032، checkpoint قابل‌ادامه و دریافت قابل retry در GitHub؛ پایلوت گوشی 5 ابزار/3,133 رکورد؛ دانلود کامل تاریخچه هنوز شواهد پایان ندارد |

تطبیق DB-02 اکنون فقط رکوردهای منبع TSETMC را وارد رجیستری می‌کند و منابع دیگر را رد می‌کند. هیچ شناسه شرکت، ISIN، نوع ابزار، واحد قیمت/حجم، تقویم یا زمان مشاهده‌ای بدون سند معتبر ساخته نمی‌شود. فقدان منبع واقعی با AWAITING_SOURCE ثبت می‌شود.

## وضعیت مراحل اصلی

- Stage 8 AI/ML: IN_PROGRESS؛ بسته‌ها و آزمون‌های کد موفق بوده‌اند، اما پذیرش منبع و زیرساخت و شواهد واقعی بازار هنوز کامل نیست.
- Stage 1 و DB-01 تا DB-05: ادامه کار طبق اولویت سند مادر.
- Stage 13 مدیریت ریسک: طبق تصمیم مالک پروژه برای انتهای برنامه محفوظ است.
- فاز رمزارز: پس از تکمیل فاز بازار سرمایه ایران.

## معیار پذیرش

هیچ مرحله‌ای صرفاً به‌دلیل وجود فایل، کلاس، رجیستری، جدول، config یا آزمون واحد Completed نمی‌شود. پذیرش نیازمند آزمون یکپارچه، داده واقعی، provenance، قابلیت بازیابی و اجرای عملیاتی است.


اسکریپت عملیاتی یکپارچه: `scripts/db02_db05_operational_sync.py`؛ اجرای پیش‌فرض فقط dry-run است. برای اعمال، ابتدا نسخه محلی را با مخزن همگام کنید و سپس `--apply` را اجرا کنید. این اسکریپت پیش از migration پشتیبان می‌گیرد و تاریخچه را فقط از منبع TSETMC دریافت می‌کند؛ پذیرش منبع واقعی منوط به گزارش اجرای گوشی است.


## به‌روزرسانی کد در GitHub — 2026-12-16

- `ef71637c`: ذخیره canonical داده market-watch و quote در جدول مرکزی `market_data_records`؛ payload خام حفظ می‌شود، زمان مشاهده و واحد/ارز حدس زده نمی‌شوند.
- CI commit فوق: Python 3.11/3.12/3.13 هرکدام 548 passed و 3 skipped؛ dashboard build، API image و smoke test کانتینر PASS.
- `a5cc72e1`: دریافت DB-05 فقط برای instrumentهای متعلق به source_id مربوط به TSETMC؛ آزمون CI این commit در انتظار نتیجه است.
- SQLite گوشی هنوز تغییر نکرده و باید پس از تثبیت کد با backup و migration کنترل‌شده همگام شود.


CI commit `a5cc72e1` با 549 passed و 3 skipped در Python 3.11/3.12/3.13 و PASS کامل API/dashboard/Compose/container smoke تأیید شد. مسیر DB-03/DB-04 و فیلتر منبع DB-05 در GitHub آزمون شده‌اند؛ اعمال آن‌ها روی SQLite گوشی و پذیرش داده زنده هنوز باز است.


## DB-06 — توسعه کد در GitHub
- مسیر ذخیره خام client_type و shareholders به market_observations متصل شد.
- کلیدهای شناخته‌شده خرید/فروش حقیقی و حقوقی projection نسخه‌دار دارند؛ واحدها و ارز نامشخص باقی می‌مانند.
- داده سهامداران تا اعتبارسنجی معنای کلیدها raw_only است.
- پاسخ خالی یا خطای هر feed در source_outcomes ثبت می‌شود و کل عملیات نماد success کاذب نمی‌گیرد.
- آزمون‌های fixture/regression اضافه شده‌اند؛ این به‌معنای پذیرش داده زنده یا تکمیل DB-06 نیست.


## مرجع وضعیت به‌روز — 2026-12-24

برای آخرین وضعیت قابل اتکا، آخرین commitهای کد، شواهد CI، وضعیت Stage 08، وضعیت DB-02 تا DB-07 و گام اجرایی بعدی، به `PROJECT_CONTROL/CURRENT_EXECUTION_STATE.md` مراجعه کنید. محتوای بالاتر این فایل مربوط به تاریخ‌های قبلی و سابقه است؛ آن را بدون مقایسه با مرجع جاری، وضعیت امروز تلقی نکنید. هیچ‌یک از commitهای GitHub جایگزین آزمون روی SQLite واقعی Termux نیستند.
