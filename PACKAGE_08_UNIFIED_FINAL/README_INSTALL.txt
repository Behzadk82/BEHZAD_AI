BEHZAD_AI — PACKAGE_08_UNIFIED_FINAL
یک ZIP واحد و کامل برای مرحله ۰۸؛ شامل تمام فایل‌های اکوسیستم AI/ML و لایه اتصال به پروژه.

دستور نصب در Termux:

cd /storage/emulated/0/Download || exit 1
unzip -o PACKAGE_08_UNIFIED_FINAL.zip -d BEHZAD_AI
cd BEHZAD_AI/PACKAGE_08_UNIFIED_FINAL || exit 1
PY="/data/data/com.termux/files/home/.behzad_ai/venvs/stage08_package03/bin/python"
"$PY" INSTALL_PACKAGE_08_UNIFIED_FINAL.py

نصب‌کننده پیش از تغییر فایل‌ها از دیتابیس مرکزی SQLite و فایل‌های قبلی نسخه پشتیبان می‌گیرد؛ سپس کل بسته را نصب می‌کند، سلامت DB و جداول لازم را می‌سنجد، وابستگی‌های واقعی Termux را دوباره Import می‌کند و تست‌های اکوسیستم و اتصال را اجرا می‌کند.

هیچ دیتابیس دوم و هیچ migration جدیدی ساخته نمی‌شود. گزارش نهایی نصب:
PROJECT_CONTROL/STAGE08_FINAL_INTEGRATION_REPORT.json

مرحله ۰۸ تا زمان اجرای آموزش/ارزیابی با داده واقعی و پذیرش زیرساخت API/Frontend در سرور، IN_PROGRESS باقی می‌ماند.
