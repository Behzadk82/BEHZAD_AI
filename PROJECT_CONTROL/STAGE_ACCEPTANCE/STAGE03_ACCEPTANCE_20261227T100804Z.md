# گزارش پذیرش مرحله 3 — 2026-12-27T10:08:04.748558+00:00

این گزارش به‌صورت خودکار توسط `tools/stage_acceptance.py` تولید شده است و فقط چیزهایی را ثبت می‌کند که واقعاً اندازه‌گیری شده‌اند.

## خلاصه

- تعداد قابلیت‌های ثبت‌شده در رجیستری برای این مرحله: 5
- نتیجه مرحله: `ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED`
- تکمیل مرحله در این گزارش اعلام نمی‌شود؛ این گزارش فقط کد و آزمون واحد را می‌سنجد.

قابلیت‌های بدون شاهد آزمون واحد: هیچ‌کدام.

| شمارش | تعداد |
|---|---:|
| UNIT_VERIFIED | 5 |

## قابلیت‌ها

| شناسه | کد موجود | آزمون واحد | نتیجه |
|---|---|---|---|
| STAGE03-TECHNICAL-ANALYSIS-ENGINE | yes | PASS (60 passed in 0.08s) | `UNIT_VERIFIED` |
| STAGE03-TECHNICAL-ANALYSIS-CATALOG | yes | PASS (8 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE03-TECHNICAL-ANALYSIS-PROVENANCE | yes | PASS (8 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE03-TECHNICAL-ANALYSIS-SERVICE | yes | PASS (8 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE03-TECHNICAL-ANALYSIS-CLI | yes | PASS (7 passed in 0.04s) | `UNIT_VERIFIED` |

## پایگاه داده

- مسیر مورد انتظار: `database/behzad_ai.sqlite3`
- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.
- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.

## دروازه‌های باز که این ابزار نمی‌تواند ببندد

- CI on the pushed branch has not been observed by this tool
- Termux execution against the operational SQLite is not performed here
- real-source acceptance is not performed here

عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.
