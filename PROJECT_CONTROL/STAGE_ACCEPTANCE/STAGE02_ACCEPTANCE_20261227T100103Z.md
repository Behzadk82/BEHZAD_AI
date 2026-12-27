# گزارش پذیرش مرحله 2 — 2026-12-27T10:01:03.909182+00:00

این گزارش به‌صورت خودکار توسط `tools/stage_acceptance.py` تولید شده است و فقط چیزهایی را ثبت می‌کند که واقعاً اندازه‌گیری شده‌اند.

## خلاصه

- تعداد قابلیت‌های ثبت‌شده در رجیستری برای این مرحله: 10
- نتیجه مرحله: `ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED`
- تکمیل مرحله در این گزارش اعلام نمی‌شود؛ این گزارش فقط کد و آزمون واحد را می‌سنجد.

قابلیت‌های بدون شاهد آزمون واحد: هیچ‌کدام.

| شمارش | تعداد |
|---|---:|
| UNIT_VERIFIED | 10 |

## قابلیت‌ها

| شناسه | کد موجود | آزمون واحد | نتیجه |
|---|---|---|---|
| STAGE02-INDICATOR-ENGINE | yes | PASS (19 passed in 0.13s) | `UNIT_VERIFIED` |
| STAGE02-ADVANCED-INDICATOR-LAYER | yes | PASS (10 passed in 0.15s) | `UNIT_VERIFIED` |
| STAGE02-INDICATOR-REGISTRY | yes | PASS (19 passed in 0.13s) | `UNIT_VERIFIED` |
| STAGE02-FAMILY-INDICATOR-CONTRACTS | yes | PASS (142 passed in 0.16s) | `UNIT_VERIFIED` |
| STAGE02-MOTHER-CATALOG-MAPPING | yes | PASS (5 passed in 0.06s) | `UNIT_VERIFIED` |
| STAGE02-MOTHER-EXECUTION | yes | PASS (15 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE02-BATCH-INDICATOR-MODULES | yes | PASS (6 passed in 0.06s) | `UNIT_VERIFIED` |
| STAGE02-IRAN-MARKET-INDICATORS | yes | PASS (25 passed in 0.09s) | `UNIT_VERIFIED` |
| STAGE02-MARKET-CALCULATION | yes | PASS (10 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE02-INDICATOR-CLI | yes | PASS (9 passed in 0.06s) | `UNIT_VERIFIED` |

## پایگاه داده

- مسیر مورد انتظار: `database/behzad_ai.sqlite3`
- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.
- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.

## دروازه‌های باز که این ابزار نمی‌تواند ببندد

- CI on the pushed branch has not been observed by this tool
- Termux execution against the operational SQLite is not performed here
- real-source acceptance is not performed here

عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.
