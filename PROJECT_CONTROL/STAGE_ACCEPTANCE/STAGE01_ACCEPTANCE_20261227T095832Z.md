# گزارش پذیرش مرحله 1 — 2026-12-27T09:58:32.584270+00:00

این گزارش به‌صورت خودکار توسط `tools/stage_acceptance.py` تولید شده است و فقط چیزهایی را ثبت می‌کند که واقعاً اندازه‌گیری شده‌اند.

## خلاصه

- تعداد قابلیت‌های ثبت‌شده در رجیستری برای این مرحله: 20
- نتیجه مرحله: `ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED`
- تکمیل مرحله در این گزارش اعلام نمی‌شود؛ این گزارش فقط کد و آزمون واحد را می‌سنجد.

قابلیت‌های بدون شاهد آزمون واحد: هیچ‌کدام.

| شمارش | تعداد |
|---|---:|
| UNIT_VERIFIED | 20 |

## قابلیت‌ها

| شناسه | کد موجود | آزمون واحد | نتیجه |
|---|---|---|---|
| STAGE01-CENTRAL-CONFIG-AND-DATABASE | yes | PASS (7 passed in 0.28s) | `UNIT_VERIFIED` |
| STAGE01-SOURCE-HTTP-CLIENT | yes | PASS (4 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE01-TSETMC-PROVIDER | yes | PASS (5 passed in 0.03s) | `UNIT_VERIFIED` |
| STAGE01-RSS-FEED-SECURITY | yes | PASS (5 passed, 8 subtests passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE01-OBSERVATION-CONTRACTS | yes | PASS (35 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE01-DATA-SERVICE-INGESTION | yes | PASS (23 passed in 1.20s) | `UNIT_VERIFIED` |
| STAGE01-PARTICIPANT-AND-SHAREHOLDER | yes | PASS (1 passed in 0.09s) | `UNIT_VERIFIED` |
| STAGE01-INSTRUMENT-IDENTITY | yes | PASS (22 passed in 0.99s) | `UNIT_VERIFIED` |
| STAGE01-MARKET-DATA-CONTRACTS | yes | PASS (14 passed in 0.09s) | `UNIT_VERIFIED` |
| STAGE01-MARKET-DATA-SERVICE | yes | PASS (14 passed in 0.12s) | `UNIT_VERIFIED` |
| STAGE01-MARKET-WATCH-PERSISTENCE | yes | PASS (3 passed in 17.37s) | `UNIT_VERIFIED` |
| STAGE01-CODAL-FINANCIAL-EXTRACTION | yes | PASS (10 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE01-CODAL-BINARY-EXTRACTION | yes | PASS (5 passed in 0.33s) | `UNIT_VERIFIED` |
| STAGE01-CODAL-CONCEPT-MAPPING | yes | PASS (7 passed in 0.31s) | `UNIT_VERIFIED` |
| STAGE01-CODAL-ATTACHMENTS | yes | PASS (9 passed in 0.19s) | `UNIT_VERIFIED` |
| STAGE01-CODAL-IDENTITY-LINKAGE | yes | PASS (6 passed in 0.31s) | `UNIT_VERIFIED` |
| STAGE01-DB-READONLY-AUDIT | yes | PASS (6 passed in 0.06s) | `UNIT_VERIFIED` |
| STAGE01-READONLY-DIAGNOSTIC | yes | PASS (9 passed in 0.06s) | `UNIT_VERIFIED` |
| STAGE01-INGESTION-PIPELINE | yes | PASS (13 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE01-DATA-CLI | yes | PASS (1 passed in 0.05s) | `UNIT_VERIFIED` |

## پایگاه داده

- مسیر مورد انتظار: `database/behzad_ai.sqlite3`
- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.
- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.

## دروازه‌های باز که این ابزار نمی‌تواند ببندد

- CI on the pushed branch has not been observed by this tool
- Termux execution against the operational SQLite is not performed here
- real-source acceptance is not performed here

عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.
