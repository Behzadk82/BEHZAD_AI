# بسته آزمون جامع ۱۹ مرحله BEHZAD_AI

این بسته برای اجرای یک‌باره آزمون‌های موجود پروژه و تهیه گزارش تفکیکی مراحل ۱ تا ۱۹ است. اجرای آن غیرمخرب است:
- تمام فایل‌های آزمون فعال `tests/test_*.py` را یک‌بار در یک اجرای pytest اجرا می‌کند.
- فایل‌های پشتیبان با پسوند/نام `.pre_` را وارد آزمون نمی‌کند.
- کدهای Python را بدون اجرای آن‌ها از نظر syntax بررسی می‌کند.
- SQLite را فقط با `mode=ro` باز می‌کند و `integrity_check` و `foreign_key_check` و شمار رکوردهای جداول شناخته‌شده را می‌خواند.
- هیچ migration، installer، حذف/جایگزینی فایل یا ساخت داده ساختگی انجام نمی‌دهد.
- خروجی JSON و Markdown را در `PROJECT_CONTROL/FULL_19_STAGE_AUDIT/` می‌سازد.

## نصب پیش‌نیاز در Termux

```bash
pkg update -y
pkg install python -y
python -m pip install --upgrade pip
python -m pip install pytest
```

## اجرای آزمون

فایل ZIP را در پوشه Download گوشی استخراج کنید. سپس:

```bash
cd /storage/emulated/0/Download/BEHZAD_AI
python /storage/emulated/0/Download/BEHZAD_AI_FULL_19_STAGE_TEST/RUN_FULL_19_STAGE_AUDIT.py --project .
```

اگر بسته در مسیر دیگری استخراج شده، فقط مسیر اسکریپت را مطابق محل واقعی آن تغییر دهید.

## نکته مهم

این Runner آزمون‌های موجود پروژه را اجرا می‌کند؛ خودش قابلیت‌های مفقود را پیاده‌سازی نمی‌کند و نبود آزمون اختصاصی را PASS محسوب نمی‌کند. قبولی نرم‌افزاری به‌تنهایی اثبات‌کننده اتصال زنده منابع، ورود داده واقعی، صحت عملیاتی بازار یا تکمیل مرحله نیست. دیتابیس فقط خوانده می‌شود و هیچ تغییری در آن اعمال نمی‌شود.

## فایل‌های خروجی

- `FULL_19_STAGE_AUDIT_<timestamp>.json`
- `FULL_19_STAGE_AUDIT_<timestamp>.md`

هر دو در `PROJECT_CONTROL/FULL_19_STAGE_AUDIT/` ساخته می‌شوند.
