# بسته DB-03 — دریافت و ذخیره خام و استاندارد داده بازار

## دامنه
این بسته دریافت واقعی Market Watch از TSETMC را به جدول‌های موجود `market_data_batches`، `market_data_records`، `market_data_quality_issues` و `market_data_source_status` متصل می‌کند. هیچ جدول یا ستونی ایجاد، حذف یا تغییر داده نمی‌شود.

## قواعد
- اجرای پیش‌فرض فقط Schema را بررسی می‌کند و شبکه/دیتابیس را تغییر نمی‌دهد.
- `--apply` ابتدا SQLite را پشتیبان‌گیری می‌کند، سپس Market Watch واقعی را دریافت و ذخیره می‌کند.
- Payload هر نماد در `raw_json` حفظ می‌شود؛ `normalized_json` فیلدهای شناخته‌شده را بدون حدس واحد یا تعدیل نگاشت می‌کند.
- واحد قیمت/حجم، ارز و وضعیت تعدیل حدس زده نمی‌شود.
- زمان منبع فقط در صورت وجود فیلدهای تاریخ و زمان خام در normalized payload حفظ می‌شود؛ به timestamp ساختگی تبدیل نمی‌شود.
- این بسته فقط Market Watch را پوشش می‌دهد؛ تاریخچه روزانه، حقیقی/حقوقی، سهامداران و Codal در بسته‌های مرتبط بعدی‌اند.
- TSETMC CDN در این پروژه منبع غیررسمی و مستندنشده است.
- ساختار JSON کامل پاسخ سطح منبع در `market_data_batches.metadata_json` و Payload هر ابزار در `market_data_records.raw_json` ذخیره می‌شود. بایت‌های خام HTTP و Headerها در Adapter فعلی در دسترس نیستند و ذخیره نمی‌شوند.

## اجرا در Termux
از ریشه پروژه:
```bash
unzip -o /storage/emulated/0/Download/BEHZAD_AI_DB03_RAW_INGEST.zip
python BEHZAD_AI_DB03_RAW_INGEST/ingest_market_watch.py --db database/behzad_ai.sqlite3
python BEHZAD_AI_DB03_RAW_INGEST/ingest_market_watch.py --db database/behzad_ai.sqlite3 --apply
```
نام پوشه را مطابق خروجی unzip تنظیم کنید.

## معیار پذیرش
- خروجی `status=PASS`؛ اگر بعضی ردیف‌ها رد شوند `PARTIAL` است و پذیرش کامل محسوب نمی‌شود.
- `inserted + duplicates + rejected = records_seen`
- `integrity_check=ok` و صفر بودن خطاهای FK
- Batch و رکوردهای `market_watch` مستقل قابل بازیابی باشند.
- اجرای مجدد نباید رکورد تکراری بسازد.

ارسال خروجی JSON اجرای Termux برای پذیرش لازم است؛ تست بسته به‌تنهایی پذیرش عملیاتی نیست.
