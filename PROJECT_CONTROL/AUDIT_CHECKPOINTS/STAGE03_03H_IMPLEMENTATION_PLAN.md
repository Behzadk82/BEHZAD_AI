# STAGE 03 — 03-H: Stage 04 Implementation Plan

## Priority Order

| Phase | Items | Effort | When |
|---|---:|---|---|
| P1 — OHLCV implementable | 69 | medium | Stage 04.A |
| P2 — Iran-specific data | 45 | medium | Stage 04.B |
| P3 — Market breadth | 18 | high (data prep) | Stage 04.C |
| P4 — Composite | 19 | medium | Stage 04.D |
| P5 — Intraday | 2 | high (data) | Stage 05 |
| P6 — Tick/Orderbook | 3 | very high | ⏸ awaiting |
| P7 — Other | 0 | ? | manual review |

## Coverage trajectory

- Current: **124/280 (44.3%)**
- After P1: **193/280 (69%)**
- After P1+P2: **238/280 (85%)**
- After P1+P2+P3: **256/280 (91%)**

## Recommendation

**گام بعدی Stage 04.A** — 69 اندیکاتور implementable از OHLCV:
- تعریف فرمول واقعی (نه TODO)
- تست عددی مستقل
- ثبت در metric_catalog
- اتصال به registry

**Status: 03-H ✅ DONE**