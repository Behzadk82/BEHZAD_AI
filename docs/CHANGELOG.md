# تغییرات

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
