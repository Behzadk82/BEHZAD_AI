# وضعیت عملیاتی BEHZAD_AI — 2026-12-16

## کنترل کیفیت کد و CI

| مورد | وضعیت |
|---|---|
| GitHub Actions | فعال |
| Python 3.11 | PASS |
| Python 3.12 | PASS |
| Python 3.13 | PASS |
| آخرین مجموعه آزمون تأییدشده | 531 passed، 3 skipped در هر نسخه |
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
| Migration history | 29 migration ثبت‌شده |
| DB-01 | PARTIALLY_ACCEPTED؛ سلامت فیزیکی PASS، تکمیل عملیاتی هنوز اثبات نشده |
| DB-02 | IN_PROGRESS؛ تطبیق 4,655 ابزار عملیاتی با 4,372 رکورد رجیستری هویت لازم است |
| DB-03 | IN_PROGRESS؛ دریافت خام و پوشش منبع باید با شواهد عملیاتی تکمیل شود |
| DB-04 | IN_PROGRESS؛ 11,269 رکورد market_data_records، شامل 7,340 رکورد با observation_time خالی در snapshot ممیزی |

هیچ شناسه شرکت، ISIN، نوع ابزار، واحد قیمت/حجم یا زمان مشاهده‌ای بدون سند معتبر ساخته نمی‌شود. فقدان منبع واقعی با AWAITING_SOURCE ثبت می‌شود.

## وضعیت مراحل اصلی

- Stage 8 AI/ML: IN_PROGRESS؛ بسته‌ها و آزمون‌های کد موفق بوده‌اند، اما پذیرش منبع و زیرساخت و شواهد واقعی بازار هنوز کامل نیست.
- Stage 1 و DB-01 تا DB-04: ادامه کار طبق اولویت سند مادر.
- Stage 13 مدیریت ریسک: طبق تصمیم مالک پروژه برای انتهای برنامه محفوظ است.
- فاز رمزارز: پس از تکمیل فاز بازار سرمایه ایران.

## معیار پذیرش

هیچ مرحله‌ای صرفاً به‌دلیل وجود فایل، کلاس، رجیستری، جدول، config یا آزمون واحد Completed نمی‌شود. پذیرش نیازمند آزمون یکپارچه، داده واقعی، provenance، قابلیت بازیابی و اجرای عملیاتی است.
