# گزارش پذیرش مرحله 10 — 2026-12-27T10:16:34.546436+00:00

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
| STAGE10-ORDER-BOOK-TOP | yes | PASS (13 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE10-LIQUIDITY-QUALITY | yes | PASS (13 passed in 0.04s) | `UNIT_VERIFIED` |
| STAGE10-EXECUTION-QUALITY | yes | PASS (13 passed in 0.06s) | `UNIT_VERIFIED` |
| STAGE10-AUCTION-IMBALANCE | yes | PASS (13 passed in 0.03s) | `UNIT_VERIFIED` |
| STAGE10-FEATURE-AVAILABILITY | yes | PASS (13 passed in 0.03s) | `UNIT_VERIFIED` |

## پایگاه داده

- مسیر مورد انتظار: `database/behzad_ai.sqlite3`
- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.
- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.

## رکوردهای خارج‌شده از این مرحله

این رکوردها شماره مرحله‌ای دارند که با شماره‌گذاری ۱۹ مرحله‌ای پروژه یکی نیست (خانواده شناسه آن‌ها `BATCH` است). آن‌ها در این گزارش ارزیابی نشده‌اند تا شاهد مرحله با قابلیت‌های نامرتبط مخلوط نشود؛ خودِ رکوردها دست‌نخورده در رجیستری باقی مانده‌اند.

| شناسه | مرحله ثبت‌شده | دلیل |
|---|---|---|
| BATCH18-NEXT-BAR-RESEARCH-BACKTEST | 10 | identifier does not use the STAGE10- family, so its stage number refers to a different numbering scheme |
| BATCH18-EXPLICIT-TRANSACTION-COSTS | 10 | identifier does not use the STAGE10- family, so its stage number refers to a different numbering scheme |
| BATCH18-CORPORATE-ACTION-ADJUSTMENT | 10 | identifier does not use the STAGE10- family, so its stage number refers to a different numbering scheme |
| BATCH18-RISK-PERFORMANCE-REPORT | 10 | identifier does not use the STAGE10- family, so its stage number refers to a different numbering scheme |
| BATCH18-BACKTEST-API-DASHBOARD | 10 | identifier does not use the STAGE10- family, so its stage number refers to a different numbering scheme |

## دروازه‌های باز که این ابزار نمی‌تواند ببندد

- CI on the pushed branch has not been observed by this tool
- Termux execution against the operational SQLite is not performed here
- real-source acceptance is not performed here

عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.
