BEHZAD_AI — PACKAGE 08 UNIFIED (STAGE 08 ONLY)

این تنها بسته یکپارچه مرحله ۰۸ است؛ بسته‌های 08-03/04/05 مستقل نیستند و دیگر نباید جداگانه نصب شوند.

محتوا: کاتالوگ ۲۱۱ مؤلفه/۱۸ گروه/۲۲ مرجع ۷۴ تا ۹۵؛ سورس کامل پایه و V2؛ مدل‌سازی کلاسیک، deep learning، RL، feature selection، evaluation، drift، monitoring، AutoML، explainability، serving؛ پروفایل‌های Termux ARM64/Linux CPU/Linux GPU/Cloud؛ requirements، Docker/Compose، frontend، مستندات و آزمون Stage 08.

نصب در Termux:
cd /storage/emulated/0/Download || exit 1
unzip -o PACKAGE_08_UNIFIED.zip -d BEHZAD_AI
cd BEHZAD_AI/PACKAGE_08_UNIFIED || exit 1
python INSTALL_PACKAGE_08_UNIFIED.py

نصب‌کننده فقط فایل‌های متعلق به Stage 08 را ادغام می‌کند، نسخه‌های متفاوت را backup می‌گیرد و با SQLite backup API نسخه پشتیبان می‌سازد. هیچ migration یا تغییر دیتابیس انجام نمی‌دهد و هیچ بسته‌ای را bulk نصب نمی‌کند. آزمون‌ها با Python محیط Stage 08 اجرا می‌شوند، اگر pytest موجود باشد. برای صرفاً نصب فایل‌ها: python INSTALL_PACKAGE_08_UNIFIED.py --no-tests

شواهد واقعی فعلی: NetworkX 3.7 PASS؛ Gymnasium 1.4.0 PASS؛ Plotly 6.5.0 PASS؛ NLTK 3.9.2 distribution present but import failed due to missing regex, AWAITING_SOURCE.

وجود ۲۱۱ رکورد به معنی نصب ۲۱۱ بسته نیست؛ ابزارهای ابری، GPU، سرویس‌ها، IDEها، استانداردها و سخت‌افزار بر اساس نوع اجرا دسته‌بندی می‌شوند. اتصال داده‌های پروژه/هسته مرکزی و پذیرش نهایی دیتابیس پس از نصب و بازبینی پیاده‌سازی انجام می‌شود. مرحله ۰۹ شروع نمی‌شود.
