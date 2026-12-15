# نصب بسته یکپارچه مرحله ۰۹ در Termux

```bash
cd /storage/emulated/0/Download || exit 1
unzip -o PACKAGE_09_MARKET_SENTIMENT_R5.zip -d BEHZAD_AI || exit 1
cd BEHZAD_AI/PACKAGE_09_MARKET_SENTIMENT || exit 1
PY="/data/data/com.termux/files/home/.behzad_ai/venvs/stage08_package03/bin/python"
"$PY" INSTALL_PACKAGE_09.py
```

نصب‌کننده ابتدا از فایل‌های در حال جایگزینی و دیتابیس مرکزی SQLite پشتیبان می‌گیرد؛ سپس overlay کامل مرحله ۰۹، Migrationهای موردنیاز، ابزار مدیریت منابع و تست‌های مرحله ۰۹ را نصب می‌کند. تست‌های رگرسیون انتخاب‌شده نیز اجرا و سلامت دیتابیس بررسی می‌شود. در صورت شکست تست یا سلامت دیتابیس، فایل‌ها و دیتابیس به نسخه پشتیبان بازگردانده می‌شوند.

پس از نصب، برای ثبت منبع و بررسی وضعیت از `scripts/stage09_source_admin.py` استفاده کنید. اجرای موفق نصب به‌تنهایی مرحله را Completed نمی‌کند؛ پذیرش منبع زنده همچنان نیازمند بررسی حقوق استفاده، اتصال واقعی مجاز، ورود داده واقعی و اعتبارسنجی کیفیت/پوشش است.
