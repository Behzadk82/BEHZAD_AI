PACKAGE 08-05 — Plotly visualization runtime

هدف: نصب Plotly در محیط مجازی اختصاصی مرحله ۰۸ و اجرای آزمون واقعی ساخت و سریال‌سازی نمودار.

مؤلفه:
- AI08-14-003 — Plotly

شرایط:
- Termux / Android ARM64
- Python 3.13
- محیط مجازی موجود: ~/.behzad_ai/venvs/stage08_package03
- نصب فقط از wheelهای باینری؛ هیچ کامپایل بومی انجام نمی‌شود.
- دیتابیس مرکزی و Python سراسری تغییر نمی‌کنند.

اجرا:
cd /storage/emulated/0/Download || exit 1
unzip -o PACKAGE_08_05.zip -d BEHZAD_AI
cd BEHZAD_AI || exit 1
bash PACKAGE_08_05/install_stage08_package05.sh

اگر wheel سازگار یا وابستگی باینری موجود نباشد، نصب fail می‌شود و مؤلفه نباید INSTALLED ثبت شود.
گزارش موفقیت:
PROJECT_CONTROL/STAGE08_PACKAGE_05_INSTALL_REPORT.json
