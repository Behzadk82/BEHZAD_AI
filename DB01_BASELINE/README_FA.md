# بسته DB-01 — ممیزی پایه و غیرمخرب پایگاه داده BEHZAD_AI

## هدف
این بسته اولین گام اجرایی تکمیل پایگاه داده است. فقط پایگاه SQLite فعلی را در حالت فقط‌خواندنی بررسی می‌کند و هیچ migration، نصب، دریافت داده، حذف، اصلاح یا تغییر schema انجام نمی‌دهد.

## اجرا در Termux
از ریشه پروژه:
```bash
cd /storage/emulated/0/Download/BEHZAD_AI
python DB01_BASELINE/audit_db01.py --db database/behzad_ai.sqlite3
```
اگر فایل را در مسیر دیگری قرار دادید:
```bash
python DB01_BASELINE/audit_db01.py --db /storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3 --out PROJECT_CONTROL/DB_AUDITS
```

## خروجی
دو فایل timestamped در `PROJECT_CONTROL/DB_AUDITS/`:
- `DB01_BASELINE_*.json`: گزارش کامل جدول‌ها، ستون‌ها، کلیدهای خارجی، ایندکس‌ها، تعداد رکوردها، وضعیت migrationها، پراکندگی observationها، پوشش تاریخچه، منابع، ingestion و کیفیت.
- `DB01_BASELINE_*.md`: خلاصه قابل‌خواندن فارسی.

## تضمین‌های ایمنی
- اتصال SQLite با `mode=ro` و `PRAGMA query_only=ON`.
- عدم اجرای هیچ دستور DDL/DML.
- SHA-256 فایل DB قبل و بعد محاسبه و برابری آن در خروجی ثبت می‌شود.
- به‌صورت پیش‌فرض DB را ایجاد نمی‌کند؛ اگر مسیر اشتباه باشد خطا می‌دهد.

## معیار تحویل DB-01
PASS فقط به معنی موفقیت اجرای ممیزی غیرمخرب است؛ به معنی کامل بودن دیتابیس یا پذیرش منابع داده نیست. وضعیت DB-01 پس از دریافت گزارش واقعی Termux تعیین می‌شود.
