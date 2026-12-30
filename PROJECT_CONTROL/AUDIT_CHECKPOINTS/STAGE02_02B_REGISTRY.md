# STAGE 02 — 02-B: Registry Accessibility

**Commit:** `a71460e`

## Families present in src/indicators/

| Family | File | LOC | In registry? |
|---|---|---:|---|
| `trend` | `trend.py` | 504 | ✅ |
| `momentum` | `momentum.py` | 501 | ⚠️ نه |
| `volatility` | `volatility.py` | 360 | ⚠️ نه |
| `statistical` | `statistical.py` | 302 | ⚠️ نه |
| `cycles` | `cycles.py` | 251 | ⚠️ نه |
| `composite` | `composite.py` | 297 | ⚠️ نه |
| `orderflow` | `orderflow.py` | 268 | ⚠️ نه |
| `iran_market` | `iran_market.py` | 96 | ⚠️ نه |

## Analysis

**⚠️ یافته (§8 ب سند دوم):** خانواده‌های زیر در registry مرکزی ثبت نشده‌اند:
- `momentum.py`
- `volatility.py`
- `statistical.py`
- `cycles.py`
- `composite.py`
- `orderflow.py`
- `iran_market.py`

**اقدام Stage 03:** اتصال این خانواده‌ها به registry مرکزی

## Registry files scanned
- `src/indicators/registry.py` — 121 LOC
- `src/indicators/mother_catalog.py` — 201 LOC
- `src/indicators/mother_engine.py` — 158 LOC
- `src/indicators/engine.py` — 209 LOC

**Status: 02-B ✅ DONE**