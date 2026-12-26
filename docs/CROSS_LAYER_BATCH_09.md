# Coordinated upgrade — Batch 09

Date: 2026-12-25  
Branch: `agent/coordinated-batch-09`  
Base: cumulative Batch 08 implementation.

Batch 09 adds point-in-time financial data and integrated event/reporting functionality.

## 1. Financial value normalization

`src/fundamentals/normalization.py` normalizes numeric scale using explicit currency, unit and scale fields. It requires stable instrument/source/document/row identity, valid financial period, timezone-aware publication and receipt timestamps, frequency and adjustment status. Availability is the later of publication and receipt. Currency conversion is explicitly not performed.

## 2. Point-in-time statement selection

`src/fundamentals/point_in_time.py` excludes records not available at the requested as-of instant, filters by stable instrument ID, selects the latest available restatement per concept/period/unit, and reports conflicts when equal-availability versions disagree.

## 3. Point-in-time fundamental features

The same module builds a feature snapshot from the latest eligible financial period by concept/frequency/currency/unit. It preserves publication, receipt, availability, period and source document/row metadata. Optional age limits classify stale values instead of silently using them.

## 4. Timestamp-aligned event study

`src/market_intelligence/event_study.py` aligns events to the first timezone-aware market observation at or after the event timestamp, calculates abnormal-return windows and CAR, and marks partial windows or unmatched events. It does not infer exchange sessions or claim causal attribution.

## 5. Integrated research report assembly

`src/reporting/research_bundle.py` combines market indicator snapshots, point-in-time fundamentals, OOS model evaluations and event-study outputs for one instrument and as-of instant. Identity mismatches and missing components remain explicit. Reports remain marked NOT_INDEPENDENTLY_VERIFIED and do not produce orders or recommendations.

## Regression tests

`tests/test_stage08_pit_research_reporting.py` covers scale normalization, publication/receipt availability, restatement selection, future-data exclusion, stale-feature handling, timestamp alignment and report assembly.

## Safety and acceptance

- No operational database was opened or modified.
- No migration was applied.
- No live data source was accessed; fixtures are synthetic and explicitly labeled.
- Currency conversion is not inferred.
- No order execution or investment recommendation is generated.
- Canonical 240-task master list remains unchanged.
- Termux/device acceptance remains `NOT_RUN`.
