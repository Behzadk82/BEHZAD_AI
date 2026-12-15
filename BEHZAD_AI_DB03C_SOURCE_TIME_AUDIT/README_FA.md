# DB-03C — بررسی فیلدهای زمان منبع و ردشدگی‌های DB-03

این بسته فقط‌خواندنی است: شبکه، تغییر داده و تغییر Schema ندارد. هدف آن استخراج نام و نمونه مقادیر فیلدهای زمان از `raw_json` و `normalized_json`، مشاهده وضعیت Batchها و فهرست خطاهای `INSTRUMENT_NOT_REGISTERED` است. هیچ قالب تاریخ، منطقه زمانی یا معنای فیلدی را حدس نمی‌زند.

## اجرا در Termux
```bash
cd /storage/emulated/0/Download/BEHZAD_AI
unzip -o /storage/emulated/0/Download/BEHZAD_AI_DB03C_SOURCE_TIME_AUDIT.zip
python BEHZAD_AI_DB03C_SOURCE_TIME_AUDIT/audit_source_time.py --db database/behzad_ai.sqlite3
```
گزارش در `PROJECT_CONTROL/DB_AUDITS/` ذخیره می‌شود. خروجی کامل JSON را برای طراحی اصلاح دقیق زمان و بازپردازش ۱۳ رکورد ارسال کنید.
