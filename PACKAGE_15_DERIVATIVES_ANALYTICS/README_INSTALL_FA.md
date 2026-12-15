# بسته مرحله ۱۵ — مشتقات

```bash
cd /storage/emulated/0/Download/BEHZAD_AI
unzip -o /storage/emulated/0/Download/PACKAGE_15_DERIVATIVES_ANALYTICS.zip -d .
python PACKAGE_15_DERIVATIVES_ANALYTICS/INSTALL_PACKAGE_15.py
python -m pytest tests/test_stage15_derivatives.py -q
```

Installer پیش از تغییر فایل‌ها از SQLite نسخه پشتیبان می‌گیرد و migration را با هسته مرکزی اجرا می‌کند. نصب فایل‌ها، وجود منبع واقعی بورس یا تکمیل مرحله را اثبات نمی‌کند.
