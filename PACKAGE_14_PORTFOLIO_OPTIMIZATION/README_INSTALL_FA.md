# بسته مرحله ۱۴ — مدیریت پرتفوی

از ریشه پروژه در Termux:

```bash
cd /storage/emulated/0/Download/BEHZAD_AI
unzip -o /storage/emulated/0/Download/PACKAGE_14_PORTFOLIO_OPTIMIZATION.zip -d .
python PACKAGE_14_PORTFOLIO_OPTIMIZATION/INSTALL_PACKAGE_14.py
```

Installer قبل از تغییرات از SQLite نسخه پشتیبان می‌گیرد، payload را ادغام می‌کند، migrationهای pending را از طریق هسته مرکزی اجرا و سلامت DB را گزارش می‌کند. پس از نصب، آزمون‌ها را اجرا کنید:

```bash
python -m pytest tests/test_stage14_portfolio.py -q
```

این بسته به‌تنهایی پذیرش داده واقعی یا تکمیل مرحله را اثبات نمی‌کند.
