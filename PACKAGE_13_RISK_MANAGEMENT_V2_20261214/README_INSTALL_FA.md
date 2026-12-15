# نصب بسته مرحله 13

۱. ZIP را در پوشه Download قرار دهید.
۲. در Termux اجرا کنید:

```bash
cd /storage/emulated/0/Download/BEHZAD_AI || exit 1
unzip -o /storage/emulated/0/Download/PACKAGE_13_RISK_MANAGEMENT.zip -d .
python PACKAGE_13_RISK_MANAGEMENT/INSTALL_PACKAGE_13.py
```

Installer ریشه پروژه را شناسایی می‌کند، پیش از تغییر دیتابیس از SQLite پشتیبان می‌گیرد، فایل‌های بسته را ادغام می‌کند و Migrationها را از طریق `src.core.database.Database` اجرا می‌کند. در صورت نبودن هسته اصلی، اجرای نصب متوقف می‌شود و مسیرهای تشخیصی چاپ می‌شوند. پذیرش داده زنده تا زمان اتصال منبع واقعی `AWAITING_SOURCE` باقی می‌ماند.
