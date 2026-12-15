# بسته DB-03D — استانداردسازی امن جزء ساعت بازار

## نتیجه مبتنی بر DB-03C
در نمونه‌های گزارش‌شده `dEven=0` و `source_date=0`، اما `hEven` مقدارهایی مانند `122953` دارد. این بسته فقط جزء ساعت را به `HH:MM:SS` تبدیل می‌کند. تاریخ، منطقه زمانی و `observation_time` را حدس نمی‌زند.

## حفاظت‌ها
- پیش‌فرض `dry-run` است و هیچ تغییری در پایگاه داده نمی‌دهد.
- اجرای `--apply` ابتدا با SQLite Backup API نسخه پشتیبان می‌سازد، سپس فقط `normalized_json.source_time` را در تراکنش به‌روزرسانی می‌کند.
- `raw_json` دست‌نخورده می‌ماند.
- `observation_time` عمداً NULL باقی می‌ماند تا تاریخ معتبر از منبع به دست آید.
- هیچ جدول یا ستونی ساخته/حذف نمی‌شود؛ هیچ شبکه‌ای استفاده نمی‌شود.

## اجرا در Termux
```bash
cd /storage/emulated/0/Download/BEHZAD_AI
unzip -o /storage/emulated/0/Download/BEHZAD_AI_DB03D_TIME_NORMALIZATION.zip
python BEHZAD_AI_DB03D_TIME_NORMALIZATION/normalize_market_watch_time.py --db database/behzad_ai.sqlite3
```
ابتدا خروجی dry-run را بررسی کنید. اگر تعداد `planned_updates` منطقی بود:
```bash
python BEHZAD_AI_DB03D_TIME_NORMALIZATION/normalize_market_watch_time.py --db database/behzad_ai.sqlite3 --apply
```

گزارش JSON در `PROJECT_CONTROL/DB_AUDITS/` ذخیره می‌شود. اجرای apply فقط پس از تهیه backup انجام شود؛ خود ابزار این backup را ایجاد می‌کند.

## محدودیت پذیرش
این بسته DB-03 را کامل نمی‌کند. تا وقتی تاریخ مشاهده از منبع معتبر تأمین نشود، `observation_time` و هشدار مربوط به کامل نبودن timestamp باید باز بمانند. زمان دریافت سامانه نیز نباید جای زمان مشاهده بازار ثبت شود.
