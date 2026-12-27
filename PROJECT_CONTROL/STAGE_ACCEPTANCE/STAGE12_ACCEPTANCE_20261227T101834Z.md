# گزارش پذیرش مرحله 12 — 2026-12-27T10:18:34.231801+00:00

این گزارش به‌صورت خودکار توسط `tools/stage_acceptance.py` تولید شده است و فقط چیزهایی را ثبت می‌کند که واقعاً اندازه‌گیری شده‌اند.

## خلاصه

- تعداد قابلیت‌های ثبت‌شده در رجیستری برای این مرحله: 3
- نتیجه مرحله: `ALL_REGISTERED_CAPABILITIES_UNIT_VERIFIED`
- تکمیل مرحله در این گزارش اعلام نمی‌شود؛ این گزارش فقط کد و آزمون واحد را می‌سنجد.

قابلیت‌های بدون شاهد آزمون واحد: هیچ‌کدام.

| شمارش | تعداد |
|---|---:|
| UNIT_VERIFIED | 3 |

## قابلیت‌ها

| شناسه | کد موجود | آزمون واحد | نتیجه |
|---|---|---|---|
| STAGE12-EVENT-WINDOW | yes | PASS (8 passed in 0.03s) | `UNIT_VERIFIED` |
| STAGE12-ABNORMAL-RETURNS | yes | PASS (8 passed in 0.03s) | `UNIT_VERIFIED` |
| STAGE12-EVENT-EFFECT-SUMMARY | yes | PASS (8 passed in 0.03s) | `UNIT_VERIFIED` |

## پایگاه داده

- مسیر مورد انتظار: `database/behzad_ai.sqlite3`
- این فایل در محیط فعلی موجود نیست، بنابراین بازرسی پایگاه داده انجام نشد.
- پایگاه عملیاتی روی گوشی نگهداری می‌شود و در مخزن قرار نمی‌گیرد؛ پذیرش آن نیازمند اجرای Termux است.

## رکوردهای خارج‌شده از این مرحله

این رکوردها شماره مرحله‌ای دارند که با شماره‌گذاری ۱۹ مرحله‌ای پروژه یکی نیست (خانواده شناسه آن‌ها `BATCH` است). آن‌ها در این گزارش ارزیابی نشده‌اند تا شاهد مرحله با قابلیت‌های نامرتبط مخلوط نشود؛ خودِ رکوردها دست‌نخورده در رجیستری باقی مانده‌اند.

| شناسه | مرحله ثبت‌شده | دلیل |
|---|---|---|
| BATCH20-STRATEGY-SIGNAL-CONTRACT | 12 | identifier does not use the STAGE12- family, so its stage number refers to a different numbering scheme |
| BATCH20-HYSTERESIS-WEIGHT-RULES | 12 | identifier does not use the STAGE12- family, so its stage number refers to a different numbering scheme |
| BATCH20-STRATEGY-BACKTEST-ADAPTER | 12 | identifier does not use the STAGE12- family, so its stage number refers to a different numbering scheme |
| BATCH20-STRATEGY-MODEL-ATTRIBUTION | 12 | identifier does not use the STAGE12- family, so its stage number refers to a different numbering scheme |
| BATCH20-STRATEGY-API-DASHBOARD | 12 | identifier does not use the STAGE12- family, so its stage number refers to a different numbering scheme |

## دروازه‌های باز که این ابزار نمی‌تواند ببندد

- CI on the pushed branch has not been observed by this tool
- Termux execution against the operational SQLite is not performed here
- real-source acceptance is not performed here

عبور آزمون واحد به‌تنهایی به معنای تکمیل مرحله نیست؛ پذیرش منبع واقعی و اجرای Termux جداگانه لازم است.
