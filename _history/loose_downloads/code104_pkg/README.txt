CODE 104 — BEHZAD_AI Stage 02.10 Iran-market indicators batch 4

Run from the BEHZAD_AI project root:
  python ../code104_pkg/INSTALL_CODE104.py

Five separate mother references are implemented:
1) صف خرید و صف فروش — source-reported queue volumes, normalized imbalance and state.
2) نسبت سفارش خرید به فروش — buy-order volume / sell-order volume.
3) تغییر مالکیت حقیقی و حقوقی — separate retail and institutional net traded-volume changes.
4) قدرت سفارش‌ها — average buy trade value / average sell trade value.
5) ارزش معاملات بلوکی — validated pass-through of provider-reported block-trade value.

Queue data must come from synchronized real order-book snapshots. Other inputs must
come from source-reported, time-aligned market records. The package does not infer
missing data, create DOM from OHLCV, estimate block trades, or emit trading signals.
Nulls propagate; zero denominators return null; invalid/non-finite/negative inputs
and mismatched lengths are rejected. No database writes or migrations are performed.
The installer backs up modified files, runs focused and full pytest suites, validates
all five mother-reference mappings, and restores changed files if any step fails.
