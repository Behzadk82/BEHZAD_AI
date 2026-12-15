BEHZAD_AI — PACKAGE_08_UPDATE
مرحله ۰۸ — بسته یکپارچه به‌روزشده بر اساس سورس ارسالی پروژه

نصب در Termux (دستورها را از پوشه Download اجرا کن):

cd /storage/emulated/0/Download || exit 1
unzip -o PACKAGE_08_UPDATE.zip -d BEHZAD_AI
cd BEHZAD_AI/PACKAGE_08_UPDATE || exit 1
PY="/data/data/com.termux/files/home/.behzad_ai/venvs/stage08_package03/bin/python"
"$PY" INSTALL_PACKAGE_08_UPDATE.py

نصب‌کننده:
- ابتدا از دیتابیس مرکزی SQLite و فایل‌های مقصد پشتیبان می‌گیرد.
- فقط فایل‌های Stage 08 موجود در payload را نصب/به‌روزرسانی می‌کند.
- سلامت دیتابیس مرکزی و وجود جداول موردنیاز را بررسی می‌کند.
- تعداد و گروه‌بندی مشاهدات market_observations را در گزارش ثبت می‌کند.
- وابستگی‌های Termux را import و smoke-test می‌کند.
- آزمون‌های یکپارچه Stage 08 را اجرا می‌کند.
- در صورت شکست، فایل‌های جایگزین‌شده را rollback می‌کند.

هیچ دیتابیس دوم و هیچ migration جدیدی ایجاد نمی‌شود.
دفتر وضعیت نصب زنده کاربر در صورت وجود، حفظ می‌شود.

گزارش:
PROJECT_CONTROL/STAGE08_UPDATE_INTEGRATION_REPORT.json

مهم:
موفقیت نصب و تست‌ها به‌تنهایی به معنی پذیرش داده واقعی یا زیرساخت سرور نیست.
مرحله ۰۸ تا اجرای موفق آموزش/ارزیابی با داده واقعی و استقرار/اعتبارسنجی API و Frontend در محیط سرور، IN_PROGRESS می‌ماند.
تا آن زمان مرحله ۰۹ شروع نشود.
