# STATE_CURRENT — وضعیت پروژه

**Generated:** 2027-01-01T23:32:54+03:30
**HEAD:** `4843648` | **branch:** `main`
**Status:** clean

## Stage ها

| Stage | Status |
|---|---|
| 00 Audit | ✅ PASS (10/11، 1 GAP: 13_crypto) |
| 01 Data | ✅ PASS (7/7) |
| 02 Indicators | ⚠️ PARTIAL (۲۹۱ impl، ۲۸۰ canonical) |
| 03 Matching | ⚠️ PARTIAL (۱۴۱ matched، ۱۵۶ missing) |
| **04.A Indicators** | ✅ **COMPLETE — 280/280 (100%)** |

## Indicators

- **Canonical: 280**
- **Implemented: 280** (100%)
- **Groups: 11/11 ✅**

| Group | IDs | Count | Impl |
|---|---|---|---|
| 1. Trend | 1–35 | 35 | ✅ 35 |
| 2. Momentum | 36–64 | 29 | ✅ 29 |
| 3. Volume | 65–90 | 26 | ✅ 26 |
| 4. Volatility | 91–110 | 20 | ✅ 20 |
| 5. Support/Res | 111–130 | 20 | ✅ 20 |
| 6. Money Flow | 131–150 | 20 | ✅ 20 |
| 7. Structure | 151–170 | 20 | ✅ 20 |
| 8. Statistical | 171–195 | 25 | ✅ 25 |
| 9. Iran Market | 196–240 | 45 | ✅ 45 |
| 10. Breadth | 241–260 | 20 | ✅ 20 |
| 11. Composite | 261–280 | 20 | ✅ 20 |
| **جمع** | | **280** | **✅ 280** |

## Tests

- **200 passed، 0 failed** (25 batches)
- Coverage: 100%

## Database

- Size: 6.8G
- Tables: 112
- Tracked: 0

## فایل‌های کلیدی

-  — 25 فایل
-  — 25 فایل
-  — registry کامل
-  — همه IMPLEMENTED

## کارهای باقی‌مانده

- Stage 04.B: غنی‌سازی ۱۴ فیلد چارچوب برای هر ۲۸۰
- Stage 04.C: پرونده‌های فنی ۹ بخشی
- Stage 04.D: فیلدهای ایران + خروجی RSI-style
- Stage 00 معیار ۶ (۲۴۰-task mapping)
- Stage 00 معیار ۷ (۱۹-stage gap analysis)

## Commits اخیر

```
4843648 feat(stage04-a): ALL 280 indicators complete — fix 2 final bugs
6b4f19b fix(stage04-a.3/4/5): register 57 new indicators in registry + canonical
c8b865e fix(stage04-a.3/4/5): test_rvi_vol_110 — use oscillating data
96773c1 fix(stage04-a.2): registry + canonical_280 — add 22 momentum entries
8eb1171 fix(stage04-a.2): test_stoch_rsi_uptrend — use oscillating data
c1acef5 fix(stage04-a.1): STC final fix + commit Trend group 1 (35/35)
1e63987 fix(stage04-a batch7): _ema scan-first-non-NaN + batch 6/7/8 commit
db02273 chore(stage04-a): commit batch 3+4+5 files (tests + registry + batch4/5 impls)
2ef121f fix(stage04-a batch3): ADX Wilder smoothing — proper DX warmup
82e6883 fix(stage04-A batch2): MACD ema seed + tests (both files)
```
