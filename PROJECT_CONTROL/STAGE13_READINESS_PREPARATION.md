# آماده‌سازی پذیرش مرحله ۱۳ — مدیریت ریسک

- تاریخ: 2026-12-27
- وضعیت مرحله: `RESERVED_FOR_FINAL_PHASE` (بدون تغییر)
- فعال‌سازی: انجام نشده
- رکورد `STAGE13-*` در رجیستری: هیچ رکوردی افزوده نشده است
- گزارش پذیرش مرحله ۱۳: تولید نشده است (ابزار پذیرش برای این مرحله اجرا نشده)

این سند فقط شواهد آماده‌سازی را ثبت می‌کند تا وقتی مالک پروژه مرحله ۱۳ را فعال کرد، پذیرش بدون کار باقی‌مانده اجرا شود. هیچ ادعای تکمیل یا پذیرش در این سند وجود ندارد.

## دامنه فنی بررسی‌شده

| ماژول | خطوط | نام‌های عمومی | نام بدون ارجاع در آزمون‌ها (پیش از این کار) |
|---|---:|---:|---|
| `src/risk/engine.py` | 89 | 8 | `drawdown_series`، `risk_report` |
| `src/risk/operational.py` | 160 | 8 | هیچ‌کدام |

## شکاف تست بسته‌شده در آماده‌سازی

`tests/test_risk_engine_gaps.py` با ۸ آزمون افزوده شد و فقط دو تابع بدون آزمون را پوشش می‌دهد:

- `drawdown_series`: ردیابی سقف متحرک، مقدار `-0.25` برای افت ۲۵ درصدی، بازگشت `None` وقتی سقف مثبت نیست و رد ورودی غایب، خالی و غیرمتناهی.
- `risk_report`: ترکیب نوسان دوره‌ای و سالانه با VaR تاریخی و کسری افت مورد انتظار، حضور `maximum_drawdown` فقط هنگام ارائه `equity`، رد ورودی نامعتبر، اطمینان خارج از بازه و `periods_per_year` غیرمثبت، و متناهی و نامنفی بودن خروجی‌های ریسک.

## شواهد اجرای واقعی

- `python3 -m pytest tests/test_risk_engine_gaps.py tests/test_stage13_risk_operational.py -q` → ۱۳ آزمون موفق (۸ آزمون جدید + ۵ آزمون موجود عملیاتی).
- `python3 -m pytest tests/test_stage13_risk_operational.py -q` → ۵ آزمون موفق.
- اجرای این آزمون‌ها هیچ پایگاه داده عملیاتی را نمی‌خواند یا نمی‌نویسد و هیچ سفارش مالی واقعی تولید نمی‌کند.

## پیش‌نویس رکوردهای قابلیت (اعمال نشده)

این پیش‌نویس برای فعال‌سازی آینده است و عمداً در `PROJECT_CONTROL/CAPABILITY_REGISTRY.json` نوشته نشده است:

```json
[
  {
    "id": "STAGE13-RISK-ENGINE",
    "name": "Risk engine for volatility, drawdown, tail risk and concentration",
    "status": "IN_PROGRESS",
    "stage": "13",
    "files": [
      "src/risk/engine.py",
      "tests/test_risk_engine_gaps.py"
    ]
  },
  {
    "id": "STAGE13-RISK-OPERATIONAL",
    "name": "Operational risk controls and limits",
    "status": "IN_PROGRESS",
    "stage": "13",
    "files": [
      "src/risk/operational.py",
      "tests/test_stage13_risk_operational.py"
    ]
  }
]
```

## چک‌لیست فعال‌سازی توسط مالک پروژه

1. تأیید صریح برداشتن رزرو `RESERVED_FOR_FINAL_PHASE` برای مرحله ۱۳.
2. افزودن دو رکورد پیش‌نویس بالا با شمای پذیرش استاندارد رجیستری.
3. اجرای `python3 tools/stage_acceptance.py --stage 13` و ثبت گزارش در `PROJECT_CONTROL/STAGE_ACCEPTANCE/`.
4. به‌روزرسانی `PROJECT_CONTROL/PHASE_STATUS.md` و `PROJECT_CONTROL/CURRENT_EXECUTION_STATE.md`.

## دروازه‌های باز

- CI شاخه: مشاهده نشده توسط این ابزار.
- Termux روی گوشی: `NOT_RUN`.
- منبع واقعی: `AWAITING_SOURCE`.
- پذیرش مرحله ۱۳: اجرا نشده و تکمیل اعلام نمی‌شود.
