# PACKAGE_02_INDICATORS

این بسته یکپارچه مرحله دوم BEHZAD_AI است. اتصال زنده به منابع داده طبق دستور پروژه تا انتهای برنامه به تعویق افتاده است.

- هسته و دیتابیس مرکزی موجود حفظ می‌شود.
- هیچ دیتابیس جدید یا Migration ایجاد نمی‌شود.
- تمام ماژول‌های اندیکاتور در `src/indicators/` همراه رجیستری یکپارچه ارائه شده‌اند.
- ۲۵ اندیکاتور اختصاصی بازار ایران دارای شناسه اجرایی مستقل هستند.
- شناسه‌های مرجع مادر مستقل باقی می‌مانند؛ نام‌های تکراری می‌توانند به یک محاسبه مشترک متصل شوند.
- Iceberg Detection بدون داده زمانی واقعی دفتر سفارش، `awaiting_source` است و تشخیص قطعی تولید نمی‌کند.
- DOM، Footprint و Time & Sales از OHLCV روزانه ساخته نمی‌شوند.

## نصب در Termux

```bash
cd /storage/emulated/0/Download/BEHZAD_AI
unzip -o PACKAGE_02_INDICATORS.zip -d /tmp/behzad_package02
python /tmp/behzad_package02/INSTALL_PACKAGE_02.py --project-root "$PWD"
```

گزارش نصب در `PROJECT_CONTROL/PACKAGE_02_INSTALL_REPORT.json` ثبت می‌شود. نصب‌کننده قبل از جایگزینی فایل‌ها نسخه پشتیبان می‌گیرد و Migration اجرا نمی‌کند.
