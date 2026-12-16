# وضعیت مراحل — 2026-12-16

## آخرین شواهد عملیاتی DB-02/DB-05

گزارش محلی `DB02_DB05_OPERATIONAL_SYNC_20261216T083419Z.json`: DB-02 با 4,655 ابزار، 283 رجیستری جدید و 566 alias بدون ابهام اجرا شد. DB-05 در پایلوت 5 ابزار، 3,133 رکورد تاریخچه درج کرد؛ rejected=0، duplicates=0 و errors=0. Backup verification و SQLite integrity هر دو PASS و FK violations=0.

وضعیت DB-02 به‌روزرسانی شد: اجرای reconciliation روی SQLite اصلی موفق است؛ تکمیل لینک شرکت/ناشر و پذیرش هویت‌های فاقد شواهد همچنان باز است. DB-05: پایلوت عملیاتی PASS؛ پوشش کل ابزارها و کنترل کیفیت تاریخچه همچنان IN_PROGRESS. این گزارش فقط در گوشی تولید شده و به معنای انتقال دیتابیس به GitHub نیست.

## وضعیت اجرایی

| حوزه | وضعیت | شواهد / مانع |
|---|---|---|
| هسته مرکزی و SQLite gateway | CODE_VERIFIED | migration، backup، health check و آزمون‌ها |
| CI Python 3.11 | PASS | اجرای GitHub Actions |
| CI Python 3.12 | PASS | اجرای GitHub Actions |
| CI Python 3.13 | PASS | اجرای GitHub Actions؛ 536 passed، 3 skipped |
| DB-01 | PARTIALLY_ACCEPTED | integrity ok، FK violations=0؛ تکمیل عملیاتی هنوز اثبات نشده |
| DB-02 | IN_PROGRESS | reconciliation فقط TSETMC، backup-gated و محافظ هویت verified؛ اجرای apply روی SQLite اصلی AWAITING_DEVICE؛ اختلاف snapshot 4,655 در برابر 4,372 |
| DB-03 | IN_PROGRESS | دریافت خام و provenance نیازمند تکمیل و آزمون منبع واقعی |
| DB-04 | IN_PROGRESS | 11,269 market_data_records در snapshot؛ 7,340 observation_time خالی در snapshot اولیه |
| DB-05 | IN_PROGRESS | migrationهای 0030/0031 و API بازیابی در CI PASS؛ اسکریپت یکپارچه اجرای محلی اضافه؛ اجرای واقعی روی SQLite گوشی و پوشش تاریخی AWAITING_DEVICE |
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
