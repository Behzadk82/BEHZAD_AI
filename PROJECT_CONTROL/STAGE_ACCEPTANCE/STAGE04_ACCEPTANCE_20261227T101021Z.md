# گزارش پذیرش مرحله 4 — 2026-12-27T10:10:21.425806+00:00

این گزارش به‌صورت خودکار توسط `tools/stage_acceptance.py` تولید شده است و فقط چیزهایی را ثبت می‌کند که واقعاً اندازه‌گیری شده‌اند.

## خلاصه

- تعداد قابلیت‌های ثبت‌شده در رجیستری برای این مرحله: 6
- نتیجه مرحله: `ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED`
- تکمیل مرحله در این گزارش اعلام نمی‌شود؛ این گزارش فقط کد و آزمون واحد را می‌سنجد.

قابلیت‌های بدون شاهد آزمون واحد: هیچ‌کدام.

| شمارش | تعداد |
|---|---:|
| UNIT_VERIFIED | 6 |

## قابلیت‌ها

| شناسه | کد موجود | آزمون واحد | نتیجه |
|---|---|---|---|
| STAGE04-FUNDAMENTAL-ENGINE | yes | PASS (85 passed in 0.10s) | `UNIT_VERIFIED` |
| STAGE04-FUNDAMENTAL-CATALOG | yes | PASS (15 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE04-STATEMENT-NORMALIZATION | yes | PASS (15 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE04-STATEMENT-MAPPING | yes | PASS (15 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE04-FUNDAMENTAL-ANALYSIS | yes | PASS (15 passed in 0.05s) | `UNIT_VERIFIED` |
| STAGE04-POINT-IN-TIME-FUNDAMENTALS | yes | PASS (7 passed in 0.03s) | `UNIT_VERIFIED` |

## پایگاه داده

- مسیر مورد انتظار: `database/behzad_ai.sqlite3`
- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.
- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.

## رکوردهای خارج‌شده از این مرحله

این رکوردها شماره مرحله‌ای دارند که با شماره‌گذاری ۱۹ مرحله‌ای پروژه یکی نیست (خانواده شناسه آن‌ها `BATCH` است). آن‌ها در این گزارش ارزیابی نشده‌اند تا شاهد مرحله با قابلیت‌های نامرتبط مخلوط نشود؛ خودِ رکوردها دست‌نخورده در رجیستری باقی مانده‌اند.

| شناسه | مرحله ثبت‌شده | دلیل |
|---|---|---|
| BATCH14-RAW-SOURCE-CAPTURE | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH14-EXPLICIT-STAGING-MAPPER | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH14-QUARANTINE-QUALITY | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH14-DETERMINISTIC-REPLAY | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH14-STAGING-API-DASHBOARD | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH15-CONSERVATIVE-SOURCE-CATALOG | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH15-SOURCE-PERMISSION-POLICY | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH15-SOURCE-HEALTH-FRESHNESS | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH15-ACQUISITION-BUDGET | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH15-SOURCE-READINESS-API-DASHBOARD | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH16-VERSIONED-CHECKPOINTS | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH16-BOUNDED-RETRY-POLICY | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH16-DETERMINISTIC-SCHEDULING | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH16-INGESTION-RECONCILIATION | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |
| BATCH16-ACQUISITION-CONTROL-API | 04 | identifier does not use the STAGE04- family, so its stage number refers to a different numbering scheme |

## دروازه‌های باز که این ابزار نمی‌تواند ببندد

- CI on the pushed branch has not been observed by this tool
- Termux execution against the operational SQLite is not performed here
- real-source acceptance is not performed here

عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.
