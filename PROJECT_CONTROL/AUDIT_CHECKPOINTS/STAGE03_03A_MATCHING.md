# STAGE 03 — 03-A: Matching Algorithm

**Date:** 2026-12-30T23:23:08+03:30 | **Commit:** `7f5d2f3`

## Strategy

1. **Normalize** both sides (lowercase, alphanumeric only)
2. **Canonical variants**: full EN + acronym before ` - ` + acronym in parens + Persian
3. **Existing**: strip `Class.` prefix → method name only
4. Exact match → immediate
5. Fuzzy `SequenceMatcher` ≥ 0.72
6. Remaining → unmatched

## Results

| Metric | Value |
|---|---:|
| Existing | 291 |
| Canonical | 280 |
| Matched exact | **93** |
| Matched fuzzy | **48** |
| **Total matched** | **141** |
| Unmatched existing (extra) | **150** |
| Canonical matched | 124 |
| **Canonical missing** | **156** |
| **Coverage** | **44.3%** |

**Status: 03-A ✅ DONE**